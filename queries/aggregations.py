"""Aggregations: facet counts with a nested average, without returning any hits."""
from client import INDEX, client


def run():
    body = {
        "size": 0,
        "aggs": {
            "by_genre": {
                "terms": {"field": "genres"},
                "aggs": {"avg_rating": {"avg": {"field": "rating"}}},
            }
        },
    }
    resp = client.search(index=INDEX, body=body)
    print("\n== aggregation: movies per genre")
    for b in resp["aggregations"]["by_genre"]["buckets"]:
        print(f"  {b['key']:<10} {b['doc_count']}  avg rating {b['avg_rating']['value']:.2f}")
