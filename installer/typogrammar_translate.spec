# PyInstaller spec for TypoGrammar Translate (Windows, one-folder build).
# Build with:  pyinstaller installer/typogrammar_translate.spec --noconfirm
# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

ROOT = Path(SPECPATH).parent  # noqa: F821 - provided by PyInstaller
SRC = ROOT / "src"
PKG = SRC / "typogrammar_translate"

datas = [
    (str(PKG / "resources"), "typogrammar_translate/resources"),
    (str(ROOT / "LICENSE"), "."),
    (str(ROOT / "THIRD_PARTY_NOTICES.md"), "."),
    (str(ROOT / "licenses"), "licenses"),
]
datas += collect_data_files("sacremoses")
binaries = collect_dynamic_libs("ctranslate2")

# delvewheel-repaired wheels keep their private DLLs in "<pkg>.libs"; PyInstaller
# may skip some of them (e.g. sentencepiece's msvcp140-<hash>.dll), so add them
# explicitly to the location the package's __init__ expects.
import importlib.util  # noqa: E402

for _pkg in ("sentencepiece", "numpy"):
    _spec = importlib.util.find_spec(_pkg)
    if _spec and _spec.origin:
        _libs = Path(_spec.origin).parent.parent / f"{_pkg}.libs"
        if _libs.is_dir():
            binaries += [(str(p), f"{_pkg}.libs") for p in _libs.glob("*.dll")]

hiddenimports = [
    "argostranslate.apply_bpe",
    "sacremoses.tokenize",
    "sacremoses.normalize",
    "win32com.client",
    "pythoncom",
    "pywintypes",
]

excludes = [
    # Never bundle Argos's optional heavy splitters or anything that pulls PyTorch.
    "torch", "stanza", "spacy", "minisbd", "onnxruntime",
    "argostranslate.translate", "argostranslate.sbd", "argostranslate.package",
    "argostranslate.settings", "argostranslate.networking",
    "tkinter", "test", "IPython", "matplotlib", "PIL",
    "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtSql",
    "PySide6.QtTest", "PySide6.QtDBus", "PySide6.QtOpenGL", "PySide6.QtPdf",
]

a = Analysis(  # noqa: F821
    [str(ROOT / "scripts" / "launcher.py")],
    pathex=[str(SRC)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=excludes,
    noarchive=False,
    optimize=1,
)

# Drop Qt translations and unused plugins to keep the bundle small.
def _keep(entry):
    name = entry[0].replace("\\", "/").lower()
    if "pyside6/translations/" in name:
        return False
    for plugin in ("qtvirtualkeyboard", "qwebgl", "qtwebview", "networkinformation", "tls/",
                   "qmltooling", "geoservices", "sensors", "position"):
        if f"plugins/{plugin}" in name:
            return False
    return True


a.datas = [d for d in a.datas if _keep(d)]
a.binaries = [b for b in a.binaries if _keep(b)]

pyz = PYZ(a.pure)  # noqa: F821

exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="TypoGrammarTranslate",
    icon=str(PKG / "resources" / "icons" / "app_icon.ico"),
    version=str(ROOT / "installer" / "version_info.txt"),
    console=False,
    disable_windowed_traceback=False,
    upx=False,
    target_arch="x86_64",
)

coll = COLLECT(  # noqa: F821
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="TypoGrammarTranslate",
)
