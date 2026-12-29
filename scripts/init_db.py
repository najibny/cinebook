"""
init_db.py — تهيئة قاعدة البيانات يدوياً.

التشغيل (من مجلد المشروع):   python -m scripts.init_db

ينشئ ملف data/cinebook.db والجداول إن لم تكن موجودة. آمن عند التكرار ولا يمسح أي بيانات.
(التطبيق نفسه يفعل نفس الشيء تلقائياً عند التشغيل، لكن هذا الأمر يجعل الخطوة صريحة وقابلة للشرح.)
"""

from sqlalchemy import inspect

from app.config import settings
from app.database import create_db_engine, init_db


def main() -> None:
    engine = create_db_engine()
    init_db(engine)
    tables = sorted(inspect(engine).get_table_names())
    print(f"Database file : {settings.database_path}")
    print(f"Tables        : {', '.join(tables)}")
    engine.dispose()


if __name__ == "__main__":
    main()
