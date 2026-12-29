"""routers/movies.py — GET/POST /api/movies"""

from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.routers.deps import get_db
from app.schemas.movie import MovieCreate, MovieRead
from app.services import catalog_service, movie_service
from app.timeutils import now_local

router = APIRouter(prefix="/api/movies", tags=["movies"])


@router.get("", response_model=List[MovieRead])
def list_movies(db: Session = Depends(get_db)):
    return movie_service.list_movies(db)


@router.post("", response_model=MovieRead, status_code=201)
def create_movie(payload: MovieCreate, db: Session = Depends(get_db)):
    # keep the homepage list as it is: a new film is never featured implicitly
    catalog_service.pin_featured(db, now_local())
    return movie_service.create_movie(db, **payload.model_dump())
