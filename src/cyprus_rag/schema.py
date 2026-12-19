"""The Listing 'toy card': every property in the system has exactly these fields."""

from datetime import date
from enum import Enum

from pydantic import BaseModel, Field


class PropertyType(str, Enum):
    APARTMENT = "apartment"
    HOUSE = "house"
    VILLA = "villa"
    TOWNHOUSE = "townhouse"
    STUDIO = "studio"
    PENTHOUSE = "penthouse"


class District(str, Enum):
    NICOSIA = "Nicosia"
    LIMASSOL = "Limassol"
    LARNACA = "Larnaca"
    PAPHOS = "Paphos"
    FAMAGUSTA = "Famagusta"


class Feature(str, Enum):
    POOL = "pool"
    GARDEN = "garden"
    SEA_VIEW = "sea_view"
    PARKING = "parking"
    BALCONY = "balcony"
    AIR_CONDITIONING = "air_conditioning"
    FURNISHED = "furnished"
    NEAR_BEACH = "near_beach"
    NEAR_MARINA = "near_marina"


class Language(str, Enum):
    EN = "en"
    EL = "el"
    MIXED = "mixed"


class Listing(BaseModel):
    id: str = Field(pattern=r"^listing_\d+$", examples=["listing_1234"])
    title: str = Field(min_length=3)
    description: str = Field(min_length=10)  # free text, English, Greek or mixed
    description_language: Language = Language.EN
    type: PropertyType
    district: District
    area: str = Field(min_length=2)  # e.g. "Germasogeia", "Kato Paphos"
    price: int = Field(gt=0, lt=50_000_000)  # euros
    bedrooms: int = Field(ge=0, le=20)  # 0 = studio
    bathrooms: int = Field(ge=1, le=20)
    size_m2: int = Field(gt=0, lt=5000)
    features: list[Feature] = Field(default_factory=list)
    listing_date: date


class Vibe(str, Enum):
    """Semantic qualities a description may express. Hidden ground truth for evals."""

    QUIET = "quiet"
    FAMILY_FRIENDLY = "family_friendly"
    MODERN = "modern"
    LUXURY = "luxury"
    COZY = "cozy"


class Truth(BaseModel):
    """Hidden facts about how a listing was generated. Never shown to the assistant.

    `features` on the Listing is the structured truth; `mentioned_features` is what the
    description text actually says (some true features are deliberately left out).
    """

    mentioned_features: list[Feature]
    vibes: list[Vibe]
    style: str


class DatasetRow(BaseModel):
    listing: Listing
    truth: Truth
