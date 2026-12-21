"""The answer key (Step 13): which listings SHOULD be found for a question.

Each golden question carries a rule. Code applies the rule to the synthetic dataset, including
the hidden truth the assistant never sees, so no LLM decides what is correct.
"""

from pathlib import Path

from pydantic import BaseModel, ConfigDict

from .filters import Filters
from .schema import DatasetRow, Feature, PropertyType, Vibe


class Rule(BaseModel):
    """A listing is correct if it satisfies ALL of these."""

    model_config = ConfigDict(extra="forbid")

    filters: Filters = Filters()  # facts: district, type, price, bedrooms, features
    area: str | None = None  # a village or neighbourhood, e.g. Chloraka
    vibes: list[Vibe] = []  # hidden truth: quiet, family_friendly, modern, luxury, cozy
    # "either of these": people ask for it, although the assistant's own filters cannot express it
    any_types: list[PropertyType] = []
    any_features: list[Feature] = []
    impossible: bool = False  # nothing can be correct: a rental, or a place outside Cyprus

    def matches(self, row: DatasetRow) -> bool:
        listing, f = row.listing, self.filters
        features = set(listing.features)
        return (
            not self.impossible
            and (not self.any_types or listing.type in self.any_types)
            and (not self.any_features or bool(set(self.any_features) & features))
            and (f.district is None or listing.district == f.district)
            and (f.type is None or listing.type == f.type)
            and (f.min_price is None or listing.price >= f.min_price)
            and (f.max_price is None or listing.price <= f.max_price)
            and (f.min_bedrooms is None or listing.bedrooms >= f.min_bedrooms)
            and (f.max_bedrooms is None or listing.bedrooms <= f.max_bedrooms)
            and set(f.features) <= features
            and not set(f.exclude_features) & features
            and (self.area is None or listing.area == self.area)
            and set(self.vibes) <= set(row.truth.vibes)
        )

    def relevant_ids(self, rows: list[DatasetRow]) -> list[str]:
        return [r.listing.id for r in rows if self.matches(r)]


def load_dataset(path: Path = Path("data/listings.jsonl")) -> list[DatasetRow]:
    return [DatasetRow.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines()]
