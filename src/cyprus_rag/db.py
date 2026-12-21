import os

import psycopg
from dotenv import load_dotenv

load_dotenv()


def get_conn() -> psycopg.Connection:
    url = os.environ.get("DATABASE_URL", "postgresql://rag:rag@localhost:5432/rag")
    return psycopg.connect(url, connect_timeout=5)  # fail instead of hanging if the database is down


# The listings table. Hidden ground truth (`truth`) is NOT stored here: the assistant
# must never be able to see it. Evals read it from data/listings.jsonl instead.
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS listings (
    id                   text PRIMARY KEY,
    title                text    NOT NULL,
    description          text    NOT NULL,
    description_language text    NOT NULL CHECK (description_language IN ('en', 'el', 'mixed')),
    type                 text    NOT NULL CHECK (type IN
        ('apartment', 'house', 'villa', 'townhouse', 'studio', 'penthouse')),
    district             text    NOT NULL CHECK (district IN
        ('Nicosia', 'Limassol', 'Larnaca', 'Paphos', 'Famagusta')),
    area                 text    NOT NULL,
    price                integer NOT NULL CHECK (price > 0),
    bedrooms             integer NOT NULL CHECK (bedrooms >= 0),
    bathrooms            integer NOT NULL CHECK (bathrooms >= 1),
    size_m2              integer NOT NULL CHECK (size_m2 > 0),
    features             text[]  NOT NULL DEFAULT '{}',
    listing_date         date    NOT NULL
);
CREATE INDEX IF NOT EXISTS listings_district_idx ON listings (district);
CREATE INDEX IF NOT EXISTS listings_price_idx    ON listings (price);
CREATE INDEX IF NOT EXISTS listings_bedrooms_idx ON listings (bedrooms);
CREATE INDEX IF NOT EXISTS listings_features_idx ON listings USING GIN (features);
"""


EMBED_DIM = 384  # multilingual-e5-small

EMBEDDING_SQL = f"""
ALTER TABLE listings ADD COLUMN IF NOT EXISTS embedding vector({EMBED_DIM});
"""


# Keyword search column. Postgres keeps it in sync with title + description on its own.
# English and Greek stemmers are both applied, so "pools" ~ "pool" and "πισίνες" ~ "πισίνα".
KEYWORD_SQL = """
ALTER TABLE listings ADD COLUMN IF NOT EXISTS tsv tsvector GENERATED ALWAYS AS (
    to_tsvector('english', title || ' ' || description) ||
    to_tsvector('greek',   title || ' ' || description)
) STORED;
CREATE INDEX IF NOT EXISTS listings_tsv_idx ON listings USING GIN (tsv);
"""


def init_schema(conn: psycopg.Connection) -> None:
    conn.execute(SCHEMA_SQL)
    conn.execute(EMBEDDING_SQL)
    conn.execute(KEYWORD_SQL)
