"""Non-interactive self-test used to verify a build (including the frozen .exe).

    TypoGrammarTranslate.exe --self-test report.json [--models-dir DIR]

Translates a sample with every installed approved model, enumerates speech
voices and records timings and peak memory. No network access is performed.
"""

from __future__ import annotations

import ctypes
import json
import sys
import time
from pathlib import Path

from . import __version__
from .core import language_policy as policy
from .core.exceptions import NonEnglishPairError
from .core.translator import TranslationEngine

SAMPLES = {
    "en": "Learning a new language opens doors to new opportunities. The meeting starts at 3:30 p.m.",
    "ar": "تعلم لغة جديدة يفتح أبوابا للفرص الجديدة.",
    "fr": "Bonjour, comment allez-vous ? Il fait beau aujourd'hui.",
    "es": "El tren sale a las 8:15. ¿Quieres venir conmigo?",
    "pt": "Eu gosto de ler livros. O preço é 12,50 euros.",
    "de": "Das Wetter ist heute schön. Ich habe 3 Katzen.",
    "it": "Dove si trova la stazione? Grazie mille.",
    "ru": "Привет! Как дела? Сегодня 25 градусов.",
    "id": "Saya suka makan nasi goreng. Berapa harganya?",
    "ja": "今日はいい天気ですね。駅はどこですか？",
    "zh": "今天天气很好。火车站在哪里？",
}


def _memory_mb() -> dict:
    if sys.platform != "win32":
        return {}

    class PMC(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
                    ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t)]

    pmc = PMC()
    pmc.cb = ctypes.sizeof(PMC)
    k32 = ctypes.windll.kernel32
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    psapi = ctypes.windll.psapi
    psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(PMC), ctypes.c_ulong]
    psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb)
    return {"working_set_mb": round(pmc.WorkingSetSize / 2**20, 1),
            "peak_working_set_mb": round(pmc.PeakWorkingSetSize / 2**20, 1)}


def run(report_path: Path, models_dir: Path | None = None) -> int:
    from .services.settings_service import SettingsService
    from .services.speech_service import SapiBackend, select_voice

    started = time.perf_counter()
    if models_dir is None:
        models_dir = SettingsService().settings.effective_models_dir()
    report: dict = {"version": __version__, "frozen": bool(getattr(sys, "frozen", False)),
                    "models_dir": str(models_dir), "directions": {}, "ok": True}
    engine = TranslationEngine(models_dir, max_chars=50_000)
    report["memory_before_models"] = _memory_mb()
    for src, tgt in sorted(policy.PERMITTED_DIRECTIONS):
        entry: dict = {"installed": engine.is_installed(src, tgt)}
        if entry["installed"]:
            t0 = time.perf_counter()
            try:
                out = engine.translate(SAMPLES[src], src, tgt)
                entry.update(ok=bool(out.strip()) and "�" not in out, output=out,
                             seconds=round(time.perf_counter() - t0, 2),
                             model_version=engine.installed_models()[(src, tgt)].version)
            except Exception as exc:  # report, don't crash
                cause = exc.__cause__
                detail = f" (cause: {type(cause).__name__}: {cause})" if cause else ""
                entry.update(ok=False, error=f"{type(exc).__name__}: {exc}{detail}")
            report["ok"] &= entry["ok"]
        report["directions"][f"{src}-{tgt}"] = entry
    report["memory_after_models"] = _memory_mb()
    try:
        policy.validate_direction("fr", "de")
        report["policy_blocks_fr_de"] = False
        report["ok"] = False
    except NonEnglishPairError:
        report["policy_blocks_fr_de"] = True
    backend = SapiBackend()
    voices = backend.list_voices() if backend.available else []
    report["speech"] = {
        "available": backend.available,
        "voices": [{"name": v.name, "lcids": [hex(x) for x in v.lcids], "source": v.source} for v in voices],
        "languages_with_voice": [c for c in policy.SUPPORTED_CODES if select_voice(voices, c)],
    }
    backend.close()
    engine.close()
    report["total_seconds"] = round(time.perf_counter() - started, 2)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if report["ok"] else 1


def main(argv: list[str]) -> int:
    args = argv[argv.index("--self-test") + 1:]
    if not args:
        return 2
    report = Path(args[0])
    models = None
    if "--models-dir" in args:
        models = Path(args[args.index("--models-dir") + 1])
    return run(report, models)
