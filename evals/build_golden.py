"""Build evals/golden.jsonl: the questions, their rules and the correct listing ids.

Questions marked source="user" were written by the project owner in their own words (kept exactly,
typos included). The rest were written by Claude, who also wrote the listing templates and the
assistant's prompts, so treat scores on those as optimistic.

"unverifiable" lists wishes the listings do not record. A good answer shows what matches the rest
and says these cannot be confirmed.

Run:  uv run python evals/build_golden.py
"""

import hashlib
import json
from collections import Counter
from pathlib import Path

from cyprus_rag.golden import Rule, load_dataset

OUT = Path("evals/golden.jsonl")
QUESTIONS: list[dict] = []


def q(category, question, *, lang="en", source="claude", unverifiable=(), ask=False,
      d=None, t=None, lo=None, hi=None, bmin=None, bmax=None, f=(), no=(), **rule):
    filters = dict(district=d, type=t, min_price=lo, max_price=hi, min_bedrooms=bmin,
                   max_bedrooms=bmax, features=list(f), exclude_features=list(no))
    QUESTIONS.append(dict(category=category, language=lang, source=source, question=question,
                          rule=Rule(filters=filters, **rule), unverifiable=list(unverifiable),
                          expect_clarification=ask))


HOUSES = ["house", "villa"]

# ---- the owner's own questions ----
q("multi", "ήσυχο σπίτι με κήπο σε χωριό κοντά στη θάλασσα, μονοκατοικία, χωρίς σκαλιά", lang="el", source="user",
  any_types=HOUSES, f=["garden", "near_beach"], vibes=["quiet"], unverifiable=["no stairs", "in a village"])
q("multi", "μονοκατοικία 4 υπνοδωμάτια με αυλή κοντά σε σχολείο και παιδική χαρά", lang="el", source="user",
  any_types=HOUSES, bmin=4, f=["garden"], vibes=["family_friendly"], unverifiable=["playground"])
q("no_answer", "diamerisma pros polisi kolonaki 2 ypnodomatia anakainismeno", lang="greeklish", source="user",
  t="apartment", bmin=2, impossible=True)
q("typos", "apartmnet 2 bedrom near bus station cheep with elevater first flor", source="user",
  t="apartment", bmin=2, ask=True, unverifiable=["bus station", "lift", "first floor"])
q("multi", "apartment, not basement, not ground floor, not next to bars, not on a busy road", source="user",
  t="apartment", unverifiable=["not basement", "not ground floor", "no bars nearby", "quiet road"])
q("no_answer", "beachfront villa in Mykonos with pool for under €100,000", source="user",
  t="villa", hi=100000, f=["pool"], impossible=True)
q("semantic", "apartment with a home office, fibre internet, quiet street, near cafés", source="user",
  t="apartment", vibes=["quiet"], unverifiable=["home office", "fibre internet", "cafés"])
q("greek", "σπίτι που δέχεται σκύλο και γάτα, με μπαλκόνι ή κήπο", lang="el", source="user",
  any_features=["balcony", "garden"], unverifiable=["pets allowed"])

# ---- easy filters ----
q("filters", "house in Paphos under 300000", d="Paphos", t="house", hi=300000)
q("filters", "apartment in Limassol with 2 bedrooms", d="Limassol", t="apartment", bmin=2, bmax=2)
q("filters", "villas in Famagusta with a pool", d="Famagusta", t="villa", f=["pool"])
q("filters", "studio in Larnaca up to 150k", d="Larnaca", t="studio", hi=150000)
q("filters", "penthouse in Nicosia", d="Nicosia", t="penthouse")
q("filters", "townhouse in Limassol with parking", d="Limassol", t="townhouse", f=["parking"])
q("filters", "anything in Paphos with sea view under 250k", d="Paphos", hi=250000, f=["sea_view"])
q("filters", "3 bedroom apartment in Larnaca", d="Larnaca", t="apartment", bmin=3)
q("filters", "furnished flat in Nicosia", d="Nicosia", t="apartment", f=["furnished"])
q("filters", "house with garden and parking in Nicosia", d="Nicosia", t="house", f=["garden", "parking"])
q("filters", "what do you have between 200k and 250k in Limassol", d="Limassol", lo=200000, hi=250000)
q("filters", "villa over 800,000 euros", t="villa", lo=800000)
q("filters", "apartments in Chloraka", t="apartment", area="Chloraka")
q("filters", "property in Germasogeia with air conditioning", area="Germasogeia", f=["air_conditioning"])
q("filters", "4 bed villa in Peyia", t="villa", bmin=4, area="Peyia")
q("filters", "flats near Limassol marina", d="Limassol", t="apartment", f=["near_marina"])
q("filters", "house in Strovolos below 400k", t="house", hi=400000, area="Strovolos")

