"""Step 8 experiment: keyword-only vs vector-only vs hybrid (RRF) on the same queries.

P@10 = how many of the top 10 results are correct (judged from the structured fields and
the hidden truth). 'chance' = share of correct listings in the whole dataset.
Run:  uv run python notebooks/05_hybrid_comparison.py
"""

from pathlib import Path

from cyprus_rag.db import get_conn
from cyprus_rag.hybrid import hybrid_search
from cyprus_rag.keyword import keyword_search
from cyprus_rag.schema import DatasetRow
from cyprus_rag.vector import vector_search

rows = [DatasetRow.model_validate_json(l) for l in Path("data/listings.jsonl").read_text(encoding="utf-8").splitlines()]
by_id = {r.listing.id: r for r in rows}


def has(r, f): return f in [x.value for x in r.listing.features]
def vibe(r, v): return v in [x.value for x in r.truth.vibes]
def d(r): return r.listing.district.value
def t(r): return r.listing.type.value


QUERIES = [  # (group, query, rule for a correct listing)
    ("exact", "Paphos villa pool", lambda r: d(r) == "Paphos" and t(r) == "villa" and has(r, "pool")),
    ("exact", "Chloraka", lambda r: r.listing.area == "Chloraka"),
    ("exact", "πισίνα Λευκωσία", lambda r: d(r) == "Nicosia" and has(r, "pool")),
    ("meaning", "somewhere calm for retirees", lambda r: vibe(r, "quiet")),
    ("meaning", "family home near schools", lambda r: vibe(r, "family_friendly")),
    ("meaning", "luxury", lambda r: vibe(r, "luxury")),
    ("meaning", "somewhere to swim", lambda r: has(r, "pool")),
    ("meaning", "seaside apartment", lambda r: t(r) == "apartment" and has(r, "near_beach")),
    ("meaning", "μικρό διαμέρισμα κοντά στην παραλία", lambda r: t(r) in ("apartment", "studio") and has(r, "near_beach")),
    ("hard", "cheap flat in Famagusta", lambda r: d(r) == "Famagusta" and t(r) in ("apartment", "studio") and r.listing.price < 250_000),
    ("hard", "apartment under 300000", lambda r: t(r) == "apartment" and r.listing.price < 300_000),
    ("hard", "villa without a pool", lambda r: t(r) == "villa" and not has(r, "pool")),
    ("mixed", "modern apartment in quiet area", lambda r: t(r) == "apartment" and vibe(r, "modern") and vibe(r, "quiet")),
    ("mixed", "quiet villa in Paphos", lambda r: d(r) == "Paphos" and t(r) == "villa" and vibe(r, "quiet")),
    ("mixed", "family-friendly apartment in Larnaca with parking", lambda r: d(r) == "Larnaca" and t(r) == "apartment" and vibe(r, "family_friendly") and has(r, "parking")),
    ("mixed", "modern villa with sea view in Limassol", lambda r: d(r) == "Limassol" and t(r) == "villa" and vibe(r, "modern") and has(r, "sea_view")),
    ("mixed", "luxury penthouse near the marina", lambda r: t(r) == "penthouse" and vibe(r, "luxury") and has(r, "near_marina")),
    ("mixed", "cozy townhouse with a garden", lambda r: t(r) == "townhouse" and vibe(r, "cozy") and has(r, "garden")),
]


def p10(hits, ok):
    return sum(ok(by_id[h["id"]]) for h in hits[:10]) / 10 if hits else 0.0


if __name__ == "__main__":
    with get_conn() as conn:
        print(f"{'query':<52}{'chance':>7}{'keyword':>9}{'vector':>8}{'hybrid':>8}")
        results = []
        for group, q, ok in QUERIES:
            chance = sum(ok(r) for r in rows) / len(rows)
            kw, vec, hyb = (p10(keyword_search(conn, q, k=10), ok), p10(vector_search(conn, q, k=10), ok),
                            p10(hybrid_search(conn, q, k=10), ok))
            results.append((group, q, kw, vec, hyb))
            best = max(kw, vec)
            flag = "  <- hybrid beats both" if hyb > best else "  <- hybrid LOSES to the best single" if hyb < best else ""
            print(f"[{group:<7}] {q:<42}{chance:>7.0%}{kw:>9.0%}{vec:>8.0%}{hyb:>8.0%}{flag}")
        print("\naverage P@10 by group:")
        for g in ["exact", "meaning", "hard", "mixed", None]:
            rs = [r for r in results if g is None or r[0] == g]
            print(f"  {(g or 'ALL'):<8} (n={len(rs):>2})  keyword {sum(r[2] for r in rs)/len(rs):>4.0%}   "
                  f"vector {sum(r[3] for r in rs)/len(rs):>4.0%}   hybrid {sum(r[4] for r in rs)/len(rs):>4.0%}")
