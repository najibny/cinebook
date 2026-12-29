"""
artwork.py — ملصقات الأفلام وخلفياتها (ملفات محلية فقط).

القرار الهندسي: التطبيق لا يعتمد على أي خدمة صور خارجية. قاعدة البيانات تخزّن مساراً
نسبياً (مثل posters/midnight-meridian.jpg) داخل app/static/images/، وعند القراءة:
  - إذا كان الملف موجوداً فعلاً نرجع رابطه  /static/images/<المسار>
  - وإلا نرجع None، فتعرض الواجهة (في المرحلة 3) صورة بديلة (fallback).
بهذا لا تنكسر الواجهة أبداً بسبب صورة مفقودة، ويمكنك لاحقاً إضافة الصور النهائية فقط
بوضعها في المجلد المناسب (انظر app/static/README.md).
"""

from pathlib import Path
from typing import Optional

from app.config import settings


def validate_asset_path(path: Optional[str]) -> Optional[str]:
    """
    ينظّف مسار الصورة ويتأكد أنه مسار نسبي آمن داخل static/images.
    يرفع ValueError برسالة واضحة إذا كان المسار رابطاً خارجياً أو مطلقاً أو يحوي '..'.
    """
    if path is None:
        return None
    cleaned = path.strip().replace("\\", "/")
    if not cleaned:
        return None
    if cleaned.startswith("/") or ":" in cleaned or ".." in cleaned.split("/"):
        raise ValueError("must be a relative path inside static/images (no URLs, no '..')")
    return cleaned


def resolve_static_url(relative_path: Optional[str]) -> Optional[str]:
    """رابط الصورة إن وُجد الملف فعلاً، وإلا None."""
    if not relative_path:
        return None
    file_path: Path = settings.static_dir / settings.images_subdir / relative_path
    if file_path.is_file():
        return f"/static/{settings.images_subdir}/{relative_path}"
    return None


# ---------------------------------------------------------------------------
# سجل الأعمال الفنية (artwork.json): المصدر، الحالة، ونقاط التركيز (focus)
# ---------------------------------------------------------------------------
import json
from functools import lru_cache
from typing import Any, Dict


@lru_cache(maxsize=1)
def _registry() -> Dict[str, Dict[str, Any]]:
    path = settings.static_dir / settings.images_subdir / "artwork.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}   # الصفحات تعمل حتى لو غاب السجل (تُستعمل قيم افتراضية)


def artwork_info(relative_path: Optional[str]) -> Dict[str, Any]:
    """معلومات الملف من السجل ({} إن لم يكن مسجلاً)."""
    return _registry().get(relative_path or "", {}) if relative_path else {}


def artwork_focus(relative_path: Optional[str], kind: str = "desktop") -> str:
    """
    قيمة object-position للصورة: تحافظ على ظهور الموضوع الرئيسي عند القص.
    kind: desktop | mobile | poster
    """
    info = artwork_info(relative_path)
    if kind == "poster":
        return info.get("focus", "50% 50%")
    return info.get(f"focus_{kind}", "50% 50%")


def artwork_badge(*relative_paths: Optional[str]) -> Optional[str]:
    """شارة تنبيه (مثل 'Fan concept') إذا كان أي من الملفات موسوماً في السجل."""
    for path in relative_paths:
        badge = artwork_info(path).get("badge")
        if badge:
            return badge
    return None
