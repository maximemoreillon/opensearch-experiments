"""Shared OpenSearch connection used by every other module."""
from opensearchpy import OpenSearch

INDEX = "movies"

client = OpenSearch(hosts=[{"host": "localhost", "port": 9200}], use_ssl=False)
