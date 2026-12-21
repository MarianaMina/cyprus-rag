"""Retrieval measures (Step 14).

`found` is what the search returned, best first. `relevant` is the answer key's set of correct ids.
These only make sense when at least one listing is correct; no-answer questions are scored apart.
"""


def _hits(found: list[str], relevant: set[str], k: int) -> int:
    return sum(1 for i in found[:k] if i in relevant)


def precision_at_k(found: list[str], relevant: set[str], k: int) -> float:
    """Of the k places, how many hold a correct listing. An empty place counts against it."""
    return _hits(found, relevant, k) / k


def recall_at_k(found: list[str], relevant: set[str], k: int) -> float:
    """Of ALL correct listings, how many are in the top k."""
    return _hits(found, relevant, k) / len(relevant)


def capped_recall_at_k(found: list[str], relevant: set[str], k: int) -> float:
    """Of the correct listings that could fit in k places, how many did we get.

    Plain recall@10 cannot exceed 10/489 when 489 listings are correct; this can reach 100%.
    """
    return _hits(found, relevant, k) / min(k, len(relevant))


def reciprocal_rank(found: list[str], relevant: set[str]) -> float:
    """1 / position of the first correct listing (1st = 1, 2nd = 0.5), or 0 if there is none.

    MRR is the average of this over many questions.
    """
    return next((1 / position for position, i in enumerate(found, start=1) if i in relevant), 0.0)
