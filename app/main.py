"""FastAPI app: CRUD endpoints backed by Postgres, search backed by OpenSearch."""
import logging
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session, select

from app import search, services
from app.db import create_tables, get_session
from app.models import Movie, MovieCreate, MovieRead, MovieUpdate

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(_: FastAPI):
    create_tables()
    search.ensure_index()
    yield


app = FastAPI(title="Movies: Postgres + OpenSearch", lifespan=lifespan)

SessionDep = Annotated[Session, Depends(get_session)]


def get_movie_or_404(session: Session, movie_id: int) -> Movie:
    movie = session.get(Movie, movie_id)
    if not movie:
        raise HTTPException(404, "Movie not found")
    return movie


# ---------- Movies: reads come from Postgres ----------

@app.get("/api/movies", response_model=list[MovieRead], tags=["movies"])
def list_movies(session: SessionDep, offset: int = 0, limit: int = Query(50, le=100)):
    return session.exec(select(Movie).order_by(Movie.id).offset(offset).limit(limit)).all()


@app.get("/api/movies/{movie_id}", response_model=MovieRead, tags=["movies"])
def read_movie(movie_id: int, session: SessionDep):
    return get_movie_or_404(session, movie_id)


# ---------- Movies: writes go to Postgres, then OpenSearch ----------

@app.post("/api/movies", response_model=MovieRead, status_code=201, tags=["movies"])
def create_movie(data: MovieCreate, session: SessionDep):
    return services.create_movie(session, data)


@app.patch("/api/movies/{movie_id}", response_model=MovieRead, tags=["movies"])
def update_movie(movie_id: int, data: MovieUpdate, session: SessionDep):
    return services.update_movie(session, get_movie_or_404(session, movie_id), data)


@app.delete("/api/movies/{movie_id}", status_code=204, tags=["movies"])
def delete_movie(movie_id: int, session: SessionDep):
    services.delete_movie(session, get_movie_or_404(session, movie_id))


# ---------- Search: served by OpenSearch ----------

@app.get("/api/search", tags=["search"])
def search_movies(
    q: str = "",
    genre: Annotated[list[str], Query()] = [],
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=50),
):
    return search.search_movies(q.strip(), genre, page, size)


# The search page. Mounted last so it doesn't shadow the /api routes.
app.mount("/", StaticFiles(directory="static", html=True), name="static")
