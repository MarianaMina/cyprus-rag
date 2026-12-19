from pathlib import Path

import pytest

from cyprus_rag.db import get_conn
from cyprus_rag.ingest import ingest, read_listings

DATA = Path(__file__).parent.parent / "data" / "listings.jsonl"


@pytest.fixture(scope="module")
def listings():
    return read_listings(DATA)


def count(conn):
    return conn.execute("SELECT count(*) FROM listings").fetchone()[0]


def test_ingest_twice_does_not_duplicate(listings):
    with get_conn() as conn:
        ingest(conn, listings)
        first = count(conn)
        ingest(conn, listings)
        assert count(conn) == first == len(listings)


def test_reingest_repairs_changed_row(listings):
    with get_conn() as conn:
        ingest(conn, listings)
        conn.execute("UPDATE listings SET price = 1 WHERE id = %s", (listings[0].id,))
        conn.commit()
        ingest(conn, listings)
        price = conn.execute("SELECT price FROM listings WHERE id = %s", (listings[0].id,)).fetchone()[0]
        assert price == listings[0].price


def test_filters_match_python_computation(listings):
    expected = {l.id for l in listings if l.district.value == "Limassol" and l.price < 400_000 and l.bedrooms >= 3}
    with get_conn() as conn:
        ingest(conn, listings)
        rows = conn.execute(
            "SELECT id FROM listings WHERE district='Limassol' AND price < 400000 AND bedrooms >= 3"
        ).fetchall()
    assert {r[0] for r in rows} == expected


def test_features_array_filter(listings):
    expected = {l.id for l in listings if "pool" in [f.value for f in l.features]}
    with get_conn() as conn:
        ingest(conn, listings)
        rows = conn.execute("SELECT id FROM listings WHERE features @> ARRAY['pool']").fetchall()
    assert {r[0] for r in rows} == expected


def test_database_rejects_bad_district():
    import psycopg

    with get_conn() as conn, pytest.raises(psycopg.errors.CheckViolation):
        conn.execute(
            "INSERT INTO listings VALUES ('listing_x','t','d','en','villa','Atlantis','a',1,1,1,1,'{}','2026-01-01')"
        )
