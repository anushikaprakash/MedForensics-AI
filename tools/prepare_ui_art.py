"""Crop only decorative regions explicitly permitted by the UI specification."""
from pathlib import Path
from PIL import Image
root = Path(__file__).resolve().parents[1]
out = root / 'app/static/images/medforensics'
out.mkdir(parents=True, exist_ok=True)
source = Image.open(Path.home() / 'Downloads/ChatGPT Image Sep 10, 2026, 11_01_07 PM.png')
source.crop((238, 80, 1171, 510)).save(out / 'hero-extraction.png')
source.crop((0, 910, 430, 1024)).save(out / 'mountain-detail.webp', quality=95)
art = Image.open(Path.home() / '.codex/generated_images/019fbd51-7c5e-7703-b766-1cf78ee671ac/exec-f8b8c4e2-0139-41e2-88c3-49e46b0e9b69.png')
art.save(out / 'login-hospital.webp', quality=95)
