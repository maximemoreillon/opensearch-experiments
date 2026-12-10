"""Connection settings, overridable with environment variables."""
import os

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql+psycopg://app:app@localhost:5433/movies")
OPENSEARCH_URL = os.environ.get("OPENSEARCH_URL", "http://localhost:9200")
