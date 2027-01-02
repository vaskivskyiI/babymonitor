"""One-off script to generate PWA PNG icons (not a runtime dependency)."""
import os

from PIL import Image, ImageDraw

BG = (43, 60, 91, 255)  # #2b3c5b
FG = (251, 248, 241, 255)  # #fbf8f1
GOLD = (210, 185, 138, 255)  # #d2b98a


def _draw_child(draw: ImageDraw.ImageDraw, ox: float, oy: float, s: float) -> None:
    """A smiling face with a curl, on a 192-unit grid (same as icon.svg)."""

    def box(*xy):
        return [v * s + (ox if i % 2 == 0 else oy) for i, v in enumerate(xy)]

    for x in (48, 144):  # ears
        draw.ellipse(box(x - 13, 91, x + 13, 117), fill=FG)
    draw.ellipse(box(46, 54, 146, 154), fill=FG)
    draw.arc(box(84, 28, 112, 62), 90, 380, fill=GOLD, width=round(8 * s))  # curl
    for x in (78, 114):  # eyes
        draw.ellipse(box(x - 6, 92, x + 6, 104), fill=BG)
    draw.arc(box(76, 92, 116, 132), 25, 155, fill=BG, width=round(7 * s))  # smile


def _render(size: int, scale: float, rounded: bool) -> Image.Image:
    big = size * 4  # drawn large and scaled down for smooth edges
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0) if rounded else BG)
    draw = ImageDraw.Draw(img)
    if rounded:
        draw.rounded_rectangle([0, 0, big, big], radius=int(big * 0.21), fill=BG)
    pad = big * (1 - scale) / 2
    _draw_child(draw, pad, pad, big * scale / 192)
    return img.resize((size, size), Image.LANCZOS)


def draw_icon(size: int) -> Image.Image:
    """'any' purpose icon: rounded-square badge, transparent outside it."""
    return _render(size, 1, True)


def draw_icon_maskable(size: int) -> Image.Image:
    """Maskable icon: solid background edge-to-edge, content within the ~80% safe zone."""
    return _render(size, 0.8, False)


def main():
    out_dir = os.path.join(os.path.dirname(__file__), "..", "app", "static")
    draw_icon(192).save(os.path.join(out_dir, "icon-192.png"))
    draw_icon(512).save(os.path.join(out_dir, "icon-512.png"))
    draw_icon_maskable(192).save(os.path.join(out_dir, "icon-192-maskable.png"))
    draw_icon_maskable(512).save(os.path.join(out_dir, "icon-512-maskable.png"))
    print("icons written")


if __name__ == "__main__":
    main()
