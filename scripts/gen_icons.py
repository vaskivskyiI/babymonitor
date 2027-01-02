"""One-off script to generate the icons and manifests of the colour themes (not a
runtime dependency). The usual ones, icon.svg and manifest.webmanifest, are
written by hand; the other themes are made from them."""
import json
import os

from PIL import Image, ImageDraw

# name: background, curl, and the page behind the start screen (as in style.css)
THEMES = {
    "": ("#2b3c5b", "#d2b98a", "#f5f4f1"),
    "-forest": ("#2a4a3a", "#d0b584", "#f3f5f0"),
    "-plum": ("#573049", "#d9b094", "#f6f2f3"),
    "-graphite": ("#34363b", "#c2b6a3", "#f4f4f4"),
}
FG = (251, 248, 241, 255)  # #fbf8f1


def _draw_child(draw: ImageDraw.ImageDraw, ox: float, oy: float, s: float, bg: str, curl: str) -> None:
    """A smiling face with a curl, on a 192-unit grid (same as icon.svg)."""

    def box(*xy):
        return [v * s + (ox if i % 2 == 0 else oy) for i, v in enumerate(xy)]

    for x in (48, 144):  # ears
        draw.ellipse(box(x - 13, 91, x + 13, 117), fill=FG)
    draw.ellipse(box(46, 54, 146, 154), fill=FG)
    draw.arc(box(84, 28, 112, 62), 90, 380, fill=curl, width=round(8 * s))  # curl
    for x in (78, 114):  # eyes
        draw.ellipse(box(x - 6, 92, x + 6, 104), fill=bg)
    draw.arc(box(76, 92, 116, 132), 25, 155, fill=bg, width=round(7 * s))  # smile


def _render(size: int, scale: float, rounded: bool, bg: str, curl: str) -> Image.Image:
    big = size * 4  # drawn large and scaled down for smooth edges
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0) if rounded else bg)
    draw = ImageDraw.Draw(img)
    if rounded:
        draw.rounded_rectangle([0, 0, big, big], radius=int(big * 0.21), fill=bg)
    pad = big * (1 - scale) / 2
    _draw_child(draw, pad, pad, big * scale / 192, bg, curl)
    return img.resize((size, size), Image.LANCZOS)


def draw_icon(size: int, bg: str, curl: str) -> Image.Image:
    """'any' purpose icon: rounded-square badge, transparent outside it."""
    return _render(size, 1, True, bg, curl)


def draw_icon_maskable(size: int, bg: str, curl: str) -> Image.Image:
    """Maskable icon: solid background edge-to-edge, content within the ~80% safe zone."""
    return _render(size, 0.8, False, bg, curl)


def main():
    out_dir = os.path.join(os.path.dirname(__file__), "..", "app", "static")
    with open(os.path.join(out_dir, "icon.svg"), encoding="utf-8") as f:
        svg = f.read()
    with open(os.path.join(out_dir, "manifest.webmanifest"), encoding="utf-8") as f:
        manifest = f.read()
    usual = THEMES[""]
    for name, (bg, curl, page) in THEMES.items():
        for size in (192, 512):
            draw_icon(size, bg, curl).save(os.path.join(out_dir, f"icon-{size}{name}.png"))
            draw_icon_maskable(size, bg, curl).save(os.path.join(out_dir, f"icon-{size}-maskable{name}.png"))
        if not name:
            continue
        with open(os.path.join(out_dir, f"icon{name}.svg"), "w", encoding="utf-8", newline="\n") as f:
            f.write(svg.replace(usual[0], bg).replace(usual[1], curl))
        data = json.loads(manifest)
        data.update(background_color=page, theme_color=bg)
        for icon in data["icons"]:
            icon["src"] = icon["src"].replace(".png", f"{name}.png")
        with open(os.path.join(out_dir, f"manifest{name}.webmanifest"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(data, f, indent=2)
            f.write("\n")
    print("icons written")


if __name__ == "__main__":
    main()
