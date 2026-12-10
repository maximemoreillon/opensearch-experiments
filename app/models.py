"""The database table (table=True) and the API schemas derived from it.

MovieBase holds the fields shared by the table and the API.
Separate Create/Update/Read schemas keep clients from setting ids or versions.
"""
from sqlalchemy import Column, String
from sqlalchemy.dialects.postgresql import ARRAY
from sqlmodel import Field, SQLModel


class MovieBase(SQLModel):
    title: str
    year: int
    genres: list[str] = []
    rating: float = Field(ge=0, le=10)
    plot: str


class Movie(MovieBase, table=True):
    id: int | None = Field(default=None, primary_key=True)
    # Postgres array column. Declared here, not in MovieBase, because a Column
    # object can only belong to one table.
    genres: list[str] = Field(default_factory=list, sa_column=Column(ARRAY(String), nullable=False))
    # Incremented on every change. Sent to OpenSearch as an external version,
    # so an older write can never overwrite a newer one.
    version: int = Field(default=1)


class MovieCreate(MovieBase):
    pass


class MovieUpdate(SQLModel):
    """All fields optional: PATCH only changes what is sent."""
    title: str | None = None
    year: int | None = None
    genres: list[str] | None = None
    rating: float | None = Field(default=None, ge=0, le=10)
    plot: str | None = None


class MovieRead(MovieBase):
    id: int
    version: int
