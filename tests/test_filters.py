import numpy as np
import pytest
from pgvector.psycopg import register_vector
from pydantic import ValidationError

from cyprus_rag.db import get_conn
from cyprus_rag.filters import Filters
from cyprus_rag.vector import default_embedder, vector_search


def test_no_filters_gives_empty_where():
    assert Filters().to_sql() == ("", {})


def test_filters_become_parameterised_sql():
    where, params = Filters(district="Limassol", max_price=400_000, features=["pool", "garden"]).to_sql()
    assert where.startswith("WHERE ") and where.count(" AND ") == 2
    assert params["f_district"] == "Limassol" and params["f_max_price"] == 400_000
    assert params["f_features"] == ["pool", "garden"]
    assert "Limassol" not in where  # values never pasted into the SQL text


@pytest.mark.parametrize("bad", [
    {"district": "Atlantis"}, {"min_price": 500, "max_price": 100}, {"min_bedrooms": 4, "max_bedrooms": 2},
    {"features": ["jacuzzi"]}, {"max_price": -1},
])
def test_invalid_filters_rejected(bad):
    with pytest.raises(ValidationError):
        Filters(**bad)


@pytest.fixture(scope="module")
def conn():
    with get_conn() as c:
        yield c


QUERY = "quiet apartment near the sea"


def matching_ids(conn, f):
    where, params = f.to_sql()
    return {r[0] for r in conn.execute(f"SELECT id FROM listings {where}", params).fetchall()}


def test_every_result_satisfies_the_filter(conn):
    f = Filters(district="Limassol", max_price=400_000, min_bedrooms=2, features=["parking"])
    hits = vector_search(conn, QUERY, k=15, filters=f)
    assert len(hits) == 15 and {h["id"] for h in hits} <= matching_ids(conn, f)
    assert all(h["district"] == "Limassol" and h["price"] <= 400_000 for h in hits)


def test_narrow_filter_still_returns_k_results_close_to_exact_answer(conn):
    f = Filters(district="Famagusta", type="studio")  # about 35 of 2000 listings
    assert len(matching_ids(conn, f)) >= 10
    hits = vector_search(conn, QUERY, k=10, filters=f)
    assert len(hits) == 10
    # brute force: exact top 10 among the matching listings, computed in Python
    register_vector(conn)
    where, params = f.to_sql()
    rows = conn.execute(f"SELECT id, embedding FROM listings {where}", params).fetchall()
    q = default_embedder().encode([QUERY], prefix="query: ")[0]
    exact = [r[0] for r in sorted(rows, key=lambda r: -float(np.dot(r[1].to_numpy(), q)))[:10]]
    assert len({h["id"] for h in hits} & set(exact)) >= 9


def test_fewer_matches_than_k_returns_all_of_them(conn):
    f = Filters(district="Paphos", type="studio", max_price=60_000)
    expected = matching_ids(conn, f)
    assert 0 < len(expected) < 10
    assert {h["id"] for h in vector_search(conn, QUERY, k=10, filters=f)} == expected


def test_filter_matching_nothing_gives_empty_list(conn):
    assert vector_search(conn, QUERY, filters=Filters(type="studio", min_bedrooms=3)) == []


def test_filtering_after_the_top_k_loses_results_this_is_why_we_prefilter(conn):
    f = Filters(district="Famagusta", type="studio")
    pre = vector_search(conn, QUERY, k=10, filters=f)
    top10_then_filter = [h for h in vector_search(conn, QUERY, k=10) if h["id"] in matching_ids(conn, f)]
    assert len(pre) == 10 and len(top10_then_filter) < len(pre)


def test_types_any_becomes_sql_with_parameters():
    where, params = Filters(types_any=["house", "villa"]).to_sql()
    assert "type = ANY(%(f_types_any)s::text[])" in where
    assert params["f_types_any"] == ["house", "villa"] and "villa" not in where


def test_type_and_types_any_cannot_both_be_set():
    with pytest.raises(ValidationError):
        Filters(type="villa", types_any=["house", "villa"])


def test_types_any_works_through_every_search(conn):
    from cyprus_rag.hybrid import hybrid_search
    ids = [r["id"] for r in hybrid_search(conn, "family home with garden", filters=Filters(types_any=["house", "villa"]))]
    kinds = {(r["type"] if isinstance(r, dict) else r[0]) for r in conn.execute("SELECT type FROM listings WHERE id = ANY(%s)", (ids,)).fetchall()}
    assert ids and kinds <= {"house", "villa"} and len(kinds) == 2
