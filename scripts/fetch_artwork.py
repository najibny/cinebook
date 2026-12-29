"""
Downloads the posters and backdrops of the 20 films from TMDB into app/static/images/.

    python -m scripts.fetch_artwork            (asks for your free TMDB API key)
    python -m scripts.fetch_artwork --check    (offline: verifies the files on disk)
    python -m scripts.fetch_artwork --force    (downloads again)

Each TMDB id is accepted only if TMDB's title AND release year match the film.
Restart the server afterwards. This product uses the TMDB API but is not endorsed or certified by TMDB.
"""
import getpass
import io
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image

from app.config import settings

CATALOG = Path(__file__).with_name("real_movies.json")
IMAGES = settings.static_dir / settings.images_subdir
PREVIEW = IMAGES.parents[2] / "docs" / "artwork_preview.html"
# kind: (folder, largest width saved, smallest width accepted, width/height range)
KINDS = {"poster": ("posters", 1000, 500, (0.62, 0.72)), "backdrop": ("backdrops", 1920, 1280, (1.70, 1.85))}


def http_get(url: str, token: str = "") -> bytes:
    headers = {"User-Agent": "CineBookStudio-student-project"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as response:
        return response.read()


def movie_details(tmdb_id: int, key: str) -> dict:
    query = {"append_to_response": "images", "include_image_language": "en,null", "language": "en-US"}
    token = key if key.startswith("eyJ") else ""      # "API Read Access Token" or the short "API Key"
    if not token:
        query["api_key"] = key
    url = f"https://api.themoviedb.org/3/movie/{tmdb_id}?{urllib.parse.urlencode(query)}"
    return json.loads(http_get(url, token))


def image_problem(path: Path, kind: str) -> str:
    _, _, min_width, (low, high) = KINDS[kind]
    if not path.is_file():
        return "missing"
    try:
        with Image.open(path) as image:
            image.load()
            width, height = image.size
    except Exception:
        return "cannot be opened"
    if width < min_width or not low <= width / height <= high:
        return f"unsuitable size {width}x{height}"
    return ""


def choose(details: dict, kind: str):
    if kind == "poster":
        return details.get("poster_path")
    # Prefer a backdrop without lettering, 1920 px wide or more, with the best votes.
    plain = [b for b in details.get("images", {}).get("backdrops", [])
             if b.get("iso_639_1") is None and b.get("width", 0) >= 1920 and 1.7 <= b.get("aspect_ratio", 0) <= 1.85]
    if plain:
        return max(plain, key=lambda b: (b.get("vote_average", 0), b.get("vote_count", 0)))["file_path"]
    return details.get("backdrop_path")


def save_image(data: bytes, target: Path, kind: str) -> str:
    max_width = KINDS[kind][1]
    temporary = target.with_suffix(".part")
    target.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(io.BytesIO(data)) as image:
        image = image.convert("RGB")
        image.thumbnail((max_width, max_width * 2))
        image.save(temporary, "JPEG", quality=86, optimize=True, progressive=True)
    problem = image_problem(temporary, kind)
    if problem:
        temporary.unlink()
    else:
        temporary.replace(target)
    return problem


def is_same_film(details: dict, film: dict) -> bool:
    titles = {str(details.get(k, "")).casefold() for k in ("title", "original_title")}
    return film["title"].casefold() in titles and str(details.get("release_date", "")).startswith(str(film["release_year"]))


def fetch(films, key: str, force: bool = False) -> list:
    registry_file = IMAGES / "artwork.json"
    registry = json.loads(registry_file.read_text(encoding="utf-8")) if registry_file.is_file() else {}
    problems = []
    for film in films:
        wanted = {kind: IMAGES / folder / f"{film['slug']}.jpg" for kind, (folder, *_) in KINDS.items()}
        wanted = {kind: path for kind, path in wanted.items() if force or image_problem(path, kind)}
        if not wanted:
            continue
        try:
            details = movie_details(film["tmdb_id"], key)
            if not is_same_film(details, film):
                problems.append(f"{film['title']}: TMDB id {film['tmdb_id']} is a different film; nothing saved")
                continue
            if abs((details.get("runtime") or film["duration_minutes"]) - film["duration_minutes"]) > 2:
                problems.append(f"{film['title']}: note, TMDB runtime is {details['runtime']} min")
            for kind, target in wanted.items():
                source = choose(details, kind)
                if not source:
                    problems.append(f"{film['title']}: TMDB has no {kind}")
                    continue
                url = f"https://image.tmdb.org/t/p/original{source}"
                problem = save_image(http_get(url), target, kind)
                if problem:
                    problems.append(f"{film['title']} {kind}: {problem}")
                    continue
                registry[f"{KINDS[kind][0]}/{film['slug']}.jpg"] = {
                    "status": "tmdb-artwork", "tmdb_id": film["tmdb_id"], "source": url,
                    "notes": "Third-party artwork from TMDB, used for a university demonstration."}
            print(f"  {film['title']}: done")
        except Exception as error:   # network or key problem: report it and carry on
            text = str(error).replace(key, "***")
            problems.append(f"{film['title']}: {text}")
            if "401" in text:
                problems.append("TMDB rejected the key; stopped.")
                break
        registry_file.write_text(json.dumps(registry, ensure_ascii=False, indent=2), encoding="utf-8")
    return problems


def write_preview(films) -> None:
    rows = "".join(
        f"<h2>{f['title']} ({f['release_year']})</h2>"
        f"<img height=300 src='../app/static/images/posters/{f['slug']}.jpg'> "
        f"<img height=300 src='../app/static/images/backdrops/{f['slug']}.jpg'>" for f in films)
    PREVIEW.parent.mkdir(exist_ok=True)
    PREVIEW.write_text(f"<!doctype html><meta charset=utf-8><title>Artwork check</title>{rows}", encoding="utf-8")


def main() -> None:
    films = json.loads(CATALOG.read_text(encoding="utf-8"))
    if "--check" not in sys.argv:
        key = os.environ.get("TMDB_API_KEY") or getpass.getpass("TMDB API key (typing is hidden): ")
        if not key.strip():
            sys.exit("No key given.")
        for line in fetch(films, key.strip(), "--force" in sys.argv):
            print("  !", line)
        write_preview(films)
        print(f"Look through {PREVIEW} to check every picture, then restart the server.")
    for kind, (folder, *_) in KINDS.items():
        bad = [(f["title"], image_problem(IMAGES / folder / f"{f['slug']}.jpg", kind)) for f in films]
        bad = [f"{title} ({why})" for title, why in bad if why]
        print(f"{kind}s OK: {len(films) - len(bad)}/{len(films)}" + (f"  problems: {', '.join(bad)}" if bad else ""))


if __name__ == "__main__":
    main()
