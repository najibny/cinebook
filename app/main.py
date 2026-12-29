"""
main.py — نقطة بداية تطبيق FastAPI.

المسؤولية: تجميع الأجزاء فقط (Composition Root):
  إنشاء التطبيق ← ربط قاعدة البيانات ← تسجيل الـ routers ← تحويل أخطاء الخدمات إلى ردود HTTP.

create_app(database_url) دالة مصنع: تسمح للاختبارات بإنشاء تطبيق كامل على قاعدة بيانات مؤقتة،
بينما `app` في آخر الملف هو التطبيق الحقيقي الذي يشغّله uvicorn.

التشغيل:   uvicorn app.main:app --reload
"""

from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler as default_http_handler
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.auth import install_auth
from app.i18n import lang
from app.config import settings
from app.database import create_db_engine, create_session_factory, init_db
from app.routers import bookings, dashboard, health, movies, admin_extra, admin_movies, admin_schedule, pages_cinema, pages_booking, pages_staff, rooms, showtimes
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.templating import render
from app.services.errors import ConflictError, InvalidDataError, NotFoundError, ServiceError

# تحويل نوع الخطأ إلى كود HTTP (انظر app/services/errors.py)
_STATUS_BY_ERROR = {InvalidDataError: 422, NotFoundError: 404, ConflictError: 409}


def create_app(database_url: Optional[str] = None) -> FastAPI:
    engine = create_db_engine(database_url)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        init_db(engine)  # ينشئ المجلد والجداول إن لم تكن موجودة (لا يمسح بيانات)
        yield
        engine.dispose()

    app = FastAPI(
        title=f"{settings.app_name} API",
        version=settings.app_version,
        description="Cinema booking backend (Phase 2). The premium web interface arrives in Phase 3.",
        lifespan=lifespan,
    )
    app.state.engine = engine
    app.state.session_factory = create_session_factory(engine)

    @app.exception_handler(ServiceError)
    async def handle_service_error(_request: Request, exc: ServiceError):
        status_code = _STATUS_BY_ERROR.get(type(exc), 400)
        return JSONResponse(status_code=status_code, content={"detail": exc.message})

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(request: Request, exc: StarletteHTTPException):
        """صفحة 404 مصممة لصفحات الموقع؛ أما الـ API فتبقى بصيغة JSON كما كانت."""
        api_prefixes = ("/api", "/static", "/health", "/docs", "/redoc", "/openapi")
        if exc.status_code in (404, 405) and not request.url.path.startswith(api_prefixes):
            return render(request, "errors/404.html", status_code=exc.status_code, page_url="/")
        return await default_http_handler(request, exc)

    @app.exception_handler(RequestValidationError)
    async def handle_bad_address(request: Request, exc: RequestValidationError):
        """A mistyped page address (/book/abc) gets the site's error page; the API keeps its JSON."""
        if request.method == "GET" and not request.url.path.startswith("/api"):
            return render(request, "errors/404.html", status_code=404, page_url="/")
        return await request_validation_exception_handler(request, exc)

    @app.middleware("http")
    async def set_language(request: Request, call_next):
        chosen = request.query_params.get("lang") or request.cookies.get("lang")
        chosen = "ar" if chosen == "ar" else "en"
        lang.set(chosen)
        response = await call_next(request)
        if "lang" in request.query_params and "preview" not in request.query_params:
            response.set_cookie("lang", chosen, max_age=31536000, samesite="lax")
        return response

    install_auth(app)  # server-side sign-in for Administration and Reception

    # ملفات static (ملصقات وخلفيات الأفلام المحلية في المراحل القادمة)
    app.mount("/static", StaticFiles(directory=settings.static_dir), name="static")

    for module in (health, movies, rooms, showtimes, bookings, dashboard, pages_cinema, pages_booking, pages_staff, admin_movies, admin_schedule, admin_extra):
        app.include_router(module.router)
    return app


app = create_app()
