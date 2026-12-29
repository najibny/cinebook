"""
seats.py — منطق المقاعد (دوال نقية: لا قاعدة بيانات ولا HTTP).

قاعدة تسمية المقاعد:
    الصف = حرف إنجليزي كبير يبدأ من A (الصف الأول A، الثاني B ... حتى Z كحد أقصى 26 صفاً).
    المقعد = رقم يبدأ من 1 بدون أصفار بادئة.
    أمثلة صحيحة: A1  B12  Z30      أمثلة خاطئة: A0  A01  AA1  1A  a-1

صالة 3 صفوف × 4 مقاعد تنتج: A1 A2 A3 A4 B1 B2 B3 B4 C1 C2 C3 C4
(لا نخزّن المقاعد في جدول؛ تُشتق من أبعاد الصالة — قرار لتبسيط قاعدة البيانات.)
"""

import re
from typing import List, Optional, Tuple

_SEAT_LABEL_PATTERN = re.compile(r"^([A-Z])([1-9][0-9]*)$")


def row_letter(row_index: int) -> str:
    """رقم الصف بدءاً من 0 ← حرفه (0→A, 1→B ...)."""
    if not 0 <= row_index < 26:
        raise ValueError("row_index must be between 0 and 25")
    return chr(ord("A") + row_index)


def generate_seat_labels(row_count: int, seats_per_row: int) -> List[str]:
    """كل مقاعد الصالة بالترتيب: صف بعد صف."""
    return [
        f"{row_letter(row)}{number}"
        for row in range(row_count)
        for number in range(1, seats_per_row + 1)
    ]


def normalize_label(raw: str) -> str:
    """يقبل المدخل بأحرف صغيرة ومسافات (' b12 ' ← 'B12') قبل التحقق منه."""
    return raw.strip().upper()


def parse_seat_label(label: str) -> Optional[Tuple[int, int]]:
    """يرجع (رقم الصف من 0، رقم المقعد من 1) أو None إذا كان الشكل غير صحيح."""
    match = _SEAT_LABEL_PATTERN.match(label)
    if not match:
        return None
    return ord(match.group(1)) - ord("A"), int(match.group(2))


def is_valid_for_room(label: str, row_count: int, seats_per_row: int) -> bool:
    """هل المقعد صحيح الشكل **وموجود فعلاً** في صالة بهذه الأبعاد؟"""
    parsed = parse_seat_label(label)
    if parsed is None:
        return False
    row_index, number = parsed
    return row_index < row_count and number <= seats_per_row


def seat_sort_key(label: str) -> Tuple[int, int]:
    """ترتيب طبيعي: A2 قبل A10 (وليس ترتيباً نصياً)."""
    return parse_seat_label(label) or (99, 0)
