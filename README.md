# OpenSearch experiments

A small Python app for learning OpenSearch. It creates an index, loads a handful of
movies into it, and runs a few example searches that show the core concepts:
mappings, analyzers, full-text relevance, filters and aggregations.

## Quick start

```bash
# 1. Start OpenSearch (port 9200) and OpenSearch Dashboards (port 5601)
docker compose up -d

# 2. Install the Python client (once)
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 3. Run the examples (wait ~20s after step 1 for the cluster to start)
.venv/bin/python main.py
```

Security is disabled in `docker-compose.yml`, so no username, password or TLS is needed.
This is fine for local learning but must never be used in production.

## What happens when you run `main.py`

1. **Connects** to the cluster and prints its version.
2. **Creates the `movies` index** (deleting it first if it exists), using the mapping
   in `setup_index.py`.
3. **Bulk-loads** the 8 movies from `data/movies.json`.
4. **Runs three example searches** and prints the results.

Example output:

```
== match: plot ~ 'dreams' (1 hits)
   0.77  Inception (2010)

== bool: sci-fi after 2000, plot mentions 'alien' or 'idea' (2 hits)
   0.80  Arrival (2016)
   0.77  Inception (2010)

== aggregation: movies per genre
  sci-fi     3  avg rating 8.47
  ...
```

Since the index is rebuilt on every run, you can freely change the mapping or the data
and run again.

## Project layout

| File | What it does |
|---|---|
| `docker-compose.yml` | A single-node OpenSearch cluster and Dashboards |
| `client.py` | The shared OpenSearch connection and the index name (`movies`) |
| `setup_index.py` | Index settings and **mappings**: the schema for each field |
| `load_data.py` | Reads `data/movies.json` and indexes it with the **bulk** API |
| `data/movies.json` | Sample documents (title, year, genres, rating, plot) |
| `queries/match_query.py` | Full-text `match` query |
| `queries/bool_query.py` | `bool` query that combines `must` and `filter` |
| `queries/aggregations.py` | `terms` aggregation with a nested `avg` |
| `queries/display.py` | Helper that prints hits and scores |
| `main.py` | Entry point: runs every step in order |

## Concepts shown

### Mappings: `text` vs `keyword`
A mapping tells OpenSearch how to store and index each field (`setup_index.py`):

- **`text`** fields (`title`, `plot`) are *analyzed*: split into tokens, lowercased and,
  with the `english` analyzer, stemmed. Use them for full-text search.
- **`keyword`** fields (`genres`, `title.raw`) are stored as exact values. Use them for
  filters, sorting and aggregations.
- `title` uses a **multi-field**, so it is searchable as text and also available as an
  exact `title.raw` keyword.

### Analyzers
`plot` uses the `english` analyzer, which is why searching for **"dreams"** finds
*Inception*, whose plot says "dream-sharing": both words are reduced to `dream`.
In Dashboards → Dev Tools, try:

```
POST movies/_analyze
{ "field": "plot", "text": "dreams of aliens" }
```

### Relevance scoring
`match` queries return hits ranked by `_score`, computed with BM25. Words that are
rarer across the index and that appear in shorter fields score higher.

### Query context vs filter context
In `bool_query.py`:

- **`must`** clauses must match *and* add to the score.
- **`filter`** clauses must match but do *not* affect the score. They are cached and
  faster, so use them for yes/no conditions like genre or year ranges.

### Aggregations
`aggregations.py` sets `"size": 0` (no hits returned) and asks for a `terms` bucket per
genre, with an `avg` rating computed inside each bucket. This is how search UIs build
facet counts.

## Viewing the data in Dashboards

Dashboards does not show an index until you create an **index pattern** for it:

1. Open http://localhost:5601 → menu → **Dashboards Management** → **Index patterns**
   → **Create index pattern**.
2. Enter `movies` and click **Next**. For the time field, choose **I don't want to use the
   time filter**, because the movies have a `year` number but no date field.
3. Open **Discover** and select the `movies` index pattern.

Or create it from the command line:

```bash
curl -X POST localhost:5601/api/saved_objects/index-pattern/movies \
  -H 'osd-xsrf: true' -H 'Content-Type: application/json' \
  -d '{"attributes":{"title":"movies"}}'
```

Dev Tools does not need an index pattern: `GET movies/_search` works right away.

## Exploring further

- Open **Dashboards → Dev Tools** at http://localhost:5601 and paste any query body
  from `queries/` as `GET movies/_search { ... }`.
- Add `"explain": True` to a search body to see how each score is computed.
- To add a new example, copy a file in `queries/`, change the request body, and call
  its `run()` from `main.py`.
- Ideas to try: `match_phrase`, `multi_match` across `title` and `plot`, `fuzzy`
  matching for typos, `sort` by `rating`, `highlight`, and k-NN vector search.

## Notes

- The compose file has no volume, so the data is lost on `docker compose down`
  (running `main.py` recreates it anyway).
- The images use the `:latest` tag. Pin a version for reproducible setups.
