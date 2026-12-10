"""Rebuild the search index from Postgres with zero downtime.

1. create a new, empty index (with the current MAPPINGS from app/search.py)
2. bulk-load every movie from Postgres into it
3. atomically move the "movies" alias to the new index
4. delete the old index

Use it after changing the mapping, or to repair drift after a failed dual write.
Run with:  python -m scripts.reindex
"""
from opensearchpy import helpers
from sqlmodel import Session, select

from app.db import engine
from app.models import Movie
from app.search import ALIAS, client, create_versioned_index, to_document


def main() -> None:
    new_index = create_versioned_index()
    print(f"Created {new_index}")

    with Session(engine) as session:
        movies = session.exec(select(Movie)).all()
        actions = (
            {
                "_index": new_index,
                "_id": str(m.id),
                "_source": to_document(m),
                "_version": m.version,
                "_version_type": "external",
            }
            for m in movies
        )
        ok, _ = helpers.bulk(client, actions)
    client.indices.refresh(index=new_index)
    print(f"Indexed {ok} movies")

    old_indices = list(client.indices.get_alias(name=ALIAS)) if client.indices.exists_alias(name=ALIAS) else []
    if client.indices.exists(index=ALIAS) and not old_indices:
        client.indices.delete(index=ALIAS)  # a plain index named "movies" blocks the alias

    # Both actions are applied together: searches never see a missing or empty index.
    client.indices.update_aliases(body={"actions": [
        *({"remove": {"index": i, "alias": ALIAS}} for i in old_indices),
        {"add": {"index": new_index, "alias": ALIAS}},
    ]})
    print(f"Alias '{ALIAS}' now points to {new_index}")

    for index in old_indices:
        client.indices.delete(index=index)
        print(f"Deleted {index}")


if __name__ == "__main__":
    main()
