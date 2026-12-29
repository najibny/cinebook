"""Administration: featured films, film removal/restore, snack menu. Local use only (no sign-in yet)."""
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.models import Snack
from app.routers.deps import get_db
from app.routers.pages_booking import same_origin
from app.services import catalog_service, movie_service, snack_service
from app.services.errors import ServiceError
from app.templating import render
from app.timeutils import now_local

router = APIRouter(include_in_schema=False)


def back(url):
    return RedirectResponse(url, status_code=303)


@router.get("/administration/featured")
def featured(request: Request, db: Session = Depends(get_db)):
    shown = catalog_service.current_hero(db, now_local())
    ids = {x.movie.id for x in shown}
    movies = movie_service.list_movies(db)
    return render(request, "administration/featured.html", shown=shown,
                  manual=any(m.featured_order is not None for m in movies),
                  others=[m for m in movies if m.id not in ids])


@router.post("/administration/featured")
def change_featured(request: Request, movie: int = Form(...), action: str = Form(...), db: Session = Depends(get_db)):
    same_origin(request)
    catalog_service.change_featured(db, now_local(), movie_service.get_movie(db, movie), action)
    return back("/administration/featured")


def removal_page(request, db, movie_id, error=None, status=200):
    movie = movie_service.get_movie(db, movie_id)
    return render(request, "administration/remove_movie.html", status_code=status, movie=movie, error=error,
                  impact=movie_service.removal_impact(db, movie),
                  page_url=f"/administration/movies/{movie_id}/remove")


@router.get("/administration/movies/{movie_id}/remove")
def confirm_removal(movie_id: int, request: Request, db: Session = Depends(get_db)):
    try:
        return removal_page(request, db, movie_id)
    except ServiceError:
        raise HTTPException(404)


@router.post("/administration/movies/{movie_id}/remove")
def remove(movie_id: int, request: Request, action: str = Form(...), db: Session = Depends(get_db)):
    same_origin(request)
    try:
        movie = movie_service.get_movie(db, movie_id)
        if action == "delete":
            movie_service.delete_movie(db, movie)
            return back("/administration/movies?done=deleted")
        if action == "archive":
            movie_service.set_archived(db, movie, True)
            return back("/administration/movies?done=archived")
        if action == "restore":
            movie_service.set_archived(db, movie, False)
            return back("/administration/movies?done=restored")
    except ServiceError as exc:
        db.rollback()
        return removal_page(request, db, movie_id, exc.message, 409)
    raise HTTPException(400)


def snack_page(request, db, error=None, values=None, status=200):
    return render(request, "administration/snacks.html", status_code=status, error=error, values=values or {},
                  snacks=snack_service.list_snacks(db), saved="saved" in request.query_params,
                  page_url="/administration/snacks")


@router.get("/administration/snacks")
def snacks(request: Request, db: Session = Depends(get_db)):
    return snack_page(request, db)


@router.post("/administration/snacks")
def save_snack(request: Request, id: int = Form(0), name_en: str = Form(""), name_ar: str = Form(""),
               price: str = Form(""), icon: str = Form("popcorn"), available: str = Form(""),
               db: Session = Depends(get_db)):
    same_origin(request)
    snack = db.get(Snack, id) if id else None
    if id and snack is None:
        raise HTTPException(404)
    try:
        snack_service.save_snack(db, snack, name_en=name_en, name_ar=name_ar, price=price,
                                 icon=icon, available=bool(available))
    except ServiceError as exc:
        db.rollback()
        return snack_page(request, db, exc.message, {"id": id, "name_en": name_en, "name_ar": name_ar, "price": price}, 422)
    return back("/administration/snacks?saved=1")
