"""Turn a plain-language question into filters plus a semantic query (Step 9).

The LLM only fills in a form. The database does the filtering, and Pydantic checks the form
before anything uses it.
"""

import anthropic
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .filters import Filters

load_dotenv()

MODEL = "claude-opus-5-5"
MAX_ATTEMPTS = 2

SYSTEM_PROMPT = """You turn a question about buying property in Cyprus into search parameters.
The question may be in English or Greek. All listings are for sale.

filters: only rules the person actually stated. Leave everything else empty.
- "flat" means apartment. "3-bed" means min_bedrooms 3. "exactly 2 bedrooms" sets both limits.
- Fill types_any only when the person names several types ("house or villa", "apartment or studio").
  Then type stays empty. Use type for a single type. Never fill both.
- "under 250k" means max_price 250000.
- "sea view" is the feature sea_view. "near the beach" is near_beach. "near the marina" is near_marina.
  "a view" ("with a view", "με θέα") with no other detail also means sea_view, our only view feature.
- A feature the person does not want ("without a pool", "no garden") goes in exclude_features.

semantic_query: the descriptive part for text search, such as "quiet family apartment".
Leave out prices, the district and anything the person does not want.

clarifying_question: if the person uses a price word without a number ("cheap", "affordable",
"not too expensive"), do not guess a price. Ask for their maximum budget, in their language.
Otherwise leave it empty.

"near the sea" is vague: keep it in semantic_query and add no feature."""


class ParseError(Exception):
    """The model did not return a usable form."""


class ParsedQuery(BaseModel):
    """What the LLM must return for one question."""

    model_config = ConfigDict(extra="forbid")  # an unknown key is an error, not ignored

    filters: Filters = Field(default_factory=Filters)  # exact rules, applied by SQL
    semantic_query: str = Field(min_length=1)  # the meaning part, used by hybrid search
    clarifying_question: str | None = None  # if set, ask the person before searching


def parse_query(question: str, client: anthropic.Anthropic | None = None) -> ParsedQuery:
    """Ask Claude to fill in the form; try once more if the form is invalid."""
    client = client or anthropic.Anthropic()
    last_problem = "no attempt made"
    for _ in range(MAX_ATTEMPTS):
        try:
            response = client.beta.messages.parse(
                model=MODEL,
                max_tokens=4000,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": question}],
                output_format=ParsedQuery,  # the API is told the shape, Pydantic checks it
                output_config={"effort": "low"},  # a small, simple task
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",  # if the model declines, the API tries another one
            )
        except ValidationError as error:
            last_problem = str(error)
            continue
        if response.stop_reason != "refusal" and response.parsed_output is not None:
            return response.parsed_output
        last_problem = f"no form returned (stop_reason={response.stop_reason})"
    raise ParseError(f"could not parse {question!r}: {last_problem}")
