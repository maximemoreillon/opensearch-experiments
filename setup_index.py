"""Index creation: settings and mappings (the schema of your documents)."""
from client import INDEX, client

MAPPINGS = {
    "properties": {
        # text = analyzed for full-text search; .raw keyword = exact value for sorting/aggs
        "title": {"type": "text", "fields": {"raw": {"type": "keyword"}}},
        "year": {"type": "integer"},
        # keyword = not analyzed; used for exact filters and facets
        "genres": {"type": "keyword"},
        "rating": {"type": "float"},
        # english analyzer applies stemming (dreams -> dream) and removes stop words
        "plot": {"type": "text", "analyzer": "english"},
    }
}

SETTINGS = {"number_of_shards": 1, "number_of_replicas": 0}


def create_index():
    """Delete and recreate the index so mapping changes take effect."""
    if client.indices.exists(index=INDEX):
        client.indices.delete(index=INDEX)
    client.indices.create(index=INDEX, body={"settings": SETTINGS, "mappings": MAPPINGS})
    print(f"Created index '{INDEX}'")
