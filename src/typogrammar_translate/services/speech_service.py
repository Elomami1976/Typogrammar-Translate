"""Offline text-to-speech using the Windows Speech API (SAPI 5).

Voices are enumerated from both the classic SAPI 5 registry category and the
Windows OneCore category (the voices installed through Settings > Time &
Language > Speech). Voices are matched to languages using their ``Language``
attribute (Windows LCIDs), never their display names.

All COM calls run on one dedicated worker thread so the UI never blocks.
"""

from __future__ import annotations

import logging
import queue
import sys
import threading
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from ..core import language_policy as policy

log = logging.getLogger(__name__)

SAPI_CATEGORY = r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech\Voices"
ONECORE_CATEGORY = r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices"

# SpeechVoiceSpeakFlags
SVSF_ASYNC = 1
SVSF_PURGE_BEFORE_SPEAK = 2
SVSF_IS_NOT_XML = 16  # treat input as plain text: no SAPI XML injection

MAX_SPEECH_CHARS = 50_000


@dataclass(frozen=True)
class Voice:
    token_id: str
    name: str
    lcids: tuple[int, ...]
    source: str  # "sapi5" or "onecore"

    def primary_lang_ids(self) -> set[int]:
        return {lcid & 0x3FF for lcid in self.lcids}

    def supports(self, lang_code: str) -> bool:
        lang = policy.LANGUAGES.get(lang_code)
        return bool(lang and lang.primary_lang_id in self.primary_lang_ids())


def parse_lcids(attribute: str | None) -> tuple[int, ...]:
    """Parse a SAPI ``Language`` attribute such as ``"409;9"`` into LCIDs."""
    if not attribute:
        return ()
    out: list[int] = []
    for part in str(attribute).split(";"):
        part = part.strip()
        if not part:
            continue
        try:
            out.append(int(part, 16))
        except ValueError:
            continue
    return tuple(out)


def select_voice(voices: Iterable[Voice], lang_code: str, preferred_id: str = "") -> Voice | None:
    """Pick the best installed voice for ``lang_code`` or ``None``.

    Never substitutes a voice from another language.
    """
    candidates = [v for v in voices if v.supports(lang_code)]
    if not candidates:
        return None
    for v in candidates:
        if preferred_id and v.token_id == preferred_id:
            return v
    # Prefer the language's preferred region (e.g. zh-CN for Simplified Chinese),
    # then OneCore voices (newer, broader language coverage); stable order otherwise.
    preferred = set(policy.LANGUAGES[lang_code].preferred_lcids)
    candidates.sort(key=lambda v: (not preferred.intersection(v.lcids),
                                   v.source != "onecore", v.name.lower()))
    return candidates[0]


class SpeechBackend:
    """Interface for the platform speech engine (replaceable in tests)."""

    available: bool = False

    def list_voices(self) -> list[Voice]:  # pragma: no cover - interface
        raise NotImplementedError

    def speak(self, text: str, voice: Voice, is_cancelled: Callable[[], bool]) -> None:
        raise NotImplementedError  # pragma: no cover

    def stop(self) -> None:  # pragma: no cover
        raise NotImplementedError

    def close(self) -> None:
        pass


class SapiBackend(SpeechBackend):
    """SAPI 5 via pywin32. Must be used from a single thread."""

    def __init__(self) -> None:
        self.available = False
        self._voice_obj = None
        self._tokens: dict[str, object] = {}
        if sys.platform != "win32":
            return
        try:
            import pythoncom  # noqa: F401
            import win32com.client  # noqa: F401
        except ImportError:
            log.warning("pywin32 is not available; speech disabled.")
            return
        self.available = True

    def _ensure(self):
        if self._voice_obj is None:
            import pythoncom
            import win32com.client

            pythoncom.CoInitialize()
            self._voice_obj = win32com.client.Dispatch("SAPI.SpVoice")
        return self._voice_obj

    def list_voices(self) -> list[Voice]:
        if not self.available:
            return []
        import win32com.client

        self._ensure()
        voices: list[Voice] = []
        seen: set[str] = set()
        for category, source in ((ONECORE_CATEGORY, "onecore"), (SAPI_CATEGORY, "sapi5")):
            try:
                cat = win32com.client.Dispatch("SAPI.SpObjectTokenCategory")
                cat.SetId(category, False)
                tokens = cat.EnumerateTokens()
            except Exception as exc:  # category absent on this system
                log.debug("Voice category %s unavailable: %s", source, exc)
                continue
            for i in range(tokens.Count):
                tok = tokens.Item(i)
                try:
                    tid = str(tok.Id)
                    if tid in seen:
                        continue
                    lcids = parse_lcids(tok.GetAttribute("Language"))
                    name = str(tok.GetAttribute("Name") or tok.GetDescription())
                except Exception:
                    continue
                seen.add(tid)
                self._tokens[tid] = tok
                voices.append(Voice(tid, name, lcids, source))
        return voices

    def speak(self, text: str, voice: Voice, is_cancelled: Callable[[], bool]) -> None:
        sp = self._ensure()
        tok = self._tokens.get(voice.token_id)
        if tok is None:
            self.list_voices()
            tok = self._tokens.get(voice.token_id)
        if tok is None:
            raise RuntimeError("Voice is no longer installed.")
        sp.Voice = tok
        sp.Speak(text, SVSF_ASYNC | SVSF_PURGE_BEFORE_SPEAK | SVSF_IS_NOT_XML)
        while not sp.WaitUntilDone(100):
            if is_cancelled():
                self.stop()
                return

    def synthesize_to_bytes(self, text: str, voice: Voice) -> int:
        """Render speech into memory (no audio output). Returns byte count.

        Used by integration tests to verify the engine without playing sound.
        """
        import win32com.client

        self._ensure()
        if voice.token_id not in self._tokens:
            self.list_voices()
        # A separate voice object writing to memory: works on machines without an
        # audio device (e.g. CI runners) and leaves the playback voice untouched.
        sp = win32com.client.Dispatch("SAPI.SpVoice")
        sp.Voice = self._tokens[voice.token_id]
        stream = win32com.client.Dispatch("SAPI.SpMemoryStream")
        sp.AudioOutputStream = stream
        sp.Speak(text, SVSF_IS_NOT_XML)
        return len(bytes(stream.GetData()))

    def stop(self) -> None:
        if self._voice_obj is not None:
            try:
                self._voice_obj.Speak("", SVSF_ASYNC | SVSF_PURGE_BEFORE_SPEAK)
            except Exception:
                pass

    def close(self) -> None:
        self.stop()
        self._voice_obj = None
        self._tokens.clear()
        try:
            import pythoncom

            pythoncom.CoUninitialize()
        except Exception:
            pass


