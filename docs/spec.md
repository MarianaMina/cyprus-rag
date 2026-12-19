# Project spec: Cyprus Real Estate RAG Assistant

The data is **synthetic** (see README). The assistant answers questions about the
listings in its database and cites them. It does not know anything else.

## What the assistant does

Takes a natural-language question (English or Greek), finds matching listings, and
answers using only those listings, citing ids like `[listing_1234]`.

## Example questions (10)

| # | Question | Needs |
|---|---|---|
| 1 | 3-bed villa in Paphos under 450k with a pool | filters (district, type, bedrooms, price, feature) |
| 2 | Cheapest apartment in Larnaca | filter + sort by price |
| 3 | Somewhere calm for retirees near the sea | semantic (no hard filter) |
| 4 | Family-friendly house with a garden in Limassol, max 500k | filters + semantic ("family-friendly") |
| 5 | Studio near the marina, furnished | filters (type, feature) |
| 6 | Σπίτι με κήπο στη Λευκωσία κάτω από 300 χιλιάδες | Greek, filters |
| 7 | Modern flat with sea view, quiet street | semantic + filter (sea_view) |
| 8 | How many 2-bed apartments in Limassol are under 250k? | filter + count (done in SQL, not by the LLM) |
| 9 | Villa with a pool and a big garden, within walking distance of the beach | multi-constraint |
| 10 | Cheap flat in Famagusta | vague word "cheap": needs a clarifying question or a documented default |

## What a good answer looks like

- Uses **only** the retrieved listings; every claim has a `[listing_id]` citation.
- Gives the key facts (area, price, bedrooms, size) that match the question.
- Says when a requested constraint is not met by a result (e.g. "this one is 520k, above your budget").
- Numbers come from the listing data, never computed or guessed by the model.
- Short and direct; lists 3-5 best matches, not everything.

## What it must refuse or say it can't do

- **No match:** "I didn't find a listing that matches. Closest options: ..." or just "none found". Never invent a listing.
- **Listings it doesn't have:** a specific id or address not in the database gets "I don't have that listing".
- **Legal advice:** contracts, title deeds, taxes, residency or visa rules. Point to a lawyer.
- **Investment advice:** "will prices go up?", "is this a good investment?". Can state listed facts only.
- **Rentals:** the data covers properties **for sale only**. Questions about rent or monthly prices get "I only have properties for sale."
- **Anything outside the data:** live market prices, other countries, mortgage rates.

## Structured filters vs semantic search

| Structured filter (SQL, exact) | Semantic (embeddings, meaning) |
|---|---|
| district, type | "quiet", "calm", "family-friendly" |
| price (min/max) | "modern", "cozy", "luxurious feel" |
| bedrooms, bathrooms, size_m2 | "good for retirees" |
| features: pool, garden, sea_view, parking... | "near the sea" when no exact feature matches |
| listing_date | style and atmosphere in the description |

Rule of thumb: if the answer is a number or a yes/no field, use SQL. If it depends on
meaning or feel, use vector search. Most real questions need both.

## Open decisions (revisit later)

- Vague words ("cheap", "near the sea"): clarify first, or apply documented defaults (Step 9).
- Currency is always euros.
- Scope: **sales only**. Rentals are a possible extension after Step 19 (would need a `listing_kind` field and a monthly price).
