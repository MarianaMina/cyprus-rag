"""Structured filters (the exact, SQL side of a question).

Numbers and yes/no facts are filtered by the database, never by the AI. In Step 9 an LLM
will fill this same model from a question; Pydantic then validates what it produced.
"""

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .schema import District, Feature, PropertyType


class Filters(BaseModel):
    # A misspelled key (e.g. "maxPrice") must fail loudly, not silently drop the price limit.
    # "required": the LLM must write every box (null or [] if unused), in order. With optional
    # boxes it skipped max_price whenever bedrooms came first in the question, and could not go back.
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra=lambda schema: schema.update(required=list(schema["properties"])),
    )

    district: District | None = None
    type: PropertyType | None = None
    types_any: list[PropertyType] = Field(default_factory=list)  # either/or: "house or villa"
    min_price: int | None = Field(default=None, ge=0)
    max_price: int | None = Field(default=None, ge=0)
    min_bedrooms: int | None = Field(default=None, ge=0)
    max_bedrooms: int | None = Field(default=None, ge=0)
    features: list[Feature] = Field(default_factory=list)  # the listing must have ALL of these
    exclude_features: list[Feature] = Field(default_factory=list)  # and NONE of these

    @model_validator(mode="after")
    def _ranges_make_sense(self):
        if self.min_price is not None and self.max_price is not None and self.min_price > self.max_price:
            raise ValueError("min_price is greater than max_price")
        if self.min_bedrooms is not None and self.max_bedrooms is not None and self.min_bedrooms > self.max_bedrooms:
            raise ValueError("min_bedrooms is greater than max_bedrooms")
        if set(self.features) & set(self.exclude_features):
            raise ValueError("a feature is both required and excluded")
        if self.type is not None and self.types_any:
            raise ValueError("use either type or types_any, not both")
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
        if self.types_any:
            conds.append("type = ANY(%(f_types_any)s::text[])"); params["f_types_any"] = [t.value for t in self.types_any]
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
        if self.exclude_features:
            # && means "the two lists share at least one item".
            # Each condition must start with its column name: keyword search prefixes "l." to it.
            conds.append("features && %(f_exclude)s::text[] IS FALSE")
            params["f_exclude"] = [f.value for f in self.exclude_features]
        return conds, params
