"""Generate application icons and the transparent sidebar mark from the
official TypoGrammar logo (resources/branding/logo_original.jpeg).

The artwork is not redrawn: pixels are taken from the supplied logo. The navy
background is keyed out for the transparent mark, and the icon places the
original mark on the brand navy with a rounded-square shape.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "src" / "typogrammar_translate" / "resources"
SRC = RES / "branding" / "logo_original.jpeg"

WHITE = np.array([245, 245, 248], dtype=np.float32)
YELLOW = np.array([250, 190, 20], dtype=np.float32)


def main() -> int:
    img = Image.open(SRC).convert("RGB")
    arr = np.asarray(img).astype(np.float32)
    h, w, _ = arr.shape
    # Brand navy sampled from the border of the original artwork.
    border = np.concatenate([arr[:20].reshape(-1, 3), arr[-20:].reshape(-1, 3)])
    navy = np.median(border, axis=0)

    d_white = np.linalg.norm(arr - WHITE, axis=2)
    d_yellow = np.linalg.norm(arr - YELLOW, axis=2)
    target = np.where((d_yellow < d_white)[..., None], YELLOW, WHITE)
    span = np.linalg.norm(target - navy, axis=2)
    dist = np.linalg.norm(arr - navy, axis=2)
    alpha = np.clip((dist / span - 0.12) / 0.76, 0, 1)

    ys, xs = np.where(alpha > 0.5)
    pad = 6
    y0, y1 = max(ys.min() - pad, 0), min(ys.max() + pad, h)
    x0, x1 = max(xs.min() - pad, 0), min(xs.max() + pad, w)

    rgba = np.dstack([target, alpha * 255]).astype(np.uint8)[y0:y1, x0:x1]
    mark = Image.fromarray(rgba, "RGBA")
    mark.save(RES / "branding" / "logo_mark.png", optimize=True)
    print("navy", navy.round(), "mark", mark.size)

    navy_rgb = tuple(int(c) for c in navy)
    size = 1024
    icon = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size - 1, size - 1], radius=int(size * 0.22), fill=255)
    bg = Image.new("RGBA", (size, size), navy_rgb + (255,))
    icon.paste(bg, (0, 0), mask)
    inner = int(size * 0.70)
    mw, mh = mark.size
    scale = inner / max(mw, mh)
    m = mark.resize((round(mw * scale), round(mh * scale)), Image.LANCZOS)
    icon.alpha_composite(m, ((size - m.width) // 2, (size - m.height) // 2))
    icon.save(RES / "icons" / "app_icon.png", optimize=True)
    icon.resize((256, 256), Image.LANCZOS).save(RES / "icons" / "app_icon_256.png", optimize=True)
    icon.save(RES / "icons" / "app_icon.ico",
              sizes=[(16, 16), (20, 20), (24, 24), (32, 32), (40, 40), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("icons written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
