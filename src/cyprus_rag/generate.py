"""Synthetic listing generator.

Structured fields come from seeded randomness around approximate price levels.
Descriptions are built from templates in six styles (no API key needed).
Run:  uv run python -m cyprus_rag.generate --n 2000 --seed 42
"""

import argparse
import json
import random
from datetime import date, timedelta
from pathlib import Path

from .schema import DatasetRow, District, Feature, Language, Listing, PropertyType, Truth, Vibe

D, T, F, V = District, PropertyType, Feature, Vibe

# Approximate, rounded asking prices in EUR per m2 by district (illustrative, based on
# public market reports; not exact statistics). Synthetic data only.
PPM2 = {D.LIMASSOL: 3600, D.PAPHOS: 2600, D.LARNACA: 2400, D.NICOSIA: 2100, D.FAMAGUSTA: 2700}

# area -> (coastal, near a marina, price multiplier)
AREAS = {
    D.LIMASSOL: {
        "Germasogeia": (True, False, 1.15), "Limassol Marina": (True, True, 1.6),
        "Agios Tychonas": (True, False, 1.2), "Old Town": (True, False, 0.95),
        "Mesa Geitonia": (False, False, 0.8), "Kato Polemidia": (False, False, 0.75),
    },
    D.PAPHOS: {
        "Kato Paphos": (True, True, 1.1), "Peyia": (True, False, 1.0),
        "Chloraka": (True, False, 0.9), "Geroskipou": (True, False, 0.95),
        "Emba": (False, False, 0.85), "Tala": (False, False, 0.9),
    },
    D.LARNACA: {
        "Finikoudes": (True, True, 1.2), "Mackenzie": (True, False, 1.0),
        "Oroklini": (True, False, 0.9), "Pyla": (True, False, 0.85),
        "Aradippou": (False, False, 0.75), "Livadia": (False, False, 0.7),
    },
    D.NICOSIA: {
        "Strovolos": (False, False, 1.0), "Engomi": (False, False, 1.1),
        "Aglantzia": (False, False, 0.95), "Lakatamia": (False, False, 0.85),
        "Latsia": (False, False, 0.8), "Kaimakli": (False, False, 0.75),
    },
    D.FAMAGUSTA: {
        "Ayia Napa": (True, True, 1.2), "Protaras": (True, False, 1.1),
        "Paralimni": (False, False, 0.85), "Deryneia": (False, False, 0.75),
        "Sotira": (False, False, 0.8),
    },
}

TYPE_WEIGHTS = {T.APARTMENT: 38, T.HOUSE: 12, T.VILLA: 18, T.TOWNHOUSE: 12, T.STUDIO: 8, T.PENTHOUSE: 12}
TYPE_PPM2_MULT = {T.APARTMENT: 1.0, T.STUDIO: 1.05, T.PENTHOUSE: 1.25, T.TOWNHOUSE: 0.95, T.HOUSE: 0.9, T.VILLA: 1.1}
BEDROOMS = {T.STUDIO: [0], T.APARTMENT: [1, 2, 3], T.PENTHOUSE: [2, 3, 4], T.TOWNHOUSE: [2, 3, 4],
            T.HOUSE: [2, 3, 4, 5], T.VILLA: [3, 4, 5, 6]}
BASE_SIZE = {T.STUDIO: (28, 0), T.APARTMENT: (40, 25), T.PENTHOUSE: (70, 30),
             T.TOWNHOUSE: (60, 30), T.HOUSE: (60, 32), T.VILLA: (90, 40)}  # (base, per bedroom)

# Probability of each feature by property type (location features handled separately).
FEATURE_P = {
    F.POOL: {T.VILLA: .7, T.HOUSE: .3, T.TOWNHOUSE: .25, T.APARTMENT: .2, T.PENTHOUSE: .3, T.STUDIO: .05},
    F.GARDEN: {T.VILLA: .8, T.HOUSE: .7, T.TOWNHOUSE: .6, T.APARTMENT: .12, T.PENTHOUSE: 0, T.STUDIO: 0},
    F.BALCONY: {T.VILLA: .3, T.HOUSE: .3, T.TOWNHOUSE: .4, T.APARTMENT: .8, T.PENTHOUSE: 1, T.STUDIO: .6},
}
PRICE_BUMP = {F.POOL: .06, F.SEA_VIEW: .08, F.GARDEN: .03, F.NEAR_BEACH: .04, F.NEAR_MARINA: .05}

