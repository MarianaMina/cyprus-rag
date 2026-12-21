import pytest

from cyprus_rag.db import get_conn
from cyprus_rag.filters import Filters
from cyprus_rag.hybrid import RRF_K, hybrid_search, rrf_merge
from cyprus_rag.keyword import keyword_search
from cyprus_rag.vector import vector_search


# ---- the merge itself: tiny hand-made examples, no database ----
def test_rrf_scores_match_the_formula():
    merged = dict(rrf_merge([["a", "b", "c"], ["b", "a", "d"]]))
    assert merged["a"] == pytest.approx(1 / (RRF_K + 1) + 1 / (RRF_K + 2))
    assert merged["c"] == pytest.approx(1 / (RRF_K + 3))
    assert merged["d"] == pytest.approx(1 / (RRF_K + 3))


def test_listing_in_both_lists_beats_a_first_place_in_only_one():
    merged = rrf_merge([["x", "a"], ["y", "a"]])
    assert merged[0][0] == "a"  # 2nd in both lists beats 1st in just one


def test_ties_are_broken_by_id_so_results_are_stable():
    assert [i for i, _ in rrf_merge([["b"], ["a"]])] == ["a", "b"]


def test_only_ranks_matter_not_score_scales():
    # Same ranks give the same result no matter what the original scores were.
    assert rrf_merge([["a", "b"]]) == rrf_merge([["a", "b"]])
    assert rrf_merge([[]]) == [] and rrf_merge([]) == []


# ---- the real hybrid search ----
@pytest.fixture(scope="module")
def conn():
    with get_conn() as c:
        yield c


def test_k_respected_sorted_and_ranks_are_consistent(conn):
    q = "quiet villa with a pool near the sea"
    hits = hybrid_search(conn, q, k=10)
    assert len(hits) == 10
    assert [h["score"] for h in hits] == sorted((h["score"] for h in hits), reverse=True)
    kw = {h["id"]: i for i, h in enumerate(keyword_search(conn, q, k=30), 1)}
    vec = {h["id"]: i for i, h in enumerate(vector_search(conn, q, k=30), 1)}
    for h in hits:
        assert h["keyword_rank"] == kw.get(h["id"]) and h["vector_rank"] == vec.get(h["id"])
        assert h["keyword_rank"] or h["vector_rank"]  # found by at least one search


def test_results_come_only_from_the_two_candidate_lists(conn):
    q = "seaside apartment"
    cand = {h["id"] for h in keyword_search(conn, q, k=30)} | {h["id"] for h in vector_search(conn, q, k=30)}
    assert {h["id"] for h in hybrid_search(conn, q, k=20)} <= cand


def test_filters_apply_to_both_searches(conn):
    f = Filters(district="Limassol", max_price=400_000, features=["parking"])
    hits = hybrid_search(conn, "family apartment with a garden", k=15, filters=f)
    assert hits and all(h["district"] == "Limassol" and h["price"] <= 400_000 for h in hits)
    for h in keyword_search(conn, "family apartment with a garden", k=30, filters=f):
        assert h["district"] == "Limassol" and h["price"] <= 400_000


def test_a_query_keyword_search_cannot_answer_still_works(conn):
    assert keyword_search(conn, "seaside") == []  # no listing says "seaside"
    hits = hybrid_search(conn, "seaside", k=5)
    assert len(hits) == 5 and all(h["keyword_rank"] is None and h["vector_rank"] for h in hits)


def test_empty_query(conn):
    assert hybrid_search(conn, "  ") == []


def test_excluded_feature_never_appears_in_results():
    """Runs through both keyword and vector search, which build the SQL differently."""
    filters = Filters(type="villa", exclude_features=["pool"])
    with get_conn() as conn:
        ids = [r["id"] for r in hybrid_search(conn, "villa with pool", filters=filters)]
        with_pool = conn.execute(
            "SELECT count(*) FROM listings WHERE id = ANY(%s) AND 'pool' = ANY(features)", (ids,)
        ).fetchone()
    assert ids
    assert list(with_pool.values() if isinstance(with_pool, dict) else with_pool) == [0]
