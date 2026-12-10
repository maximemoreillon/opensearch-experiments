"""Entry point: set up the index, load data, run example queries."""
from client import client
from load_data import load_data
from queries import aggregations, bool_query, match_query
from setup_index import create_index

if __name__ == "__main__":
    version = client.info()["version"]
    print(version["distribution"], version["number"])

    create_index()
    load_data()

    match_query.run()
    bool_query.run()
    aggregations.run()
