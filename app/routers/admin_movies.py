"""إدارة الأفلام. تنبيه: لا يوجد تسجيل دخول بعد؛ للتشغيل المحلي فقط."""
import io
import uuid
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from PIL import Image
from sqlalchemy.orm import Session

from app.config import settings
from app.models.movie import Movie
from app.timeutils import now_local
from app.routers.deps import get_db
from app.services import catalog_service, movie_service
from app.services.errors import InvalidDataError, ServiceError
from app.templating import render

router = APIRouter(include_in_schema=False)
URL = "/administration/movies"


def page(request, db, movie=None, values=None, error=None, status=200):
    if values is None:
        values = {c.name: getattr(movie, c.name) for c in movie.__table__.columns} if movie else {}
    show_form = bool(movie or error or "new" in request.query_params or request.method == "POST")
    listings = {x.movie.id: x for x in catalog_service.get_catalog(db, now_local())}
    upcoming = {k: x.upcoming_count for k, x in listings.items()}
    return render(request, "administration/movies.html", show_form=show_form, status_code=status, movie=movie, values=values,
                  error=error, next_show={k: x.next_showtime for k, x in listings.items()}, genres=sorted({"Action", "Adventure", "Animation", "Comedy", "Drama", "Fantasy", "Horror", "Mystery", "Romance", "Sci-Fi", "Thriller", "Documentary", *catalog_service.list_genres(db)}), saved="saved" in request.query_params, done=request.query_params.get("done", ""),
                  view=request.query_params.get("view", ""), upcoming=upcoming,
                  movies=movie_service.list_movies(db, archived=request.query_params.get("view") == "archived"))


@router.get("/administration/preview")
def preview(request: Request):
    item = catalog_service.MovieListing(movie=Movie(id=0, title=" ", genre=" ", duration_minutes=1))
    return render(request, "cinema/home.html", preview=True, overlay=True, hero=[item], hero_data=[],
                  now_showing=[], todays=[], today=now_local().date())


@router.get(URL)
def show(request: Request, edit: int = 0, db: Session = Depends(get_db)):
    return page(request, db, movie_service.get_movie(db, edit) if edit else None)


async def read_image(upload):
    if upload is None or not upload.filename:
        return None
    data = await upload.read(8_000_001)
    if len(data) > 8_000_000:
        raise InvalidDataError("Image must be 8 MB or smaller.")
    try:
        image = Image.open(io.BytesIO(data))
        if image.format not in ("JPEG", "PNG", "WEBP"):
            raise ValueError
        return image.convert("RGB")
    except Exception:
        raise InvalidDataError("Upload a valid JPG, PNG or WebP image.")


@router.post(URL)
async def save(request: Request, edit: int = 0, db: Session = Depends(get_db)):
    origin = request.headers.get("origin")
    if origin and urlsplit(origin).netloc != request.headers.get("host"):
        raise HTTPException(403)
    form = await request.form()
    movie = movie_service.get_movie(db, edit) if edit else None
    values = {k: v.strip() for k, v in form.items() if isinstance(v, str)}
    if values.get("genre") == "__custom":
        values["genre"] = values.get("genre_custom", "")
    try:
        images = {k: await read_image(form.get(k)) for k in ("poster", "backdrop")}
        saved = movie_service.save_movie(db, movie, values, images, settings.static_dir / settings.images_subdir)
    except ServiceError as exc:
        return page(request, db, movie, values, exc.message, 422)
    if values.get("next") == "showtime":
        return RedirectResponse(f"/administration/showtimes?movie={saved.id}", status_code=303)
    return RedirectResponse(URL + "?saved=1", status_code=303)