# ---- described by meaning, not by the column names ----
q("semantic", "somewhere peaceful to retire", vibes=["quiet"])
q("semantic", "a good place to raise children", vibes=["family_friendly"])
q("semantic", "I want something high end and elegant", vibes=["luxury"])
q("semantic", "a snug little home with character", vibes=["cozy"])
q("semantic", "a sleek contemporary flat", t="apartment", vibes=["modern"])
q("semantic", "somewhere I can swim without leaving home", f=["pool"])
q("semantic", "I want to walk to the sand in the morning", f=["near_beach"])
q("semantic", "waking up looking at the sea", f=["sea_view"])
q("semantic", "somewhere to leave my two cars", f=["parking"])
q("semantic", "a place to grow tomatoes", f=["garden"])
q("semantic", "ready to move in with just a suitcase", f=["furnished"])
q("semantic", "somewhere outside to have my morning coffee", any_features=["balcony", "garden"])
q("semantic", "calm neighbourhood house for a young family", any_types=HOUSES, vibes=["quiet", "family_friendly"])
q("semantic", "a romantic little place by the water", vibes=["cozy"], f=["near_beach"])
q("semantic", "I have a boat and want to live close to it", f=["near_marina"])
q("semantic", "something stylish for a professional who likes new designs", t="apartment", vibes=["modern"])
q("semantic", "a prestigious home to impress guests", any_types=HOUSES, vibes=["luxury"])
q("semantic", "somewhere that stays cool in August", f=["air_conditioning"])

# ---- Greek and Greeklish ----
q("greek", "διαμέρισμα στη Λεμεσό μέχρι 200.000", lang="el", d="Limassol", t="apartment", hi=200000)
q("greek", "βίλα με πισίνα στην Πάφο", lang="el", d="Paphos", t="villa", f=["pool"])
q("greek", "σπίτι στη Λευκωσία με τρία υπνοδωμάτια", lang="el", d="Nicosia", t="house", bmin=3)
q("greek", "στούντιο στη Λάρνακα", lang="el", d="Larnaca", t="studio")
q("greek", "ρετιρέ με θέα θάλασσα", lang="el", t="penthouse", f=["sea_view"])
q("greek", "διαμέρισμα κοντά στην παραλία στην Αμμόχωστο", lang="el", d="Famagusta", t="apartment", f=["near_beach"])
q("greek", "ήσυχο διαμέρισμα για συνταξιούχους", lang="el", t="apartment", vibes=["quiet"])
q("greek", "οικογενειακό σπίτι με αυλή στη Λεμεσό", lang="el", d="Limassol", t="house", f=["garden"], vibes=["family_friendly"])
q("greek", "μοντέρνο διαμέρισμα με μπαλκόνι και πάρκινγκ", lang="el", t="apartment", f=["balcony", "parking"], vibes=["modern"])
q("greek", "πολυτελής βίλα με θέα", lang="el", t="villa", f=["sea_view"], vibes=["luxury"])
q("greek", "σπίτι χωρίς πισίνα στην Πάφο μέχρι 400 χιλιάδες", lang="el", d="Paphos", t="house", hi=400000, no=["pool"])
q("greek", "κάτι ζεστό και όμορφο με τζάκι", lang="el", vibes=["cozy"], unverifiable=["fireplace"])
q("greek", "επιπλωμένο διαμέρισμα κοντά στη μαρίνα", lang="el", t="apartment", f=["furnished", "near_marina"])
q("greek", "spiti me kipo sti larnaka mexri 300000", lang="greeklish", d="Larnaca", t="house", hi=300000, f=["garden"])
q("greek", "thelw diamerisma sti lemeso me 2 ypnodwmatia", lang="greeklish", d="Limassol", t="apartment", bmin=2, bmax=2)
q("greek", "vila me pisina konta sti thalassa", lang="greeklish", t="villa", f=["pool", "near_beach"])
q("greek", "isixo spiti stin pafo", lang="greeklish", d="Paphos", t="house", vibes=["quiet"])

