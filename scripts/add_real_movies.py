"""
Adds the 20 films in scripts/real_movies.json.   Usage:  python -m scripts.add_real_movies
Safe to repeat: a film whose title already exists is skipped. Only inserts new rows.
A copy of the database is saved in data/backups/ first.
"""
import json
import sqlite3
from datetime import datetime
from pathlib import Path

from app.database import create_db_engine, create_session_factory, init_db
from app.models import Movie
from app.services import movie_service
from app.timeutils import now_local

CATALOG = Path(__file__).with_name("real_movies.json")
FIELDS = ("title_ar", "description", "description_ar", "genre", "duration_minutes", "age_rating",
          "director", "director_ar", "cast_names", "cast_names_ar", "release_year")


def add_movies(session) -> list:
    added = []
    for item in json.loads(CATALOG.read_text(encoding="utf-8")):
        if movie_service.find_movie_by_title(session, item["title"]) is not None:
            continue
        movie = Movie(title=item["title"], poster_path=f"posters/{item['slug']}.jpg",
                      backdrop_path=f"backdrops/{item['slug']}.jpg", created_at=now_local(),
                      **{name: item[name] for name in FIELDS})
        session.add(movie)
        added.append(movie)
    session.commit()
    return added


def nothing_to_add(database: str) -> bool:
    if not Path(database).is_file():
        return False
    source = sqlite3.connect(database)
    try:
        have = {title.casefold() for (title,) in source.execute("SELECT title FROM movies")}
    except sqlite3.OperationalError:
        return False
    finally:
        source.close()
    return all(item["title"].casefold() in have for item in json.loads(CATALOG.read_text(encoding="utf-8")))


def backup(database: str) -> None:
    if not Path(database).is_file():
        return
    folder = Path(database).parent / "backups"
    folder.mkdir(exist_ok=True)
    source = sqlite3.connect(database)
    copy = sqlite3.connect(folder / f"{Path(database).stem}_before_real_movies_{datetime.now():%Y%m%d_%H%M%S_%f}.db")
    try:
        source.backup(copy)
    finally:
        source.close()
        copy.close()


def main() -> None:
    engine = create_db_engine()
    if nothing_to_add(engine.url.database):
        print("All 20 films are already there. Nothing changed.")
        return
    backup(engine.url.database)
    init_db(engine)   # additive columns only
    with create_session_factory(engine)() as session:
        added = add_movies(session)
    engine.dispose()
    print(f"Added {len(added)} film(s).")


if __name__ == "__main__":
    main()