# ---------- text building blocks ----------
TYPE_EN = {T.APARTMENT: "apartment", T.HOUSE: "house", T.VILLA: "villa", T.TOWNHOUSE: "townhouse",
           T.STUDIO: "studio", T.PENTHOUSE: "penthouse"}
TYPE_EL = {T.APARTMENT: "Διαμέρισμα", T.HOUSE: "Μονοκατοικία", T.VILLA: "Βίλα", T.TOWNHOUSE: "Μεζονέτα",
           T.STUDIO: "Γκαρσονιέρα", T.PENTHOUSE: "Ρετιρέ"}
DISTRICT_EL = {D.NICOSIA: "Λευκωσία", D.LIMASSOL: "Λεμεσός", D.LARNACA: "Λάρνακα", D.PAPHOS: "Πάφος",
               D.FAMAGUSTA: "Αμμόχωστος"}
FEATURE_EN = {F.POOL: "swimming pool", F.GARDEN: "private garden", F.SEA_VIEW: "sea views",
              F.PARKING: "covered parking", F.BALCONY: "balcony", F.AIR_CONDITIONING: "air conditioning",
              F.FURNISHED: "furnished"}
FEATURE_EL = {F.POOL: "πισίνα", F.GARDEN: "κήπο", F.SEA_VIEW: "θέα στη θάλασσα", F.PARKING: "χώρο στάθμευσης",
              F.BALCONY: "μπαλκόνι", F.AIR_CONDITIONING: "κλιματισμό", F.FURNISHED: "επιπλωμένο"}
FEATURE_MIXED = {F.POOL: "pool", F.GARDEN: "garden", F.SEA_VIEW: "sea view", F.PARKING: "parking",
                 F.BALCONY: "balcony", F.AIR_CONDITIONING: "A/C", F.FURNISHED: "furnished"}
FEATURE_SHORT = {F.POOL: "pool", F.GARDEN: "garden", F.SEA_VIEW: "sea vw", F.PARKING: "prkng",
                 F.BALCONY: "balc", F.AIR_CONDITIONING: "a/c", F.FURNISHED: "furn"}
LOC_EN = {F.NEAR_BEACH: "a short walk from the beach", F.NEAR_MARINA: "close to the marina"}
LOC_EL = {F.NEAR_BEACH: "Κοντά στην παραλία", F.NEAR_MARINA: "Κοντά στη μαρίνα"}
LOCATION = (F.NEAR_BEACH, F.NEAR_MARINA)

VIBE_EN = {
    V.QUIET: ["Set on a quiet residential street.", "A peaceful, calm neighbourhood.", "Very quiet location."],
    V.FAMILY_FRIENDLY: ["Ideal for families, close to schools.", "A great family home.", "Family-friendly area with parks nearby."],
    V.MODERN: ["Modern finishes throughout.", "Newly built with contemporary design.", "Recently renovated to a high standard."],
    V.LUXURY: ["A luxury property with high-end finishes.", "Premium quality and elegant design.", "Exclusive, upmarket living."],
    V.COZY: ["A cozy and charming home.", "Warm, welcoming and full of character.", "Comfortable and inviting."],
}
VIBE_EL = {
    V.QUIET: ["Σε ήσυχη γειτονιά.", "Πολύ ήσυχη περιοχή."],
    V.FAMILY_FRIENDLY: ["Ιδανικό για οικογένειες.", "Κοντά σε σχολεία."],
    V.MODERN: ["Σύγχρονη κατασκευή.", "Πρόσφατα ανακαινισμένο."],
    V.LUXURY: ["Πολυτελές ακίνητο.", "Υψηλής ποιότητας υλικά."],
    V.COZY: ["Φιλόξενο και ζεστό σπίτι.", "Με πολύ χαρακτήρα."],
}
VIBE_ADJ = {V.QUIET: "peaceful", V.FAMILY_FRIENDLY: "spacious", V.MODERN: "modern", V.LUXURY: "luxurious", V.COZY: "charming"}
STYLES = {"short": 20, "long": 25, "agent": 20, "messy": 15, "greek": 12, "mixed": 8}


