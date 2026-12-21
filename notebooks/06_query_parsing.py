"""Step 9: does Claude fill in the form correctly? 20 questions against the real API (costs money).

The expected forms were written before the first run. Only the filters and "did it ask for the
budget?" are compared; semantic_query is free text, so it is printed for reading.

Run: uv run python notebooks/06_query_parsing.py
"""

from cyprus_rag.query_parser import ParseError, parse_query

ASK = True  # expect a clarifying question

# (question, expected filters, expect a clarifying question?)
EXAMPLES = [
    ("flat in Famagusta under 250k with parking",
     {"type": "apartment", "district": "Famagusta", "max_price": 250000, "features": ["parking"]}, False),
    ("3-bed house in Limassol with a garden",
     {"type": "house", "district": "Limassol", "min_bedrooms": 3, "features": ["garden"]}, False),
    ("villa with a pool and sea view in Paphos",
     {"type": "villa", "district": "Paphos", "features": ["pool", "sea_view"]}, False),
    ("apartment between 150000 and 300000 euros in Larnaca",
     {"type": "apartment", "district": "Larnaca", "min_price": 150000, "max_price": 300000}, False),
    ("penthouse in Nicosia over 500k",
     {"type": "penthouse", "district": "Nicosia", "min_price": 500000}, False),
    ("studio near the beach, max 120,000",
     {"type": "studio", "max_price": 120000, "features": ["near_beach"]}, False),
    ("exactly 2 bedrooms, furnished, with air conditioning",
     {"min_bedrooms": 2, "max_bedrooms": 2, "features": ["furnished", "air_conditioning"]}, False),
    ("townhouse with at most 3 bedrooms and a balcony",
     {"type": "townhouse", "max_bedrooms": 3, "features": ["balcony"]}, False),
    ("3-bed near Limassol marina under 400k with a garden",
     {"district": "Limassol", "min_bedrooms": 3, "max_price": 400000,
      "features": ["near_marina", "garden"]}, False),
    ("villa without a pool",
     {"type": "villa", "exclude_features": ["pool"]}, False),
    ("flat in Paphos, not furnished, under 200k",
     {"type": "apartment", "district": "Paphos", "max_price": 200000, "exclude_features": ["furnished"]}, False),
    ("cheap flat in Limassol",
     {"type": "apartment", "district": "Limassol"}, ASK),
    ("an affordable family house",
     {"type": "house"}, ASK),
    ("quiet modern apartment",
     {"type": "apartment"}, False),
    ("something cosy near the sea",
     {}, False),
    ("διαμέρισμα στη Λεμεσό με πάρκινγκ μέχρι 200000",
     {"type": "apartment", "district": "Limassol", "max_price": 200000, "features": ["parking"]}, False),
    ("φθηνό σπίτι στη Λάρνακα",
     {"type": "house", "district": "Larnaca"}, ASK),
    ("we are a family of five and need at least four bedrooms, budget half a million",
     {"min_bedrooms": 4, "max_price": 500000}, False),
    ("I don't want to pay more than 350 thousand for a house with parking, no pool please",
     {"type": "house", "max_price": 350000, "features": ["parking"], "exclude_features": ["pool"]}, False),
    ("show me what you have in Nicosia",
     {"district": "Nicosia"}, False),
]

# Added after the first run missed "budget half a million" (19/20). Their wording is deliberately
# not in the instructions, to check the fix teaches the idea rather than one sentence.
BUDGET_EXAMPLES = [
    ("a house in Paphos, we can spend around 300 grand",
     {"type": "house", "district": "Paphos", "max_price": 300000}, False),
    ("2-bedroom flat, my limit is one hundred and eighty thousand",
     {"type": "apartment", "min_bedrooms": 2, "max_price": 180000}, False),
    ("villa in Limassol, I have 1.2 million to spend",
     {"type": "villa", "district": "Limassol", "max_price": 1200000}, False),
    ("studio in Larnaca, savings of 90k",
     {"type": "studio", "district": "Larnaca", "max_price": 90000}, False),
    ("σπίτι στην Πάφο, ο προϋπολογισμός μου είναι 250 χιλιάδες",
     {"type": "house", "district": "Paphos", "max_price": 250000}, False),
    ("penthouse, money is no object",
     {"type": "penthouse"}, False),
]


def normalise(filters: dict) -> dict:
    """Ignore the order of features."""
    return {k: sorted(v) if isinstance(v, list) else v for k, v in filters.items()}


def main(examples=None) -> None:
    examples = examples or EXAMPLES + BUDGET_EXAMPLES
    passed = 0
    for number, (question, expected, ask) in enumerate(examples, 1):
        try:
            result = parse_query(question)
        except ParseError as error:
            print(f"{number:2} ERROR {question}\n      {error}")
            continue
        got = normalise(result.filters.model_dump(mode="json", exclude_defaults=True))
        ok = got == normalise(expected) and bool(result.clarifying_question) == ask
        passed += ok
        print(f"{number:2} {'ok  ' if ok else 'DIFF'}  {question}")
        print(f"      semantic_query: {result.semantic_query}")
        if result.clarifying_question:
            print(f"      asks: {result.clarifying_question}")
        if not ok:
            print(f"      expected: {normalise(expected)} ask={ask}")
            print(f"      got:      {got} ask={bool(result.clarifying_question)}")
    print(f"\n{passed}/{len(examples)} as expected")


if __name__ == "__main__":
    main()
