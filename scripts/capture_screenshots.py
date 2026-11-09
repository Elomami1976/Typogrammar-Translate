"""Launch the real application, perform a translation and save screenshots.

Usage:
    python scripts/capture_screenshots.py OUTPUT_DIR [--theme light|dark]

Uses the app's normal data directory unless TYPOGRAMMAR_DATA_DIR is set.
Requires the English->Arabic model to be installed for the translated example.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--theme", default="light")
    ap.add_argument("--size", default="1320x880")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    from PySide6.QtCore import QEventLoop, QTimer

    from typogrammar_translate.main import build_app

    app, ctx, win = build_app([sys.argv[0]])
    ctx.save_settings(theme=args.theme)
    w, h = (int(x) for x in args.size.split("x"))
    win.resize(w, h)
    win.show()

    def pump(seconds: float) -> None:
        end = time.time() + seconds
        while time.time() < end:
            app.processEvents(QEventLoop.AllEvents, 50)

    pump(0.8)
    page = win.translate_page
    page.set_pair("en", "ar")
    page.source_panel.set_text("Learning a new language opens doors to new opportunities.")
    if ctx.engine.is_installed("en", "ar"):
        page.translate()
        deadline = time.time() + 60
        while page.busy and time.time() < deadline:
            pump(0.1)
    pump(0.5)
    win.grab().save(str(args.out / f"translate_{args.theme}.png"))
    for key in ("models", "settings", "about"):
        win.show_page(key)
        pump(0.6)
        win.grab().save(str(args.out / f"{key}_{args.theme}.png"))
    win.show_page("translate")
    QTimer.singleShot(0, win.close)
    pump(0.5)
    ctx.shutdown()
    print("saved to", args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
