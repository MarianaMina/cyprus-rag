"""Structured filters (the exact, SQL side of a question).

Numbers and yes/no facts are filtered by the database, never by the AI. In Step 9 an LLM
will fill this same model from a question; Pydantic then validates what it produced.
"""

from pydantic import BaseModel, Field, model_validator

from .schema import District, Feature, PropertyType


class Filters(BaseModel):
    district: District | None = None
    type: PropertyType | None = None
    min_price: int | None = Field(default=None, ge=0)
    max_price: int | None = Field(default=None, ge=0)
    min_bedrooms: int | None = Field(default=None, ge=0)
    max_bedrooms: int | None = Field(default=None, ge=0)
    features: list[Feature] = Field(default_factory=list)  # the listing must have ALL of these

    @model_validator(mode="after")
    def _ranges_make_sense(self):
        if self.min_price is not None and self.max_price is not None and self.min_price > self.max_price:
            raise ValueError("min_price is greater than max_price")
        if self.min_bedrooms is not None and self.max_bedrooms is not None and self.min_bedrooms > self.max_bedrooms:
            raise ValueError("min_bedrooms is greater than max_bedrooms")
        return self

    def to_sql(self) -> tuple[str, dict]:
        """Return (WHERE clause or '', parameters). Values are always passed as parameters."""
        conds, params = self.conditions()
        return ("WHERE " + " AND ".join(conds)) if conds else "", params

    def conditions(self) -> tuple[list[str], dict]:
        """The individual SQL conditions, for queries that add their own (e.g. keyword search)."""
        conds, params = [], {}
        if self.district:
            conds.append("district = %(f_district)s"); params["f_district"] = self.district.value
        if self.type:
            conds.append("type = %(f_type)s"); params["f_type"] = self.type.value
        if self.min_price is not None:
            conds.append("price >= %(f_min_price)s"); params["f_min_price"] = self.min_price
        if self.max_price is not None:
            conds.append("price <= %(f_max_price)s"); params["f_max_price"] = self.max_price
        if self.min_bedrooms is not None:
            conds.append("bedrooms >= %(f_min_bed)s"); params["f_min_bed"] = self.min_bedrooms
        if self.max_bedrooms is not None:
            conds.append("bedrooms <= %(f_max_bed)s"); params["f_max_bed"] = self.max_bedrooms
        if self.features:
            conds.append("features @> %(f_features)s::text[]"); params["f_features"] = [f.value for f in self.features]
        return conds, params
