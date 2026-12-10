# OpenSearch in a CRUD app

A small movie catalogue that shows how OpenSearch fits into a regular CRUD app:

- **Postgres** is the source of truth. All creates, updates and deletes go there.
- **OpenSearch** holds a search-optimized copy, used for full-text search,
  search-as-you-type, facets and highlighting.
- The app keeps the two in sync with the **dual write** pattern (stage 1 of this project).

```
              writes                          
  Browser ──► FastAPI ──► Postgres     (source of truth)
                 │            │
                 │            └── then, same request ──► OpenSearch
                 │                                         │
                 └──────────── GET /api/search ────────────┘
```

Stack: FastAPI, SQLModel, Postgres, OpenSearch, and one plain HTML search page.

## Quick start

```bash
# 1. Start OpenSearch (9200), Dashboards (5601) and Postgres (5433)
docker compose up -d

# 2. Install dependencies (once)
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 3. Load the 22 sample movies (wait ~20s after step 1)
.venv/bin/python -m scripts.seed

# 4. Run the app
.venv/bin/fastapi dev app/main.py
```

Then open:

- http://localhost:8000: the search page (search-as-you-type, genre facets, highlights)
- http://localhost:8000/docs: interactive API docs, to create/update/delete data
- http://localhost:5601: OpenSearch Dashboards (see [Dashboards](#viewing-the-data-in-dashboards))

Security is disabled in `docker-compose.yml` (no passwords or TLS on OpenSearch). This is
fine for local learning but must never be used in production.

## Project layout

| File | What it does |
|---|---|
| `docker-compose.yml` | OpenSearch, Dashboards and Postgres |
| `app/config.py` | Connection URLs (overridable with `DATABASE_URL`, `OPENSEARCH_URL`) |
| `app/db.py` | Postgres engine and the per-request session |
| `app/models.py` | The `Movie` SQLModel table and its API schemas |
| `app/search.py` | **All OpenSearch code:** mapping, document shape, indexing, search query |
| `app/services.py` | **The dual writes:** each change goes to Postgres, then OpenSearch |
| `app/main.py` | FastAPI routes; also serves the search page |
| `static/index.html` | The search page (plain HTML + JS, no build step) |
| `scripts/seed.py` | Loads `data/movies.json` through the services (so it dual-writes too) |
| `scripts/reindex.py` | Rebuilds the index from Postgres and switches the alias, with zero downtime |

## API

| Method | Path | Served by |
|---|---|---|
| `GET` | `/api/movies`, `/api/movies/{id}` | Postgres |
| `POST` | `/api/movies` | Postgres, then OpenSearch |
| `PATCH` | `/api/movies/{id}` | Postgres, then OpenSearch |
| `DELETE` | `/api/movies/{id}` | Postgres, then OpenSearch |
| `GET` | `/api/search?q=&genre=&page=&size=` | OpenSearch |

Reading a single movie comes from Postgres. OpenSearch is only used for searching.

## Concepts shown

### The database is the source of truth
OpenSearch has no transactions, no joins and no foreign keys, and its schema can't be
changed in place. So the app never reads business data from it. Treat the index as a
copy you can delete and rebuild at any time (`scripts/reindex.py`).
That's also why only Postgres has a Docker volume.

### Dual write (`app/services.py`)
Each write commits to Postgres, then updates OpenSearch in the same request.
It's simple, but there's a gap: if the OpenSearch call fails, the API still succeeds
(the data *is* saved) and the index stays stale until a reindex. See it for yourself:

```bash
docker compose stop opensearch
# PATCH a movie's title in /docs: it succeeds, and the log says "DUAL WRITE FAILED"
docker compose start opensearch
# Search for the new title: not found. The index is out of sync.
.venv/bin/python -m scripts.reindex
# Search again: found.
```

Stage 2 of this project will fix this with an **outbox table and a worker**.

### Same ids everywhere
Each OpenSearch document uses the Postgres primary key as its `_id`, so updates and
deletes know exactly which document to change.

### Versioning against stale writes
Each movie has a `version` column, incremented on every change. It is sent to
OpenSearch with `version_type=external`, which rejects any write that is not newer than
the stored document. That way a slow, older request can't overwrite a newer one.

### Read-your-writes
New documents only become searchable after a refresh (every 1s by default). The writes
use `refresh="wait_for"`, so the API responds only once the change is searchable. That's
why a movie you just created shows up immediately on the search page.

### Aliases and zero-downtime reindexing
The app reads and writes the alias `movies`, which points to a timestamped index such as
`movies_20261210103000123456`. `scripts/reindex.py` builds a new index from Postgres,
then moves the alias in one atomic step. Use it whenever you change `MAPPINGS` in
`app/search.py`, since field types can't be changed on an existing index.

### Search features (`search_movies` in `app/search.py`)
- **Search as you type:** `title` is a `search_as_you_type` field, and the query uses
  `multi_match` with `type: bool_prefix`, so the last word is matched as a prefix.
- **Boosting:** title matches (`^3`) count more than plot matches.
- **Facets:** a `terms` aggregation on `genres`. The ticked genres are applied as a
  `post_filter`, which runs *after* the aggregations. The counts then ignore the ticked
  genres, so you can tick several (genres combine with OR).
- **Highlighting:** matches are wrapped in `<mark>`. `encoder: "html"` makes OpenSearch
  escape the rest of the text, so the page can safely insert it as HTML.
  Prefix matches on a `search_as_you_type` field can't be highlighted word by word, so
  highlighting runs a `highlight_query` against a plain `title.plain` subfield instead.
- **Pagination:** `from` / `size`. This is fine for a few pages. For deep paging,
  use `search_after`.

## Viewing the data in Dashboards

Dashboards needs an **index pattern** before it shows an index:

1. Open http://localhost:5601 → menu → **Dashboards Management** → **Index patterns**
   → **Create index pattern**.
2. Enter `movies` (the alias). For the time field, choose **I don't want to use the time
   filter**, because the movies have a `year` number but no date field.
3. Open **Discover**.

Or from the command line:

```bash
curl -X POST localhost:5601/api/saved_objects/index-pattern/movies \
  -H 'osd-xsrf: true' -H 'Content-Type: application/json' \
  -d '{"attributes":{"title":"movies"}}'
```

**Dev Tools** needs no setup. Useful commands to try there:

```
GET _cat/aliases/movies?v
GET movies/_mapping
POST movies/_analyze
{ "field": "plot", "text": "dreams of aliens" }
GET movies/_search
{ "query": { "match": { "plot": "chaos" } }, "explain": true }
```

## Resetting

```bash
docker compose down -v        # deletes containers and the Postgres volume
docker compose up -d
.venv/bin/python -m scripts.seed
```

## Next: stage 2

Replace the dual write with the **outbox pattern**:

1. In the same transaction as each change, insert a row into an `outbox` table.
2. A worker process reads the outbox and updates OpenSearch, retrying until it succeeds.

Then no update is ever lost, even while OpenSearch is down.
