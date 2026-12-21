"""Reranking tests with a fake model: they check our plumbing, not the model's judgement."""

from cyprus_rag.db import get_conn
from cyprus_rag.filters import Filters
from cyprus_rag.hybrid import hybrid_search
from cyprus_rag.rerank import search_and_rerank


class FakeReranker:
    """Scores texts by position, so the LAST candidate becomes the best."""

    def __init__(self):
        self.texts = []

    def score(self, question, texts):
        self.texts = texts
        return list(range(len(texts)))


def test_reranker_order_wins_and_only_k_are_kept():
    fake = FakeReranker()
    with get_conn() as conn:
        before = [r["id"] for r in hybrid_search(conn, "villa with garden", k=30)]
        after = search_and_rerank(conn, "villa with garden", k=5, reranker=fake)
    assert [r["id"] for r in after] == before[::-1][:5]
    assert len(fake.texts) == 30  # the model only ever sees the candidates


def test_filters_still_apply():
    with get_conn() as conn:
        rows = search_and_rerank(conn, "villa", filters=Filters(district="Paphos"),
                                 reranker=FakeReranker())
    assert rows and all(r["district"] == "Paphos" for r in rows)


def test_nothing_found_means_the_model_is_not_called():
    fake = FakeReranker()
    with get_conn() as conn:
        assert search_and_rerank(conn, "villa", filters=Filters(max_price=1), reranker=fake) == []
    assert fake.texts == []
