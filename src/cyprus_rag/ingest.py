"""Load data/listings.jsonl into Postgres. Safe to run any number of times.

Run:  uv run python -m cyprus_rag.ingest
"""

import argparse
from pathlib import Path

import psycopg

from .db import get_conn, init_schema
from .schema import DatasetRow, Listing

COLUMNS = ["id", "title", "description", "description_language", "type", "district", "area",
           "price", "bedrooms", "bathrooms", "size_m2", "features", "listing_date"]

# Idempotent: a row with an existing id is updated instead of duplicated.
UPSERT_SQL = f"""
INSERT INTO listings ({", ".join(COLUMNS)})
VALUES ({", ".join(f"%({c})s" for c in COLUMNS)})
ON CONFLICT (id) DO UPDATE SET
    {", ".join(f"{c} = EXCLUDED.{c}" for c in COLUMNS if c != "id")}
"""


def read_listings(path: Path) -> list[Listing]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [DatasetRow.model_validate_json(line).listing for line in lines if line.strip()]


def ingest(conn: psycopg.Connection, listings: list[Listing]) -> int:
    init_schema(conn)
    params = [l.model_dump(mode="json") for l in listings]  # enums become plain strings
    with conn.cursor() as cur:
        cur.executemany(UPSERT_SQL, params)
    conn.commit()
    return len(params)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--path", default="data/listings.jsonl")
    args = ap.parse_args()
    listings = read_listings(Path(args.path))
    with get_conn() as conn:
        n = ingest(conn, listings)
        total = conn.execute("SELECT count(*) FROM listings").fetchone()[0]
    print(f"upserted {n} listings; table now has {total} rows")


if __name__ == "__main__":
    main()
