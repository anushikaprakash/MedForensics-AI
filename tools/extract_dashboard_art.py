"""Extract decorative-only regions from the user-supplied dashboard golden master."""
from pathlib import Path
import argparse
from PIL import Image

parser = argparse.ArgumentParser()
parser.add_argument('source', type=Path)
args = parser.parse_args()
source = Image.open(args.source).convert('RGB')
assert source.size == (1536, 1024), source.size
target = Path(__file__).resolve().parents[1] / 'app/static/images/dashboard'
target.mkdir(parents=True, exist_ok=True)
source.crop((735, 80, 1035, 506)).save(target / 'heart.webp', quality=93)
source.crop((240, 80, 734, 177)).save(target / 'hospital.webp', quality=90)
landscape = source.crop((0, 919, 1200, 1024))
# Remove the original decorative footer lettering: new footer text is real HTML.
for x in range(430, 1080):
    above, below = landscape.getpixel((x, 51)), landscape.getpixel((x, 69))
    for y in range(52, 69):
        t = (y - 51) / 18
        landscape.putpixel((x, y), tuple(round(a * (1-t) + b*t) for a, b in zip(above, below)))
landscape.save(target / 'mountains.webp', quality=91)
print('Golden master: 1536 x 1024; decorative crops saved:', target)
print('Sampled palette:', {str(p): source.getpixel(p) for p in [(5, 300), (1200, 160), (1186, 110), (100, 700)]})
