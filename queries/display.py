"""Helper to print search hits."""


def show_hits(title, resp):
    print(f"\n== {title} ({resp['hits']['total']['value']} hits)")
    for hit in resp["hits"]["hits"]:
        src = hit["_source"]
        print(f"  {hit['_score'] or 0:5.2f}  {src['title']} ({src['year']})")
