"""Type a question, see the listings: parse (Claude) -> filters -> hybrid search -> rerank.

Each question is one or two paid API calls. Needs the database running (docker compose up -d).

Run:  uv run python notebooks/09_try_search.py
"""

from cyprus_rag.db import get_conn
from cyprus_rag.query_parser import parse_query
from cyprus_rag.rerank import Reranker, search_and_rerank


def main() -> None:
    reranker = Reranker()
    with get_conn() as conn:
        while question := input("\nYour question (Enter to quit): ").strip():
            parsed = parse_query(question)
            if parsed.clarifying_question:
                reply = input(f"{parsed.clarifying_question} ").strip()
                parsed = parse_query(f"{question}. My answer to '{parsed.clarifying_question}': {reply}")

            print("filters:", parsed.filters.model_dump(mode="json", exclude_defaults=True))
            print("search text:", parsed.semantic_query)
            rows = search_and_rerank(conn, parsed.semantic_query, filters=parsed.filters, reranker=reranker)
            if not rows:
                print("No listing matches those rules.")
            for row in rows:
                print(f"  {row['id']}  €{row['price']:,}  {row['title']}  ({row['area']}, {row['district']})")


if __name__ == "__main__":
    main()
