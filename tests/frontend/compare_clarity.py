"""Preserve native-pixel before/after and approved-reference comparisons."""
from pathlib import Path
import json
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "outputs/frontend-clarity-20261019"


def compare(left, right, labels, destination):
    left = Image.open(left).convert("RGB")
    right = Image.open(right).convert("RGB")
    assert left.size == right.size
    width, height = left.size
    canvas = Image.new("RGB", (2 * width + 20, height + 44), "#e5e7eb")
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.truetype("C:/Windows/Fonts/cour.ttf", 20)
    draw.text((18, 10), labels[0], font=font, fill="#17191c")
    draw.text((width + 38, 10), labels[1], font=font, fill="#17191c")
    canvas.paste(left, (0, 44))
    canvas.paste(right, (width + 20, 44))
    canvas.save(destination, quality=94)


def main():
    for name, source in (("dashboard", "brand-source-dashboard.png"),
                         ("settings", "approved-settings-source.png")):
        actual = OUTPUT / "after" / f"{name}-1448x1086-dpr1.png"
        compare(OUTPUT / "before" / f"{name}-1448x1086-dpr1.png", actual,
                ("BEFORE - running application", "AFTER - running application"),
                OUTPUT / f"{name}-before-after.jpg")
        compare(ROOT / "app/static/images/approved-ui" / source, actual,
                ("APPROVED REFERENCE", "REFINED - real saved-data QA copy"),
                OUTPUT / f"{name}-reference-comparison.jpg")
    audit = json.loads((OUTPUT / "after/clarity-audit.json").read_text(encoding="utf-8"))
    summary = []
    for page in audit["audits"]:
        summary.append({
            "page": page["name"], "viewport": page["viewport"], "dpr": page["dpr"],
            "minimum_font_px": page["minimumFont"],
            "font_families": sorted({f["family"] for f in page["fonts"]}),
            "minimum_measured_text_contrast": min(c["ratio"] for c in page["contrast"] if c["ratio"] is not None),
            "bottom_scroll_clearance_px": page["bottomClearance"],
            "artwork_css_dimensions": [{"width": a["width"], "height": a["height"]} for a in page["artwork"]],
            "page_overflow": page["pageOverflow"], "overlaps": page["overlaps"],
            "foreground_effects": page["effects"], "portrait_count": page["photoAvatars"],
        })
    (OUTPUT / "computed-rendering-summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("Four native-size comparisons and computed rendering summary saved.")


if __name__ == "__main__":
    main()
