"""
pages_cinema.py — صفحات الزبون (HTML). منفصلة عن مسارات الـ API (api_*).

كل دالة هنا رفيعة: تجلب البيانات من الخدمات ثم تعرض قالباً.
المسارات:  /   /movies   /movies/{id}   /showtimes   /preview/seat-map
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.routers.deps import get_db
from app.services import catalog_service, movie_service
from app.services.errors import NotFoundError
from app.templating import hero_payload, render
from app.timeutils import now_local

router = APIRouter(include_in_schema=False)


@router.get("/")
def home(request: Request, db: Session = Depends(get_db)):
    now = now_local()
    everything = catalog_service.get_catalog(db, now)
    listings = [x for x in everything if x.upcoming]
    hero = catalog_service.current_hero(db, now)
    return render(
        request, "cinema/home.html", active="home", overlay=bool(hero),
        today=now.date(),
        hero=hero,
        hero_data=[hero_payload(item, now.date()) for item in hero],
        now_showing=listings[:12],
        todays=catalog_service.todays_showtimes(db, now, limit=8),
    )


@router.get("/movies")
def movies(request: Request, genre: Optional[str] = None, q: Optional[str] = None, db: Session = Depends(get_db)):
    now = now_local()
    return render(
        request, "cinema/movies.html", active="movies", today=now.date(),
        listings=catalog_service.get_catalog(db, now, genre=genre, query=q),
        genres=catalog_service.genre_chips(db), genre=genre or "", q=q or "",
    )


@router.get("/movies/{movie_id}")
def movie_detail(movie_id: int, request: Request, db: Session = Depends(get_db)):
    now = now_local()
    try:
        movie = movie_service.get_movie(db, movie_id)
        if movie.archived_at is not None:
            raise HTTPException(404)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Movie not found")
    return render(
        request, "cinema/movie_detail.html", active="movies", overlay=True, today=now.date(),
        movie=movie,
        schedule=catalog_service.schedule_by_day(db, now, days=366, movie_id=movie.id),
    )


@router.get("/showtimes")
def showtimes(request: Request, db: Session = Depends(get_db)):
    now = now_local()
    return render(
        request, "cinema/showtimes.html", active="showtimes", today=now.date(),
        schedule=catalog_service.schedule_by_day(db, now, days=7),
    )
