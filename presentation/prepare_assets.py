from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "presentation" / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)

CROPS = {
    "overview-crop.png": (ROOT / "presentation" / "screenshots" / "overview.png", (455, 0, 2880, 1330)),
    "workflow-c-crop.png": (ROOT / "presentation" / "screenshots" / "workflow-c.png", (470, 0, 2880, 1360)),
    "evidence-c.png": (ROOT / "docs" / "screenshots" / "qa-finding-c.png", (500, 2225, 2020, 3615)),
    "resolved-c-crop.png": (ROOT / "presentation" / "screenshots" / "finding-c-resolved.png", (470, 40, 2880, 1650)),
    "audit-crop.png": (ROOT / "presentation" / "screenshots" / "audit-trail.png", (450, 95, 2880, 1705)),
}

for name, (source, box) in CROPS.items():
    image = Image.open(source).convert("RGB")
    cropped = image.crop(box)
    cropped.save(ASSETS / name, optimize=True)
    print(name, cropped.size)
