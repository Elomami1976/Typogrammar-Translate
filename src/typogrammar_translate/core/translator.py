"""Offline translation engine built on Argos Translate model packages.

Inference runs locally with CTranslate2 using the model, tokenizer and
decoding parameters shipped in each Argos ``.argosmodel`` package. Only the
direct package for an approved direction is ever used: there is no pivot or
composite translation, and every request passes through the centralized
English-only policy first.
"""

from __future__ import annotations

import json
import logging
import re
import threading
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from . import language_policy as policy
from .exceptions import (
    EmptyInputError,
    InputTooLongError,
    ModelNotInstalledError,
    OperationCancelledError,
    TranslationFailedError,
)
from .model_registry import version_tuple
from .sentence_splitter import split_sentences

log = logging.getLogger(__name__)

INSTALL_INFO_FILE = ".typogrammar.json"
MAX_LOADED_MODELS = 2
DEFAULT_MAX_CHARS = 5000

# Decoding parameters matching Argos Translate's defaults.
BEAM_SIZE = 4
LENGTH_PENALTY = 0.2
MAX_BATCH = 16
MAX_DECODING_LENGTH = 512


@dataclass
class InstalledModel:
    path: Path
    source: str
    target: str
    version: str
    tokenizer_kind: str  # "sentencepiece" | "bpe"
    target_prefix: str = ""
    install_info: dict = field(default_factory=dict)

    @property
    def direction(self) -> tuple[str, str]:
        return (self.source, self.target)

    @property
    def verified(self) -> bool:
        return bool(self.install_info.get("pinned"))

    def size_bytes(self) -> int:
        total = 0
        for p in self.path.rglob("*"):
            try:
                if p.is_file():
                    total += p.stat().st_size
            except OSError:
                continue
        return total


