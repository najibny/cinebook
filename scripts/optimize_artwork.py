"""
optimize_artwork.py — تجهيز صورة ملصق أو خلفية للويب (حتى تُضاف صور الإدارة لاحقاً).

الاستخدام (من مجلد المشروع):
    python -m scripts.optimize_artwork <ملف_المصدر> poster   <slug>
    python -m scripts.optimize_artwork <ملف_المصدر> backdrop <slug>

مثال:  python -m scripts.optimize_artwork C:\\Downloads\\dune.png poster dune
النتيجة: app/static/images/posters/dune.jpg  (أو backdrops/)  ثم ضع المسار في حقل
poster_path / backdrop_path للفيلم (مثلاً posters/dune.jpg).

ما يفعله:
  - يحافظ على نسبة أبعاد الصورة الأصلية (لا تمطيط ولا قص).
  - لا يكبّر الصورة أبداً (لا يخترع جودة غير موجودة)، ويصغّرها فقط إذا تجاوزت الحد.
  - يحوّلها إلى JPEG محسّن (progressive) ويحذف بيانات الوصف (metadata).
حدود الأبعاد: الملصق 800 بكسل عرضاً، والخلفية 1920 بكسل عرضاً.
يحتاج مكتبة Pillow (موجودة في requirements-dev.txt).
"""

import sys
from pathlib import Path

from PIL import Image

from app.config import settings

MAX_WIDTH = {"poster": 800, "backdrop": 1920}
QUALITY = {"poster": 84, "backdrop": 80}
FOLDER = {"poster": "posters", "backdrop": "backdrops"}


def optimize(source: Path, kind: str, slug: str) -> Path:
    image = Image.open(source).convert("RGB")
    original_size = image.size
    limit = MAX_WIDTH[kind]
    if image.width > limit:
        height = round(image.height * limit / image.width)
        image = image.resize((limit, height), Image.LANCZOS)
    target_dir = settings.static_dir / settings.images_subdir / FOLDER[kind]
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{slug}.jpg"
    image.save(target, "JPEG", quality=QUALITY[kind], optimize=True, progressive=True)
    print(f"{source.name}: {original_size[0]}x{original_size[1]} -> {image.width}x{image.height}, "
          f"{target.stat().st_size // 1024} KB  ->  {kind}s/{slug}.jpg")
    return target


def main() -> None:
    if len(sys.argv) != 4 or sys.argv[2] not in MAX_WIDTH:
        print(__doc__)
        raise SystemExit(1)
    optimize(Path(sys.argv[1]), sys.argv[2], sys.argv[3])


if __name__ == "__main__":
    main()
