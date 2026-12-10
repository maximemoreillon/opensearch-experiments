"""Everything OpenSearch: the index definition, document shape, writes and search.

The app always talks to the alias "movies", never to a concrete index.
The alias points to a versioned index such as movies_20261210103000, which lets
scripts/reindex.py build a new index and switch over with no downtime.
"""
import logging
from datetime import UTC, datetime

from opensearchpy import ConflictError, NotFoundError, OpenSearch

from app.config import OPENSEARCH_URL
from app.models import Movie

log = logging.getLogger(__name__)

ALIAS = "movies"

client = OpenSearch(hosts=[OPENSEARCH_URL])

MAPPINGS = {
    # Reject fields that are not declared here instead of guessing their type.
    "dynamic": "strict",
    "properties": {
        # search_as_you_type adds subfields (title._2gram, title._3gram, ...)
        # built for prefix matching while the user types.
        "title": {
            "type": "search_as_you_type",
            "fields": {
                "raw": {"type": "keyword"},
                # Plain text copy used only for highlighting: prefix matches on a
                # search_as_you_type field can't be highlighted word by word.
                "plain": {"type": "text"},
            },
        },
        "year": {"type": "integer"},
        "genres": {"type": "keyword"},
        "rating": {"type": "float"},
        "plot": {"type": "text", "analyzer": "english"},
    },
}

SETTINGS = {"number_of_shards": 1, "number_of_replicas": 0}


# ---------- Index management ----------

def create_versioned_index() -> str:
    """Create a new, empty, timestamped index and return its name."""
    name = f"{ALIAS}_{datetime.now(UTC):%Y%m%d%H%M%S%f}"
    client.indices.create(index=name, body={"settings": SETTINGS, "mappings": MAPPINGS})
    return name


def ensure_index() -> None:
    """At startup: make sure the alias exists and points to an index."""
    if client.indices.exists_alias(name=ALIAS):
        return
    if client.indices.exists(index=ALIAS):
        # A plain index named "movies" (from the earlier scripts) would block the alias.
        client.indices.delete(index=ALIAS)
    client.indices.put_alias(index=create_versioned_index(), name=ALIAS)


# ---------- Documents ----------

def to_document(movie: Movie) -> dict:
    """Turn a database row into the search document."""
    return {
        "title": movie.title,
        "year": movie.year,
        "genres": movie.genres,
        "rating": movie.rating,
        "plot": movie.plot,
    }


def index_movie(movie: Movie) -> None:
    try:
        client.index(
            index=ALIAS,
            id=str(movie.id),  # same id as the database primary key
            body=to_document(movie),
            version=movie.version,
            version_type="external",  # rejected if OpenSearch already has a newer version
            refresh="wait_for",  # respond only once the change is searchable
        )
    except ConflictError:
        log.info("Skipped stale write for movie %s (version %s)", movie.id, movie.version)


def delete_movie(movie_id: int) -> None:
    try:
        client.delete(index=ALIAS, id=str(movie_id), refresh="wait_for")
    except NotFoundError:
        pass


# ---------- Search ----------

def search_movies(q: str, genres: list[str], page: int, size: int) -> dict:
    if q:
        # bool_prefix treats the last word as a prefix: "incep" matches "Inception".
        query = {
            "multi_match": {
                "query": q,
                "type": "bool_prefix",
                "fields": ["title^3", "title._2gram^3", "title._3gram^3", "plot"],
            }
        }
        # Same search on the plain fields, used only to decide what to highlight.
        highlight_query = {
            "multi_match": {"query": q, "type": "bool_prefix", "fields": ["title.plain", "plot"]}
        }
    else:
        query = highlight_query = {"match_all": {}}

    body = {
        "query": query,
        "aggs": {"genres": {"terms": {"field": "genres", "size": 50, "order": {"_key": "asc"}}}},
        "highlight": {
            "encoder": "html",  # escape the text, so only <mark> tags are real HTML
            "pre_tags": ["<mark>"],
            "post_tags": ["</mark>"],
            "highlight_query": highlight_query,
            # number_of_fragments=0 returns the whole field instead of snippets.
            "fields": {
                "title.plain": {"number_of_fragments": 0},
                "plot": {"number_of_fragments": 0},
            },
        },
        "sort": ["_score", {"rating": "desc"}],
        "from": (page - 1) * size,
        "size": size,
    }
    if genres:
        # post_filter applies AFTER aggregations: the genre counts reflect the
        # search text but not the ticked genres, so users can tick several.
        body["post_filter"] = {"terms": {"genres": genres}}

    resp = client.search(index=ALIAS, body=body)

    return {
        "total": resp["hits"]["total"]["value"],
        "page": page,
        "size": size,
        "hits": [
            {"id": int(h["_id"]), "score": h["_score"], **h["_source"], "highlight": _highlight(h)}
            for h in resp["hits"]["hits"]
        ],
        "facets": {
            "genres": [
                {"value": b["key"], "count": b["doc_count"]}
                for b in resp["aggregations"]["genres"]["buckets"]
            ]
        },
    }


def _highlight(hit: dict) -> dict:
    """Rename highlight keys to the document's field names (title.plain -> title)."""
    return {field.removesuffix(".plain"): fragments for field, fragments in hit.get("highlight", {}).items()}
