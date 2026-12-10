"""Bool query: combine scoring clauses (must) with non-scoring filters (filter)."""
from client import INDEX, client
from queries.display import show_hits


def run():
    body = {
        "query": {
            "bool": {
                "must": [{"match": {"plot": "alien idea"}}],
                "filter": [
                    {"term": {"genres": "sci-fi"}},
                    {"range": {"year": {"gte": 2000}}},
                ],
            }
        }
    }
    show_hits(
        "bool: sci-fi after 2000, plot mentions 'alien' or 'idea'",
        client.search(index=INDEX, body=body),
    )
