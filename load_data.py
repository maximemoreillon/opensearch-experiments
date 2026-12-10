"""Bulk-load documents from data/movies.json into the index."""
import json
from pathlib import Path

from opensearchpy import helpers

from client import INDEX, client

DATA_FILE = Path(__file__).parent / "data" / "movies.json"


def load_data():
    movies = json.loads(DATA_FILE.read_text())
    actions = ({"_index": INDEX, "_id": i, "_source": m} for i, m in enumerate(movies))
    # refresh=True makes the documents searchable immediately
    ok, _ = helpers.bulk(client, actions, refresh=True)
    print(f"Indexed {ok} documents")