def add_typos(rng: random.Random, text: str, p: float = 0.1) -> str:
    out = []
    for tok in text.split(" "):
        if len(tok) >= 5 and tok.isascii() and tok.isalpha() and rng.random() < p:
            i = rng.randrange(1, len(tok) - 1)
            tok = rng.choice([tok[:i] + tok[i + 1] + tok[i] + tok[i + 2:], tok[:i] + tok[i + 1:], tok[:i] + tok[i] + tok[i:]])
        out.append(tok)
    return " ".join(out)


def bed_label(bed: int) -> str:
    return "studio" if bed == 0 else f"{bed}-bedroom"


def describe(rng, *, type_, district, area, bed, bath, size, price, mentioned, vibes, style):
    """Return (title, description, language)."""
    feats = [f for f in mentioned if f not in LOCATION]
    locs = [f for f in mentioned if f in LOCATION]
    t_en, d_en = TYPE_EN[type_], district.value
    vibes_en = " ".join(rng.choice(VIBE_EN[v]) for v in vibes)
    feat_en = ", ".join(FEATURE_EN[f] for f in feats)
    loc_en = " and ".join(LOC_EN[f] for f in locs)
    title = f"{bed_label(bed).capitalize()} {t_en} in {area}" if bed else f"Studio in {area}"
    if F.SEA_VIEW in mentioned:
        title = "Sea view " + title[0].lower() + title[1:]

    if style == "short":
        text = f"{t_en.capitalize()} in {area}, {d_en}. {bed} bed, {bath} bath, {size} m2."
        if feat_en:
            text += f" {feat_en.capitalize()}."
        return title, text + f" Asking €{price:,}.", Language.EN

    if style == "long":
        adj = VIBE_ADJ[vibes[0]] if vibes else rng.choice(["well-kept", "bright", "comfortable"])
        parts = [f"Welcome to this {adj} {t_en} in the {area} area of {d_en}.",
                 f"It offers {bed} bedroom{'s' if bed != 1 else ''}, {bath} bathroom{'s' if bath != 1 else ''} "
                 f"and {size} m² of living space.", vibes_en]
        if loc_en:
            parts.append(f"The property is {loc_en}.")
        if feat_en:
            parts.append(f"Features: {feat_en}.")
        parts.append(rng.choice([f"Priced at €{price:,}.", "Viewings by appointment.", "Title deeds available."]))
        return title, " ".join(p for p in parts if p), Language.EN

    if style == "agent":
        parts = [f"★ STUNNING {t_en.upper()} ★ {area.upper()}!", f"{bed}BR/{bath}BA, {size}sqm.", vibes_en,
                 (loc_en.capitalize() + ".") if loc_en else "", (feat_en.upper() + "!") if feat_en else "",
                 rng.choice(["Don't miss out, call now!", "Won't last long!", "Serious buyers only."]),
                 f"Offers over €{price:,}."]
        return title, " ".join(p for p in parts if p), Language.EN

    if style == "messy":
        short = ", ".join(FEATURE_SHORT[f] for f in feats)
        text = f"{bed}bd {t_en} {area} {d_en} {size}sqm {short} {'near beach' if F.NEAR_BEACH in locs else ''} " \
               f"{vibes_en} {price // 1000}k neg".lower()
        return title.lower(), add_typos(rng, " ".join(text.split()), 0.12), Language.EN

    if style == "greek":
        parts = [f"{TYPE_EL[type_]} στην περιοχή {area}, {DISTRICT_EL[district]}.",
                 f"Υπνοδωμάτια: {bed}, μπάνια: {bath}, {size} τ.μ.",
                 " ".join(rng.choice(VIBE_EL[v]) for v in vibes),
                 (" και ".join(LOC_EL[f] for f in locs) + ".") if locs else "",
                 ("Διαθέτει: " + ", ".join(FEATURE_EL[f] for f in feats) + ".") if feats else "",
                 f"Τιμή €{price:,}."]
        return f"{TYPE_EL[type_]} στην {area}", " ".join(p for p in parts if p), Language.EL

    # mixed Greek / English
    parts = [f"Πολύ ωραίο {t_en} στην {area}, {d_en}.", f"{bed} bedrooms, {size} τ.μ.",
             ("Έχει " + ", ".join(FEATURE_MIXED[f] for f in feats) + ".") if feats else "",
             "Κοντά στη θάλασσα." if F.NEAR_BEACH in locs else "", vibes_en, f"Τιμή €{price:,}."]
    return title, " ".join(p for p in parts if p), Language.MIXED


