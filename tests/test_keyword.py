import pytest

from cyprus_rag.db import get_conn, init_schema
from cyprus_rag.keyword import keyword_search


@pytest.fixture(scope="module")
def conn():
    with get_conn() as c:
        init_schema(c)
        c.commit()
        yield c


def ids(hits):
    return [h["id"] for h in hits]


def test_exact_place_name_finds_exactly_that_area(conn):
    expected = {r[0] for r in conn.execute("SELECT id FROM listings WHERE area = 'Chloraka'").fetchall()}
    assert set(ids(keyword_search(conn, "Chloraka", k=5000))) == expected


def test_results_sorted_best_first_and_k_respected(conn):
    hits = keyword_search(conn, "villa pool Paphos", k=7)
    assert len(hits) == 7
    scores = [h["score"] for h in hits]
    assert scores == sorted(scores, reverse=True)


def test_more_matching_words_rank_higher(conn):
    top = keyword_search(conn, "Paphos villa pool garden", k=1)[0]
    text = conn.execute("SELECT lower(title || ' ' || description) FROM listings WHERE id = %s", (top["id"],)).fetchone()[0]
    assert sum(w in text for w in ["paphos", "villa", "pool", "garden"]) >= 3


def test_stemming_plural_equals_singular(conn):
    assert ids(keyword_search(conn, "pools", k=50)) == ids(keyword_search(conn, "pool", k=50))


def test_greek_query_finds_greek_listings(conn):
    hits = keyword_search(conn, "πισίνα", k=20)
    assert hits
    assert ids(hits) == ids(keyword_search(conn, "πισίνες", k=20))  # same Greek root


def test_empty_and_stopword_only_queries(conn):
    assert keyword_search(conn, "") == []
    assert keyword_search(conn, "   ") == []
    assert keyword_search(conn, "the and of") == []


def test_no_match_gives_empty(conn):
    assert keyword_search(conn, "xyzzyplugh") == []
