"""Fill Postgres with the sample movies from data/movies.json.

Goes through app.services, so every movie is dual-written to OpenSearch too.
Run with:  python -m scripts.seed
"""
import json
from pathlib import Path

from sqlmodel import Session, select

from app import search, services
from app.db import create_tables, engine
from app.models import Movie, MovieCreate

DATA_FILE = Path(__file__).parent.parent / "data" / "movies.json"


def main() -> None:
    create_tables()
    search.ensure_index()

    with Session(engine) as session:
        if session.exec(select(Movie)).first():
            print("Database already has movies, skipping. (Reset: docker compose down -v)")
            return

        movies = json.loads(DATA_FILE.read_text())
        for item in movies:
            services.create_movie(session, MovieCreate(**item))

        print(f"Created {len(movies)} movies")


if __name__ == "__main__":
    main()