def generate_one(rng: random.Random, idx: int) -> DatasetRow:
    type_ = rng.choices(list(TYPE_WEIGHTS), weights=list(TYPE_WEIGHTS.values()))[0]
    district = rng.choice(list(AREAS))
    area = rng.choice(list(AREAS[district]))
    coastal, marina, area_mult = AREAS[district][area]
    bed = rng.choice(BEDROOMS[type_])
    bath = max(1, min(bed, rng.choice([bed - 1, bed, bed, bed + 1]) or 1)) if bed else 1
    base, per_bed = BASE_SIZE[type_]
    size = round((base + per_bed * bed) * rng.uniform(0.85, 1.2))

    feats = [f for f in (F.POOL, F.GARDEN, F.BALCONY) if rng.random() < FEATURE_P[f][type_]]
    if rng.random() < .8: feats.append(F.PARKING)
    if rng.random() < .75: feats.append(F.AIR_CONDITIONING)
    if rng.random() < .3: feats.append(F.FURNISHED)
    if rng.random() < (.45 if coastal else .05): feats.append(F.SEA_VIEW)
    if coastal and rng.random() < .7: feats.append(F.NEAR_BEACH)
    if marina and rng.random() < .8: feats.append(F.NEAR_MARINA)

    price = size * PPM2[district] * TYPE_PPM2_MULT[type_] * area_mult * rng.lognormvariate(0, 0.15)
    price *= 1 + sum(PRICE_BUMP.get(f, 0) for f in feats)
    price = max(40_000, round(price / 5000) * 5000)

    luxury_p = .5 if type_ in (T.VILLA, T.PENTHOUSE) else .1
    vibes = [v for v, p in {V.QUIET: .25, V.FAMILY_FRIENDLY: .2, V.MODERN: .3, V.LUXURY: luxury_p, V.COZY: .15}.items()
             if rng.random() < p]
    style = rng.choices(list(STYLES), weights=list(STYLES.values()))[0]
    p_mention = .7 if style == "messy" else .85
    mentioned = [f for f in feats if rng.random() < p_mention]

    title, description, lang = describe(rng, type_=type_, district=district, area=area, bed=bed, bath=bath,
                                        size=size, price=price, mentioned=mentioned, vibes=vibes, style=style)
    listing = Listing(
        id=f"listing_{idx}", title=title, description=description, description_language=lang, type=type_,
        district=district, area=area, price=price, bedrooms=bed, bathrooms=bath, size_m2=size, features=feats,
        listing_date=date(2025, 6, 1) + timedelta(days=rng.randrange(0, 560)),
    )
    return DatasetRow(listing=listing, truth=Truth(mentioned_features=mentioned, vibes=vibes, style=style))


def generate(n: int, seed: int) -> list[DatasetRow]:
    rng = random.Random(seed)
    return [generate_one(rng, i) for i in range(1, n + 1)]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default="data/listings.jsonl")
    args = ap.parse_args()
    rows = generate(args.n, args.seed)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(r.model_dump_json() + "\n")
    print(f"wrote {len(rows)} listings to {out}")


if __name__ == "__main__":
    main()
