"""Generate simple placeholder PWA icons (amber beer glass on dark). Replace with real art anytime."""
from pathlib import Path
from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / "docs" / "icons"
OUT.mkdir(parents=True, exist_ok=True)

def make(size: int) -> Image.Image:
    img = Image.new("RGB", (size, size), "#14110f")
    d = ImageDraw.Draw(img)
    s = size / 512
    # glass body
    d.polygon([(150*s, 120*s), (362*s, 120*s), (335*s, 420*s), (177*s, 420*s)], fill="#f2a31b")
    # foam
    d.rounded_rectangle((140*s, 90*s, 372*s, 160*s), radius=30*s, fill="#fff3d6")
    # handle
    d.arc((330*s, 170*s, 440*s, 340*s), 270, 90, fill="#f2a31b", width=int(26*s))
    # radar ring
    d.arc((90*s, 60*s, 422*s, 460*s), 200, 340, fill="#14110f", width=int(6*s))
    return img

for n, name in [(512, "icon-512.png"), (192, "icon-192.png"), (180, "icon-180.png")]:
    make(n).save(OUT / name)
print("icons written to", OUT)
