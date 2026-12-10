"""Write operations, each following the DUAL WRITE pattern:

    1. write to Postgres and commit (the source of truth)
    2. then update OpenSearch in the same request

Weakness (fixed in stage 2 with an outbox + worker): if step 2 fails, Postgres
and OpenSearch disagree until a full reindex. Try it: stop the opensearch
container, update a movie, start it again and search.
"""
import logging

from sqlmodel import Session

from app import search
from app.models import Movie, MovieCreate, MovieUpdate

log = logging.getLogger(__name__)


def _sync(movie: Movie) -> None:
    """Step 2 of the dual write. Failures are logged, not raised: the database
    write already succeeded, so the API still reports success."""
    try:
        search.index_movie(movie)
    except Exception:
        log.exception("DUAL WRITE FAILED: movie %s is out of sync in OpenSearch", movie.id)


def create_movie(session: Session, data: MovieCreate) -> Movie:
    movie = Movie.model_validate(data)
    session.add(movie)
    session.commit()
    session.refresh(movie)
    _sync(movie)
    return movie


def update_movie(session: Session, movie: Movie, data: MovieUpdate) -> Movie:
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(movie, field, value)
    movie.version += 1
    session.commit()
    session.refresh(movie)
    _sync(movie)
    return movie


def delete_movie(session: Session, movie: Movie) -> None:
    movie_id = movie.id
    session.delete(movie)
    session.commit()
    try:
        search.delete_movie(movie_id)
    except Exception:
        log.exception("DUAL WRITE FAILED: movie %s still exists in OpenSearch", movie_id)
