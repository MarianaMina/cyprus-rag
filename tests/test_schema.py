from datetime import date

import pytest
from pydantic import ValidationError

from cyprus_rag.schema import Listing


def make(**overrides):
    base = dict(
        id="listing_1",
        title="Sea view apartment",
        description="Bright two bedroom apartment close to the marina.",
        type="apartment",
        district="Limassol",
        area="Germasogeia",
        price=320_000,
        bedrooms=2,
        bathrooms=1,
        size_m2=85,
        features=["sea_view", "parking"],
        listing_date=date(2026, 1, 15),
    )
    return Listing(**{**base, **overrides})


def test_valid_listing():
    assert make().district.value == "Limassol"


@pytest.mark.parametrize(
    "bad",
    [
        {"price": -5},
        {"district": "Atlantis"},
        {"id": "1234"},
        {"features": ["jacuzzi_on_the_moon"]},
        {"bedrooms": -1},
    ],
)
def test_invalid_listing_rejected(bad):
    with pytest.raises(ValidationError):
        make(**bad)
