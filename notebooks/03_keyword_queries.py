"""Step 6 experiment: where does keyword search work, and where does it fail?

For each query we define what a *correct* listing is (using the structured fields and the
hidden truth), then check how many of the top 10 results are correct, compared with the
share of correct listings in the whole dataset (the 'by chance' rate).
Run:  uv run python notebooks/03_keyword_queries.py
"""

from pathlib import Path

from cyprus_rag.db import get_conn
from cyprus_rag.keyword import keyword_search
from cyprus_rag.schema import DatasetRow

rows = [DatasetRow.model_validate_json(l) for l in Path("data/listings.jsonl").read_text(encoding="utf-8").splitlines()]
by_id = {r.listing.id: r for r in rows}


def has(r, f): return f in [x.value for x in r.listing.features]
def vibe(r, v): return v in [x.value for x in r.truth.vibes]


QUERIES = [  # (group, query, what counts as correct, predicate)
    ("works", "Paphos villa pool", "Paphos + villa + pool", lambda r: r.listing.district.value == "Paphos" and r.listing.type.value == "villa" and has(r, "pool")),
    ("works", "Chloraka", "area is Chloraka", lambda r: r.listing.area == "Chloraka"),
    ("works", "πισίνα Λευκωσία", "Nicosia + pool", lambda r: r.listing.district.value == "Nicosia" and has(r, "pool")),
    ("fails", "somewhere calm for retirees", "quiet vibe", lambda r: vibe(r, "quiet")),
    ("fails", "family home near schools", "family-friendly vibe", lambda r: vibe(r, "family_friendly")),
    ("fails", "luxury", "luxury vibe", lambda r: vibe(r, "luxury")),
    ("fails", "cheap flat in Famagusta", "Famagusta + apartment/studio + under 250k", lambda r: r.listing.district.value == "Famagusta" and r.listing.type.value in ("apartment", "studio") and r.listing.price < 250_000),
    ("fails", "apartment under 300000", "apartment + price under 300k", lambda r: r.listing.type.value == "apartment" and r.listing.price < 300_000),
    ("fails", "somewhere to swim", "has a pool", lambda r: has(r, "pool")),
    ("fails", "seaside apartment", "apartment + near the beach", lambda r: r.listing.type.value == "apartment" and has(r, "near_beach")),
    ("fails", "villa without a pool", "villa + NO pool", lambda r: r.listing.type.value == "villa" and not has(r, "pool")),
    ("mixed", "modern apartment in quiet area", "apartment + modern + quiet", lambda r: r.listing.type.value == "apartment" and vibe(r, "modern") and vibe(r, "quiet")),
]

with get_conn() as conn:
    print(f"{'query':<34}{'hits':>6}{'P@10':>7}{'chance':>8}   correct means")
    details = []
    for group, q, meaning, ok in QUERIES:
        hits = keyword_search(conn, q, k=5000)
        top = hits[:10]
        p10 = sum(ok(by_id[h["id"]]) for h in top) / 10 if top else 0.0
        chance = sum(ok(r) for r in rows) / len(rows)
        print(f"[{group:<5}] {q:<27}{len(hits):>6}{p10:>7.0%}{chance:>8.0%}   {meaning}")
        details.append((q, top[:3]))
    print()
    for q, top in details:
        print(q)
        for h in top:
            print(f"    {h['id']:<13}{h['title']} | {h['district']} €{h['price']:,}")
        if not top:
            print("    (no results)")