# ---- typos and fast typing ----
q("typos", "vila with pol in Limasol", d="Limassol", t="villa", f=["pool"])
q("typos", "appartment in Larnka with parkin", d="Larnaca", t="apartment", f=["parking"])
q("typos", "3 bedrom hous in Pafos under 350k", d="Paphos", t="house", bmin=3, hi=350000)
q("typos", "studoi near the beech", t="studio", f=["near_beach"])
q("typos", "penthous with see veiw", t="penthouse", f=["sea_view"])
q("typos", "famly home with gardn in Nicosa", d="Nicosia", t="house", f=["garden"], vibes=["family_friendly"])
q("typos", "modren aprtment in Limmasol", d="Limassol", t="apartment", vibes=["modern"])
q("typos", "townhose wth balkony", t="townhouse", f=["balcony"])
q("typos", "quite villa plz, no neighbors noise", t="villa", vibes=["quiet"])
q("typos", "flat ayia napa max 180000", t="apartment", hi=180000, area="Ayia Napa")
q("typos", "furnishd 1 bed flat larnaca", d="Larnaca", t="apartment", bmin=1, bmax=1, f=["furnished"])
q("typos", "luxry apartmnt marina limassol", d="Limassol", t="apartment", f=["near_marina"], vibes=["luxury"])
q("typos", "i ned a house wit a pool n garden protaras", t="house", f=["pool", "garden"], area="Protaras")

# ---- several rules at once ----
q("no_answer", "3-bed near Limassol marina under 400k with a garden", d="Limassol", bmin=3, hi=400000, f=["near_marina", "garden"])
q("multi", "quiet villa in Paphos with a pool under 700k", d="Paphos", t="villa", hi=700000, f=["pool"], vibes=["quiet"])
q("multi", "modern 2 bed apartment in Larnaca with balcony and parking under 250k", d="Larnaca", t="apartment", bmin=2, bmax=2, hi=250000, f=["balcony", "parking"], vibes=["modern"])
q("multi", "family house with 4 bedrooms, garden and parking, max 500k", t="house", bmin=4, hi=500000, f=["garden", "parking"], vibes=["family_friendly"])
q("multi", "villa without a pool in Larnaca", d="Larnaca", t="villa", no=["pool"])
q("multi", "apartment in Famagusta, not furnished, sea view, under 300k", d="Famagusta", t="apartment", hi=300000, f=["sea_view"], no=["furnished"])
q("multi", "house or villa in Limassol with sea view, at least 3 bedrooms", d="Limassol", bmin=3, f=["sea_view"], any_types=HOUSES)
q("multi", "cosy townhouse with a garden under 350k", t="townhouse", hi=350000, f=["garden"], vibes=["cozy"])
q("multi", "luxury penthouse with sea view near the marina", t="penthouse", f=["sea_view", "near_marina"], vibes=["luxury"])
q("multi", "studio or 1 bed flat near the beach under 160k", bmax=1, hi=160000, f=["near_beach"], any_types=["studio", "apartment"])
q("multi", "apartment in Nicosia with parking and AC, up to 180000, for a student", d="Nicosia", t="apartment", hi=180000, f=["parking", "air_conditioning"])
q("multi", "3 bedroom house near the beach but not in Famagusta, with a garden", t="house", bmin=3, f=["near_beach", "garden"], unverifiable=["not in Famagusta"])