class SpeechService:
    """Thread-owning facade used by the UI.

    Callbacks are invoked from the worker thread; the UI layer marshals them
    onto the GUI thread via Qt signals.
    """

    def __init__(self, backend_factory: Callable[[], SpeechBackend] = SapiBackend) -> None:
        self._factory = backend_factory
        self._queue: queue.Queue = queue.Queue()
        self._voices: list[Voice] = []
        self._voices_ready = threading.Event()
        self._gen = 0  # bumped on every speak/stop; stale work is skipped
        self._lock = threading.Lock()
        self._current_tag: str | None = None
        self.available = False
        self.on_started: Callable[[str], None] | None = None
        self.on_finished: Callable[[str], None] | None = None
        self.on_error: Callable[[str, str], None] | None = None
        self._thread = threading.Thread(target=self._run, name="tts-worker", daemon=True)
        self._thread.start()

    # -- public API -----------------------------------------------------
    def voices(self, timeout: float = 5.0) -> list[Voice]:
        self._voices_ready.wait(timeout)
        return list(self._voices)

    def voice_for(self, lang_code: str) -> Voice | None:
        return select_voice(self.voices(), lang_code)

    def has_voice(self, lang_code: str) -> bool:
        return self.voice_for(lang_code) is not None

    @property
    def speaking_tag(self) -> str | None:
        with self._lock:
            return self._current_tag

    def speak(self, text: str, lang_code: str, tag: str = "") -> bool:
        """Queue ``text`` for speech. Returns False when nothing will be spoken."""
        text = (text or "").strip()
        if not text:
            return False
        voice = self.voice_for(lang_code)
        if voice is None:
            return False
        with self._lock:
            self._gen += 1
            gen = self._gen
        self._queue.put(("speak", (gen, text[:MAX_SPEECH_CHARS]), voice, tag))
        return True

    def stop(self) -> None:
        with self._lock:
            self._gen += 1

    def toggle(self, text: str, lang_code: str, tag: str) -> bool:
        """Start speaking, or stop if ``tag`` is already speaking."""
        if self.speaking_tag == tag:
            self.stop()
            return False
        return self.speak(text, lang_code, tag)

    def shutdown(self, timeout: float = 2.0) -> None:
        self.stop()
        self._queue.put(("quit", None, None, None))
        self._thread.join(timeout)

    # -- worker ---------------------------------------------------------
    def _run(self) -> None:
        backend: SpeechBackend | None = None
        try:
            backend = self._factory()
            self.available = bool(backend.available)
            if self.available:
                self._voices = backend.list_voices()
        except Exception as exc:
            log.warning("Speech engine initialisation failed: %s", exc)
            self.available = False
        finally:
            self._voices_ready.set()
        try:
            while True:
                cmd, payload, voice, tag = self._queue.get()
                if cmd == "quit":
                    break
                if cmd != "speak" or backend is None or not self.available:
                    continue
                gen, text = payload
                with self._lock:
                    if gen != self._gen:
                        continue  # superseded before it started
                    self._current_tag = tag

                def is_cancelled(g: int = gen) -> bool:
                    return self._gen != g

                if self.on_started:
                    self.on_started(tag)
                try:
                    backend.speak(text, voice, is_cancelled)
                except Exception as exc:
                    log.warning("Speech failed: %s", exc)
                    if self.on_error:
                        self.on_error(tag, "Speech playback failed.")
                finally:
                    with self._lock:
                        self._current_tag = None
                    if self.on_finished:
                        self.on_finished(tag)
        finally:
            if backend is not None:
                backend.close()
