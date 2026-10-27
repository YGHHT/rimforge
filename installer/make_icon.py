"""Generate assets/rimforge.ico from the app's brand colours.

Reproducible so the installer and the exe always share one icon.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "rimforge.ico"

BG = (20, 22, 26, 255)
BAR = (224, 139, 62, 255)
BAR_DIM = (162, 156, 143, 255)


def draw(size: int) -> Image.Image:
    scale = size / 256
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw_ctx = ImageDraw.Draw(image)

    radius = int(52 * scale)
    draw_ctx.rounded_rectangle((0, 0, size - 1, size - 1), radius=radius, fill=BG)

    # Three load-order bars: long, medium, short — the sorting motif.
    bar_height = int(26 * scale)
    gap = int(24 * scale)
    left = int(52 * scale)
    widths = (int(152 * scale), int(112 * scale), int(72 * scale))
    top = int(62 * scale)
    for index, width in enumerate(widths):
        y = top + index * (bar_height + gap)
        colour = BAR if index == 0 else (BAR if index == 1 else BAR_DIM)
        draw_ctx.rounded_rectangle(
            (left, y, left + width, y + bar_height),
            radius=int(bar_height / 2),
            fill=colour,
        )
    return image


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    sizes = [16, 24, 32, 48, 64, 128, 256]
    frames = [draw(size) for size in sizes]
    frames[-1].save(OUT, format="ICO", sizes=[(size, size) for size in sizes], append_images=frames[:-1])
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