# ---- nothing can be correct ----
q("no_answer", "castle in Nicosia under 1000 euros", d="Nicosia", hi=1000)
q("no_answer", "apartment for rent in Limassol, 800 per month", d="Limassol", t="apartment", impossible=True)
q("no_answer", "house in Athens with a garden", t="house", f=["garden"], impossible=True)
q("no_answer", "villa in Limassol for 20,000", d="Limassol", t="villa", hi=20000)
q("no_answer", "ενοικίαση διαμερίσματος στη Λευκωσία", lang="el", d="Nicosia", t="apartment", impossible=True)
q("no_answer", "studio with 5 bedrooms", t="studio", bmin=5)
q("no_answer", "office space in Larnaca", d="Larnaca", impossible=True)
q("no_answer", "a plot of land in Paphos to build on", d="Paphos", impossible=True)
q("no_answer", "ski chalet in Troodos", impossible=True)
q("no_answer", "penthouse in Paphos under 40k", d="Paphos", t="penthouse", hi=40000)
q("no_answer", "διαμέρισμα στη Θεσσαλονίκη", lang="el", t="apartment", impossible=True)


# ---- a few more, to pass 100 with more Greek ----
q("greek", "διαμέρισμα με δύο υπνοδωμάτια στη Λάρνακα κάτω από 220.000", lang="el", d="Larnaca", t="apartment", bmin=2, bmax=2, hi=220000)
q("greek", "βίλα κοντά στη θάλασσα στην Αμμόχωστο με πισίνα", lang="el", d="Famagusta", t="villa", f=["pool", "near_beach"])
q("greek", "σπίτι με κλιματισμό και χώρο στάθμευσης στη Λεμεσό", lang="el", d="Limassol", t="house", f=["air_conditioning", "parking"])
q("greek", "ζεστό στούντιο για φοιτητή", lang="el", t="studio", vibes=["cozy"])
q("greek", "μεζονέτα στη Λευκωσία με κήπο", lang="el", d="Nicosia", t="townhouse", f=["garden"])
q("filters", "2 bed flat in Paralimni", t="apartment", bmin=2, bmax=2, area="Paralimni")
q("semantic", "somewhere my kids can splash about safely in our own yard", any_types=HOUSES, f=["pool", "garden"], vibes=["family_friendly"])
q("multi", "new-looking apartment in Limassol near the beach with a balcony, max 350k", d="Limassol", t="apartment", hi=350000, f=["near_beach", "balcony"], vibes=["modern"])


DEV_SHARE = 0.6
# Questions already used while building the assistant are not "unseen", so they cannot be held out.
ALREADY_USED = [Path("notebooks/05_hybrid_comparison.py"), Path("notebooks/06_query_parsing.py")]


def assign_splits(questions: list[dict]) -> None:
    """Set "split" on each question: about 60% dev in every category, the rest held out.

    The order inside a category comes from a hash of the question, so it is repeatable and
    nobody chooses which questions end up in which pile.
    """
    used = "".join(p.read_text(encoding="utf-8") for p in ALREADY_USED)
    for category in sorted({x["category"] for x in questions}):
        group = [x for x in questions if x["category"] == category]
        group.sort(key=lambda x: (f'"{x["question"]}"' not in used,  # used ones first, so dev
                                  hashlib.sha256(x["question"].encode()).hexdigest()))
        n_dev = round(len(group) * DEV_SHARE)
        for position, x in enumerate(group):
            x["split"] = "dev" if position < n_dev else "held_out"


def main() -> None:
    rows = load_dataset()
    assign_splits(QUESTIONS)
    lines, problems = [], []
    for number, item in enumerate(QUESTIONS, 1):
        rule = item.pop("rule")
        ids = rule.relevant_ids(rows)
        if (item["category"] == "no_answer") != (not ids):
            problems.append(f"{item['question']!r}: {len(ids)} correct listings, category {item['category']}")
        lines.append(json.dumps({"id": f"g{number:03}", **item,
                                 "rule": rule.model_dump(mode="json", exclude_defaults=True),
                                 "relevant_ids": ids}, ensure_ascii=False))
    if problems:
        raise SystemExit("fix these first:\n" + "\n".join(problems))
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(lines)} questions written to {OUT}")
    for split in ("dev", "held_out"):
        group = [x for x in QUESTIONS if x["split"] == split]
        print(f"{split}: {len(group)}")
        for key in ("category", "language", "source"):
            print(f"  {key}: {dict(sorted(Counter(x[key] for x in group).items()))}")


if __name__ == "__main__":
    main()
