"""Release check for the 18 approved translation models.

Steps (each optional):
  1. --index      Fetch the upstream Argos index and confirm every approved
                  direction is listed with the pinned version and URL.
  2. --download D Download every pinned package into folder D (skips files
                  already present) and verify size + SHA-256.
  3. --install M  Install verified packages from D into models folder M.
  4. --translate  Run real translations with the models in M and print them.

Example (full verification):
  python scripts/verify_models.py --index --download cache --install models --translate
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from typogrammar_translate.core import language_policy as policy  # noqa: E402
from typogrammar_translate.core import model_registry as registry  # noqa: E402
from typogrammar_translate.core.model_manager import ModelManager  # noqa: E402
from typogrammar_translate.core.translator import TranslationEngine  # noqa: E402
from typogrammar_translate.selftest import SAMPLES  # noqa: E402


def check_index() -> bool:
    req = urllib.request.Request(registry.ARGOS_INDEX_URL, headers={"User-Agent": "TypoGrammar-verify"})
    with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 - fixed https URL
        index = registry.parse_index(json.loads(resp.read()))
    ok = True
    for m in registry.PINNED_MODELS:
        remote = index.get(m.direction)
        if remote is None:
            print(f"MISSING  {m.source}->{m.target}: not in upstream index")
            ok = False
        elif not remote.is_pinned:
            print(f"CHANGED  {m.source}->{m.target}: upstream {remote.version} {remote.url} "
                  f"(pinned {m.version})")
            ok = False
        else:
            print(f"OK       {m.source}->{m.target} {m.version}")
    return ok


def download_all(dest: Path) -> bool:
    dest.mkdir(parents=True, exist_ok=True)
    ok = True
    for m in registry.PINNED_MODELS:
        path = dest / m.url.rsplit("/", 1)[-1]
        if not path.exists():
            print(f"download {m.url}")
            tmp = path.with_suffix(".part")
            req = urllib.request.Request(m.url, headers={"User-Agent": "TypoGrammar-verify"})
            with urllib.request.urlopen(req, timeout=60) as resp, open(tmp, "wb") as fh:  # noqa: S310
                while block := resp.read(1 << 20):
                    fh.write(block)
            tmp.replace(path)
        h = hashlib.sha256(path.read_bytes()).hexdigest()
        good = h == m.sha256 and path.stat().st_size == m.size
        ok &= good
        print(f"{'OK ' if good else 'BAD'} sha256 {path.name}")
    return ok


def install_all(cache: Path, models: Path) -> bool:
    engine = TranslationEngine(models)
    mgr = ModelManager(engine)
    ok = True
    for m in registry.PINNED_MODELS:
        path = cache / m.url.rsplit("/", 1)[-1]
        if not path.exists():
            print(f"skip {path.name} (not downloaded)")
            ok = False
            continue
        installed = mgr.install_archive(path)
        print(f"installed {installed.source}->{installed.target} {installed.version} verified={installed.verified}")
    engine.close()
    return ok


def translate_all(models: Path) -> bool:
    engine = TranslationEngine(models, max_chars=50_000)
    ok = True
    for src, tgt in sorted(policy.PERMITTED_DIRECTIONS):
        if not engine.is_installed(src, tgt):
            print(f"{src}->{tgt}: NOT INSTALLED")
            ok = False
            continue
        t0 = time.perf_counter()
        out = engine.translate(SAMPLES[src], src, tgt)
        good = bool(out.strip()) and "�" not in out
        ok &= good
        print(f"{src}->{tgt} [{time.perf_counter() - t0:.2f}s] {'OK ' if good else 'BAD'} {out}")
    engine.close()
    return ok


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--index", action="store_true")
    ap.add_argument("--download", type=Path)
    ap.add_argument("--install", type=Path, help="models folder to install into")
    ap.add_argument("--models", type=Path, help="models folder for --translate (default: --install)")
    ap.add_argument("--translate", action="store_true")
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ok = True
    if args.index:
        ok &= check_index()
    if args.download:
        ok &= download_all(args.download)
    if args.install:
        if not args.download:
            ap.error("--install requires --download (the verified package cache)")
        ok &= install_all(args.download, args.install)
    if args.translate:
        models = args.models or args.install
        if not models:
            ap.error("--translate requires --models or --install")
        ok &= translate_all(models)
    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
