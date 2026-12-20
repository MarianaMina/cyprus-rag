"""Step 7 experiment: keyword search vs vector search on the same queries.

P@10 = how many of the top 10 results are correct (judged from the structured fields and
the hidden truth). 'chance' = share of correct listings in the whole dataset.
Run:  uv run python notebooks/04_keyword_vs_vector.py
"""

from pathlib import Path

from cyprus_rag.db import get_conn
from cyprus_rag.filters import Filters
from cyprus_rag.keyword import keyword_search
from cyprus_rag.schema import DatasetRow
from cyprus_rag.vector import vector_search

rows = [DatasetRow.model_validate_json(l) for l in Path("data/listings.jsonl").read_text(encoding="utf-8").splitlines()]
by_id = {r.listing.id: r for r in rows}


def has(r, f): return f in [x.value for x in r.listing.features]
def vibe(r, v): return v in [x.value for x in r.truth.vibes]


QUERIES = [
    ("Paphos villa pool", lambda r: r.listing.district.value == "Paphos" and r.listing.type.value == "villa" and has(r, "pool")),
    ("Chloraka", lambda r: r.listing.area == "Chloraka"),
    ("πισίνα Λευκωσία", lambda r: r.listing.district.value == "Nicosia" and has(r, "pool")),
    ("somewhere calm for retirees", lambda r: vibe(r, "quiet")),
    ("family home near schools", lambda r: vibe(r, "family_friendly")),
    ("luxury", lambda r: vibe(r, "luxury")),
    ("cheap flat in Famagusta", lambda r: r.listing.district.value == "Famagusta" and r.listing.type.value in ("apartment", "studio") and r.listing.price < 250_000),
    ("apartment under 300000", lambda r: r.listing.type.value == "apartment" and r.listing.price < 300_000),
    ("somewhere to swim", lambda r: has(r, "pool")),
    ("seaside apartment", lambda r: r.listing.type.value == "apartment" and has(r, "near_beach")),
    ("villa without a pool", lambda r: r.listing.type.value == "villa" and not has(r, "pool")),
    ("modern apartment in quiet area", lambda r: r.listing.type.value == "apartment" and vibe(r, "modern") and vibe(r, "quiet")),
    ("μικρό διαμέρισμα κοντά στην παραλία", lambda r: r.listing.type.value in ("apartment", "studio") and has(r, "near_beach")),
]


def p10(hits, ok):
    return sum(ok(by_id[h["id"]]) for h in hits[:10]) / 10 if hits else 0.0


with get_conn() as conn:
    print(f"{'query':<38}{'chance':>7}{'keyword':>9}{'vector':>8}   winner")
    totals = [0.0, 0.0]
    for q, ok in QUERIES:
        chance = sum(ok(r) for r in rows) / len(rows)
        kw, vec = p10(keyword_search(conn, q, k=10), ok), p10(vector_search(conn, q, k=10), ok)
        totals[0] += kw; totals[1] += vec
        win = "keyword" if kw > vec else "vector" if vec > kw else "tie"
        print(f"{q:<38}{chance:>7.0%}{kw:>9.0%}{vec:>8.0%}   {win}")
    n = len(QUERIES)
    print(f"{'AVERAGE':<38}{'':>7}{totals[0]/n:>9.0%}{totals[1]/n:>8.0%}")

    print("\nSame questions, but the exact parts moved into SQL filters (vector search for the meaning):")
    filtered = [
        ("cheap flat in Famagusta", Filters(district="Famagusta", type="apartment", max_price=250_000), QUERIES[6][1]),
        ("apartment under 300000", Filters(type="apartment", max_price=300_000), QUERIES[7][1]),
        ("Paphos villa pool", Filters(district="Paphos", type="villa", features=["pool"]), QUERIES[0][1]),
        ("modern apartment in quiet area", Filters(type="apartment"), QUERIES[11][1]),
    ]
    for q, f, ok in filtered:
        print(f"  {q:<34} vector only {p10(vector_search(conn, q, k=10), ok):>4.0%}   vector + filters {p10(vector_search(conn, q, k=10, filters=f), ok):>4.0%}")
