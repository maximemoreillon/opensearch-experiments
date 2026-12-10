"""Full-text match: the query text is analyzed and results are scored by relevance (BM25)."""
from client import INDEX, client
from queries.display import show_hits


def run():
    body = {"query": {"match": {"plot": "dreams"}}}
    show_hits("match: plot ~ 'dreams'", client.search(index=INDEX, body=body))