def read_metadata(package_dir: Path) -> dict:
    meta_path = package_dir / "metadata.json"
    if meta_path.stat().st_size > 1_000_000:
        raise ValueError("metadata.json too large")
    data = json.loads(meta_path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("metadata.json is not an object")
    return data


def load_installed_model(package_dir: Path) -> InstalledModel | None:
    """Inspect a package directory; return None if it is not a usable model."""
    try:
        meta = read_metadata(package_dir)
    except (OSError, ValueError) as exc:
        log.debug("Skipping %s: %s", package_dir.name, exc)
        return None
    if meta.get("type", "translate") != "translate":
        return None
    src, tgt = meta.get("from_code"), meta.get("to_code")
    if not policy.is_permitted(src, tgt):
        return None
    if not (package_dir / "model" / "model.bin").is_file():
        return None
    if (package_dir / "sentencepiece.model").is_file():
        kind = "sentencepiece"
    elif (package_dir / "bpe.model").is_file():
        kind = "bpe"
    else:
        return None
    info: dict = {}
    info_path = package_dir / INSTALL_INFO_FILE
    if info_path.is_file():
        try:
            loaded = json.loads(info_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                info = loaded
        except (OSError, ValueError):
            info = {}
    prefix = meta.get("target_prefix", "")
    return InstalledModel(
        path=package_dir,
        source=src,
        target=tgt,
        version=str(meta.get("package_version", "")),
        tokenizer_kind=kind,
        target_prefix=prefix if isinstance(prefix, str) else "",
        install_info=info,
    )


def discover_models(models_dir: Path) -> dict[tuple[str, str], InstalledModel]:
    """Find installed models for approved directions in ``models_dir``."""
    found: dict[tuple[str, str], InstalledModel] = {}
    try:
        entries = list(models_dir.iterdir())
    except OSError:
        return found
    for entry in entries:
        if entry.name.startswith(".") or not entry.is_dir():
            continue
        model = load_installed_model(entry)
        if model is None:
            continue
        prev = found.get(model.direction)
        if prev is None or version_tuple(model.version) > version_tuple(prev.version):
            found[model.direction] = model
    return found


# --------------------------------------------------------------------------
# Tokenizers (mirroring Argos Translate's SentencePiece and BPE handling)
# --------------------------------------------------------------------------
class _SentencePieceTokenizer:
    def __init__(self, model_file: Path) -> None:
        import sentencepiece as spm

        self._sp = spm.SentencePieceProcessor(model_file=str(model_file))

    def encode(self, text: str) -> list[str]:
        return self._sp.encode(text, out_type=str)

    def decode(self, tokens: list[str]) -> str:
        return self._sp.decode_pieces(tokens).replace("▁", " ")


class _BPETokenizer:
    def __init__(self, model_file: Path, source: str, target: str) -> None:
        from argostranslate.apply_bpe import BPE
        from sacremoses.normalize import MosesPunctNormalizer
        from sacremoses.tokenize import MosesDetokenizer, MosesTokenizer

        self._tok = MosesTokenizer(source)
        self._detok = MosesDetokenizer(target)
        self._norm = MosesPunctNormalizer(source)
        with open(model_file, encoding="utf-8") as fh:
            self._bpe = BPE(fh)

    def encode(self, text: str) -> list[str]:
        normalized = self._norm.normalize(text)
        tokenized = " ".join(self._tok.tokenize(normalized))
        return self._bpe.segment_tokens(tokenized.strip("\r\n ").split(" "))

    def decode(self, tokens: list[str]) -> str:
        text = self._detok.detokenize(" ".join(tokens).replace("@@ ", "").split(" "))
        # Moses detokenization inserts a space in clock times ("8: 15").
        return _CLOCK_SPACING.sub(r"\1:\2", text)


_CLOCK_SPACING = re.compile(r"(\d):\s+(\d{2})\b")


def looks_degenerate(source: str, output: str) -> bool:
    """Detect runaway decoding (e.g. "tiempo tiempo tiempo ..." or "mainstremainstre...").

    Such output appears when a model is run with an unsuitable numeric type on
    some CPUs. Normal translations are never many times longer than the source
    while consisting of one short repeated fragment.
    """
    out = output.strip()
    if len(out) < 40 or len(out) < 3 * max(len(source.strip()), 1):
        return False
    for size in range(1, 16):
        unit = out[:size]
        if unit and out.count(unit) * size >= 0.6 * len(out):
            return True
    words = out.split()
    if len(words) >= 8:
        most = max(words.count(w) for w in set(words))
        if most >= 0.5 * len(words):
            return True
    return False


class _LoadedModel:
    def __init__(self, model: InstalledModel, compute_type: str = "default") -> None:
        import ctranslate2

        self.model = model
        # "default" keeps the precision the model was packaged with. "auto" can pick
        # int16 on some CPUs, which makes certain Argos models emit garbage.
        self.compute_type = compute_type
        self.translator = ctranslate2.Translator(
            str(model.path / "model"),
            device="cpu",
            inter_threads=1,
            intra_threads=0,
            compute_type=compute_type,
        )
        if model.tokenizer_kind == "sentencepiece":
            self.tokenizer = _SentencePieceTokenizer(model.path / "sentencepiece.model")
        else:
            self.tokenizer = _BPETokenizer(model.path / "bpe.model", model.source, model.target)

    def close(self) -> None:
        try:
            self.translator.unload_model()
        except Exception:
            pass
        self.translator = None


CancelCheck = Callable[[], bool]


class TranslationEngine:
    """Thread-safe facade. One translation runs at a time."""

    def __init__(self, models_dir: Path, max_chars: int = DEFAULT_MAX_CHARS) -> None:
        self.models_dir = Path(models_dir)
        self.max_chars = max_chars
        self._lock = threading.RLock()
        self._loaded: OrderedDict[tuple[str, str], _LoadedModel] = OrderedDict()
        self._installed: dict[tuple[str, str], InstalledModel] = {}
        self.refresh()

    # -- model inventory -------------------------------------------------
    def refresh(self) -> None:
        with self._lock:
            self._installed = discover_models(self.models_dir)
            for key in list(self._loaded):
                cur = self._installed.get(key)
                if cur is None or cur.path != self._loaded[key].model.path:
                    self._loaded.pop(key).close()

    def installed_models(self) -> dict[tuple[str, str], InstalledModel]:
        with self._lock:
            return dict(self._installed)

    def is_installed(self, source: str, target: str) -> bool:
        with self._lock:
            return (source, target) in self._installed

    def unload_all(self) -> None:
        with self._lock:
            while self._loaded:
                _, lm = self._loaded.popitem()
                lm.close()

    def exclusive(self) -> threading.RLock:
        """Lock held while models are swapped on disk."""
        return self._lock

    # -- translation -----------------------------------------------------
    def validate_request(self, text: str, source: str, target: str) -> tuple[str, str]:
        src, tgt = policy.validate_direction(source, target)
        if not isinstance(text, str) or not text.strip():
            raise EmptyInputError("Enter some text to translate.")
        if len(text) > self.max_chars:
            raise InputTooLongError(len(text), self.max_chars)
        with self._lock:
            if (src, tgt) not in self._installed:
                raise ModelNotInstalledError(policy.language_name(src), policy.language_name(tgt))
        return src, tgt

    def translate(
        self,
        text: str,
        source: str,
        target: str,
        is_cancelled: CancelCheck | None = None,
    ) -> str:
        src, tgt = self.validate_request(text, source, target)
        cancelled = is_cancelled or (lambda: False)
        with self._lock:
            loaded = self._get_loaded(src, tgt)
            try:
                return self._translate_text(loaded, text, tgt, cancelled)
            except OperationCancelledError:
                raise
            except Exception as exc:  # engine/runtime failure
                log.error("Translation engine error (%s->%s): %s", src, tgt, type(exc).__name__)
                raise TranslationFailedError(
                    "The translation engine failed. The model may be damaged; "
                    "try reinstalling it from Language Models."
                ) from exc

    def _get_loaded(self, src: str, tgt: str) -> _LoadedModel:
        key = (src, tgt)
        lm = self._loaded.get(key)
        if lm is not None:
            self._loaded.move_to_end(key)
            return lm
        model = self._installed.get(key)
        if model is None:  # pragma: no cover - validated earlier
            raise ModelNotInstalledError(src, tgt)
        try:
            lm = _LoadedModel(model)
        except Exception as exc:
            raise TranslationFailedError(
                f"Could not load the {policy.language_name(src)} → "
                f"{policy.language_name(tgt)} model. Try reinstalling it."
            ) from exc
        self._loaded[key] = lm
        while len(self._loaded) > MAX_LOADED_MODELS:
            _, old = self._loaded.popitem(last=False)
            old.close()
        return lm

    def _translate_text(self, lm: _LoadedModel, text: str, tgt: str, cancelled: CancelCheck) -> str:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        joiner = "" if tgt in policy.NO_SPACE_LANGUAGES else " "
        out_lines: list[str] = []
        for line in text.split("\n"):
            if cancelled():
                raise OperationCancelledError("Translation cancelled.")
            sentences = split_sentences(line)
            if not sentences:
                out_lines.append("")
                continue
            lm = self._loaded.get(lm.model.direction, lm)  # may have been upgraded to float32
            translated = self._translate_sentences(lm, sentences, cancelled)
            out_lines.append(joiner.join(t for t in translated if t))
        return "\n".join(out_lines)

    def _translate_sentences(
        self, lm: _LoadedModel, sentences: list[str], cancelled: CancelCheck
    ) -> list[str]:
        prefix = lm.model.target_prefix
        results: list[str] = []
        for i in range(0, len(sentences), MAX_BATCH):
            if cancelled():
                raise OperationCancelledError("Translation cancelled.")
            batch = sentences[i : i + MAX_BATCH]
            values = self._run_batch(lm, batch, prefix)
            if lm.compute_type != "float32" and any(
                looks_degenerate(s, v) for s, v in zip(batch, values, strict=True)
            ):
                log.warning("Degenerate output with compute type %s; retrying in float32.",
                            lm.compute_type)
                lm = self._reload_float32(lm)
                values = self._run_batch(lm, batch, prefix)
            results.extend(values)
        return results

    @staticmethod
    def _run_batch(lm: _LoadedModel, batch: list[str], prefix: str) -> list[str]:
        tokens = [lm.tokenizer.encode(s) for s in batch]
        kwargs = {}
        if prefix:
            kwargs["target_prefix"] = [[prefix]] * len(tokens)
        outputs = lm.translator.translate_batch(
            tokens,
            beam_size=BEAM_SIZE,
            num_hypotheses=1,
            length_penalty=LENGTH_PENALTY,
            replace_unknowns=True,
            max_decoding_length=MAX_DECODING_LENGTH,
            max_input_length=0,
            **kwargs,
        )
        values = []
        for out in outputs:
            value = lm.tokenizer.decode(out.hypotheses[0])
            if prefix and value.startswith(prefix):
                value = value[len(prefix) :]
            values.append(value.strip())
        return values

    def _reload_float32(self, lm: _LoadedModel) -> _LoadedModel:
        """Replace a loaded model with a full-precision instance (kept for this session)."""
        key = lm.model.direction
        new = _LoadedModel(lm.model, compute_type="float32")
        old = self._loaded.get(key)
        self._loaded[key] = new
        if old is not None and old is not new:
            old.close()
        return new

    def close(self) -> None:
        self.unload_all()
