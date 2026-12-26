"""Generate the PWA PNG icons from the favicon motif, locally.

Same drawing as frontend-app/public/favicon.svg (navy rounded
square, gold arc, ivory circle) rendered with Pillow at 4x and
downscaled, so the manifest can offer real 192/512 install icons
plus a full-bleed maskable 512. No network, no external assets.

Run:  python3 scripts/generate_icons.py
Needs Pillow (pip install pillow) in the Python you run it with.
"""

import os

from PIL import Image, ImageDraw

NAVY = (16, 36, 62, 255)      # #10243e
GOLD = (201, 162, 39, 255)    # #c9a227
IVORY = (247, 241, 227, 255)  # #f7f1e3
OUT_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "frontend-app",
    "public",
)
SS = 4  # supersampling factor for smooth edges


def _cubic(p0, p1, p2, p3, steps=64):
    """Sample the favicon arc: M14 42 c8-14 28-14 36 0 (64-unit box)."""
    points = []
    for i in range(steps + 1):
        t = i / steps
        x = (
            (1 - t) ** 3 * p0[0]
            + 3 * (1 - t) ** 2 * t * p1[0]
            + 3 * (1 - t) * t**2 * p2[0]
            + t**3 * p3[0]
        )
        y = (
            (1 - t) ** 3 * p0[1]
            + 3 * (1 - t) ** 2 * t * p1[1]
            + 3 * (1 - t) * t**2 * p2[1]
            + t**3 * p3[1]
        )
        points.append((x, y))
    return points


def _draw(size: int, maskable: bool) -> Image.Image:
    canvas = size * SS
    img = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    if maskable:
        # Full bleed; motif inside the central 80% safe zone.
        draw.rectangle([0, 0, canvas, canvas], fill=NAVY)
        scale = canvas * 0.8 / 64
        offset = canvas * 0.1
    else:
        draw.rounded_rectangle(
            [0, 0, canvas - 1, canvas - 1],
            radius=canvas * 14 / 64,
            fill=NAVY,
        )
        scale = canvas / 64
        offset = 0

    def pt(x, y):
        return (offset + x * scale, offset + y * scale)

    arc = [pt(x, y) for x, y in _cubic((14, 42), (22, 28), (42, 28), (50, 42))]
    # Stamp circles along the curve: a stroked polyline leaves seam
    # ticks at the joints; stamps give the SVG's smooth round caps.
    r = 2.5 * scale
    for x, y in arc:
        draw.ellipse([x - r, y - r, x + r, y + r], fill=GOLD)
    cx, cy = pt(32, 26)
    r = 7 * scale
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=IVORY)
    return img.resize((size, size), Image.LANCZOS)


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    for name, size, maskable in (
        ("icon-192.png", 192, False),
        ("icon-512.png", 512, False),
        ("icon-maskable-512.png", 512, True),
    ):
        path = os.path.join(OUT_DIR, name)
        _draw(size, maskable).save(path, format="PNG", optimize=True)
        print(f"{name}: {size}x{size}, {os.path.getsize(path)} bytes")


if __name__ == "__main__":
    main()
