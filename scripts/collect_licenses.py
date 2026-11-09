"""Copy the license files of every bundled runtime dependency into licenses/.

Run from the build environment before packaging:
    python scripts/collect_licenses.py
"""

from __future__ import annotations

import sys
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "licenses" / "packages"

# Distribution name -> SPDX identifier (for packages whose wheels ship no text,
# the shared full text in licenses/ applies).
RUNTIME = {
    "argostranslate": "MIT",
    "ctranslate2": "MIT",
    "sentencepiece": "Apache-2.0",
    "sacremoses": "MIT",
    "PySide6_Essentials": "LGPL-3.0-only (see ../LGPL-3.0.txt and ../GPL-3.0.txt)",
    "shiboken6": "LGPL-3.0-only (see ../LGPL-3.0.txt and ../GPL-3.0.txt)",
    "numpy": "BSD-3-Clause",
    "PyYAML": "MIT",
    "regex": "Apache-2.0",
    "click": "BSD-3-Clause",
    "joblib": "BSD-3-Clause",
    "tqdm": "MPL-2.0 AND MIT",
    "colorama": "BSD-3-Clause",
    "pywin32": "PSF-2.0",
}


def license_files(dist: metadata.Distribution) -> list[tuple[str, str]]:
    found = []
    for f in dist.files or []:
        parts = [p.lower() for p in f.parts]
        name = parts[-1]
        in_meta = parts[0].endswith(".dist-info")
        if in_meta and (name.startswith(("license", "licence", "copying", "notice"))
                        or "licenses" in parts):
            try:
                found.append(("/".join(f.parts[1:]), Path(f.locate()).read_text(encoding="utf-8", errors="replace")))
            except (OSError, FileNotFoundError):
                continue
    return found


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    index = ["# Bundled package licenses", ""]
    for name, spdx in RUNTIME.items():
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            print(f"warning: {name} not installed", file=sys.stderr)
            continue
        version = dist.version
        files = [f for f in license_files(dist) if "Qt-Commercial" not in f[0]]
        target = OUT / f"{name}-{version}.txt"
        chunks = [f"{name} {version}\nLicense: {spdx}\n"]
        home = dist.metadata.get("Home-page") or ""
        if home:
            chunks.append(f"Home page: {home}\n")
        for rel, text in files:
            chunks.append(f"\n----- {rel} -----\n{text}")
        if not files:
            chunks.append("\n(The distribution ships no license file; the full standard text of the "
                          "license named above is in the licenses/ folder.)\n")
        target.write_text("".join(chunks), encoding="utf-8")
        index.append(f"- {name} {version}: {spdx}")
    py_license = Path(sys.base_prefix) / "LICENSE.txt"
    if py_license.exists():
        (OUT / f"Python-{sys.version.split()[0]}.txt").write_text(
            py_license.read_text(encoding="utf-8", errors="replace"), encoding="utf-8")
        index.append(f"- Python {sys.version.split()[0]}: PSF-2.0")
    (OUT / "INDEX.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    print("\n".join(index))
    return 0


if __name__ == "__main__":
    sys.exit(main())
