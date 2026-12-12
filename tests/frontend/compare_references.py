"""Place unchanged approved references beside actual browser captures for review.

Operational data and mandated branding/fonts differ, so no pixel-identity score
is treated as an acceptance test. Geometry and readability are browser assertions.
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
REFERENCES = {
    "dashboard": "app/static/images/approved-ui/brand-source-dashboard.png",
    "settings": "app/static/images/approved-ui/approved-settings-source.png",
    "tools": "app/static/images/approved-ui/approved-tools-source.png",
    "start": "tests/frontend/references/start.png",
    "cases": "tests/frontend/references/cases.png",
}


def main():
    output = ROOT / "outputs/frontend-reconstruction"
    font = ImageFont.truetype("C:/Windows/Fonts/cour.ttf", 22)
    for name, reference in REFERENCES.items():
        source = Image.open(ROOT / reference).convert("RGB")
        actual = Image.open(output / f"{name}.png").convert("RGB")
        assert source.size == actual.size, (name, source.size, actual.size)
        width, height = source.size
        canvas = Image.new("RGB", (width * 2 + 20, height + 48), "#e5e7eb")
        draw = ImageDraw.Draw(canvas)
        draw.text((20, 12), "APPROVED REFERENCE", fill="#17191c", font=font)
        draw.text((width + 40, 12), "RUNNING APPLICATION — saved-data QA copy", fill="#17191c", font=font)
        canvas.paste(source, (0, 48))
        canvas.paste(actual, (width + 20, 48))
        canvas.save(output / f"{name}-comparison.jpg", quality=91)
    print("Five reference-size comparisons saved.")


if __name__ == "__main__":
    main()
