"""
errors.py — أنواع الأخطاء الخاصة بقواعد العمل.

هذه البديل المطوَّر لنمط (success, message) الذي استخدمناه في data_store.py (النسخة v0.2):
بدل إرجاع (False, "رسالة") نرفع استثناءً يحمل الرسالة، فلا يمكن نسيان فحص النتيجة.

    InvalidDataError ← بيانات غير صالحة (مثل عنوان فارغ، مقعد خاطئ)        → HTTP 422
    NotFoundError    ← عنصر غير موجود (فيلم، صالة، عرض، حجز)               → HTTP 404
    ConflictError    ← تعارض مع الحالة الحالية (مكرر، مقعد محجوز، تداخل)    → HTTP 409
"""


class ServiceError(Exception):
    def __init__(self, message: str, code: str = "", detail: str = ""):
        super().__init__(message)
        self.message = message
        self.code = code      # stable key the web pages translate
        self.detail = detail  # e.g. the seat labels


class InvalidDataError(ServiceError):
    pass


class NotFoundError(ServiceError):
    pass


class ConflictError(ServiceError):
    pass
