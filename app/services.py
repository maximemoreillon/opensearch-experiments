"""Write operations, each following the DUAL WRITE pattern:

    1. write to Postgres and commit (the source of truth)
    2. then update OpenSearch in the same request

Weakness (fixed in stage 2 with an outbox + worker): if step 2 fails, Postgres
and OpenSearch disagree until a full reindex. Try it: stop the opensearch
container, update a movie, start it again and search.
"""
import logging
from collections.abc import Callable

from sqlmodel import Session

from app import search
from app.models import Movie, MovieCreate, MovieUpdate

log = logging.getLogger(__name__)


def _sync(write: Callable[[], None], movie_id: int) -> None:
    """Step 2 of the dual write. Failures are logged, not raised: the database
    write already succeeded, so the API still reports success."""
    try:
        write()
    except Exception:
        log.exception("DUAL WRITE FAILED: movie %s is out of sync in OpenSearch", movie_id)


def create_movie(session: Session, data: MovieCreate) -> Movie:
    movie = Movie.model_validate(data)
    session.add(movie)
    session.commit()
    session.refresh(movie)
    _sync(lambda: search.index_movie(movie), movie.id)
    return movie


def update_movie(session: Session, movie: Movie, data: MovieUpdate) -> Movie:
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(movie, field, value)
    movie.version += 1
    session.commit()
    session.refresh(movie)
    _sync(lambda: search.index_movie(movie), movie.id)
    return movie


def delete_movie(session: Session, movie: Movie) -> None:
    movie_id = movie.id
    session.delete(movie)
    session.commit()
    _sync(lambda: search.delete_movie(movie_id), movie_id)
