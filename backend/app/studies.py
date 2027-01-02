"""Parcours du candidat : niveau, résultats qui comptent et accès au cycle ingénieur.

- bac : moyenne et notes par matière ;
- prépa : filière et rang au concours ; licence : moyennes et rangs de 1re et 2e année ;
- après une prépa, une licence ou un master, le bac ne compte que par sa moyenne.
"""

import re
from datetime import datetime, timezone
from typing import NamedTuple, Optional

from .services import normalize


# ── Niveau d'études ─────────────────────────────────────────────────────────

def study_level(profile) -> Optional[int]:
    """Années validées après le bac (0 = bachelier), ``None`` si non précisé."""
    text = normalize(getattr(profile, "academic_level", None) or "")
    first_year = re.search(r"\b(?:1|1ere|1re|premiere)\b", text)
    second_year = re.search(r"\b(?:2|2eme|2e|deuxieme)\b", text)
    level = None
    if match := re.search(r"\bbac\s*\+\s*(\d)", text):
        level = int(match[1])
    elif re.search(r"\b(?:master\w*|mastere|mba|ingenieur\w*|doctorat)\b", text):
        level = 4 if first_year else 5
    elif match := re.search(r"\bl([123])\b", text):
        # L1 et L2 sont en cours de licence : pas encore d'accès au 2e cycle.
        level = {"1": 0, "2": 1, "3": 3}[match[1]]
    elif re.search(r"\b(?:licence|license|bachelor)\b", text):
        level = 0 if first_year else 1 if second_year else 3
    elif re.search(r"\b(?:prepa\w*|bts|dut)\b", text):
        level = 1 if first_year else 2
    elif re.search(r"\b(?:bac\w*|terminale|lycee\w*|high school)\b", text):
        level = 0
    bac_year = getattr(profile, "bac_year", None)
    if level is not None and bac_year:
        # Un bac récent est incompatible avec plusieurs années déjà validées.
        level = min(level, max(0, datetime.now(timezone.utc).year - bac_year))
    return level


# ── Parcours validé après le bac ────────────────────────────────────────────

BAC_AVERAGE = "moyenne du bac"
CONCOURS_AVERAGE = "moyenne au concours"
LICENCE_AVERAGE = "moyenne de licence"
MASTER_AVERAGE = "moyenne de master"
LICENCE_YEARS = ("1re année", "2e année", "3e année")


class Results(NamedTuple):
    """Notes qui décrivent le candidat : son parcours validé, sinon son bac."""
    studies: str  # « prépa MP », « Licence en informatique » ; vide pour un bachelier.
    label: str
    average: Optional[float]
    grades: dict  # Par matière (bac, master) ou par année (licence).
    ranks: dict = {}


def studies_field(profile) -> str:
    """Champ de la moyenne du parcours validé, vide si le bac reste le dernier diplôme."""
    if (study_level(profile) or 0) < 2:
        return ""
    text = normalize(getattr(profile, "academic_level", None) or "")
    if re.search(r"\b(?:master\w*|mastere|mba|ingenieur\w*|doctorat)\b", text):
        # Sans information sur le master, la licence reste le dernier parcours connu.
        known = any(getattr(profile, field, None) for field in ("master_name", "master_average", "master_subject_grades"))
        return "master_average" if known else "degree_average"
    if re.search(r"\b(?:prepa\w*|bts|dut)\b", text):
        return "concours_average"
    return "degree_average"


def academic_results(profile) -> Results:
    """Après une prépa, une licence ou un master, les notes par matière du bac ne comptent plus."""
    field = studies_field(profile)
    if not field:
        return Results("", BAC_AVERAGE, getattr(profile, "bac_average", None), getattr(profile, "subject_grades", None) or {})
    average = getattr(profile, field, None)
    if field == "concours_average":
        track = (getattr(profile, "prepa_track", None) or "").strip()
        name = track if normalize(track).startswith("prepa") else f"prépa {track}".strip()
        rank = getattr(profile, "concours_rank", None)
        return Results(name, CONCOURS_AVERAGE, average, {}, {CONCOURS_AVERAGE: rank} if rank else {})
    if field == "master_average":
        name = getattr(profile, "master_name", None) or "master"
        return Results(name, MASTER_AVERAGE, average, getattr(profile, "master_subject_grades", None) or {})
    name = getattr(profile, "degree_name", None) or "licence"
    grades, ranks = (
        {label: value for year, label in enumerate(LICENCE_YEARS, start=1)
         if (value := getattr(profile, f"{field}_{year}", None)) is not None}
        for field in ("degree_average", "degree_rank")
    )
    return Results(name, LICENCE_AVERAGE, average, grades, ranks)


# Appréciation du rang : (rang maximum, français, anglais). Elle est indicative
# et ne change pas la recommandation : aucun rang minimum n'est publié.
RANK_APPRECIATIONS = {
    CONCOURS_AVERAGE: (
        (50, "excellent", "excellent"), (100, "très bien", "very good"), (200, "bien", "good"),
        (300, "assez bien", "fairly good"), (500, "moyen", "average"), (700, "passable", "passable"),
        (1000, "faible", "weak"),
        (float("inf"), "à évaluer selon les places et le concours", "depends on the places and the exam"),
    ),
    LICENCE_AVERAGE: (
        (10, "excellent", "excellent"), (20, "très bien", "very good"), (50, "bien", "good"),
        (100, "assez bien", "fairly good"), (150, "moyen", "average"), (200, "passable", "passable"),
        (300, "faible", "weak"),
    ),
}


def rank_appreciation(label: str, rank: int, english: bool = False) -> str:
    """Appréciation du rang d'une prépa ou d'une licence, vide si le tableau ne la donne pas."""
    for maximum, french, translated in RANK_APPRECIATIONS.get(label, ()):
        if rank <= maximum:
            return translated if english else french
    return ""


def rank_text(label: str, rank: int, english: bool = False) -> str:
    """« rang 40, bien »."""
    return ", ".join(filter(None, (f"{'rank' if english else 'rang'} {rank}", rank_appreciation(label, rank, english))))


def studies_summary(profile, english: bool = False) -> list[str]:
    """Parcours, rangs et moyennes pris en compte ; vide pour un bachelier."""
    studies, label, average, grades, ranks = academic_results(profile)
    if not studies:
        return []
    facts = [studies]
    if label == CONCOURS_AVERAGE:
        exam = "entrance exam" if english else "concours"
        rank = ranks.get(label)
        rank = f"{rank} ({rank_appreciation(label, rank, english)})" if rank else "missing" if english else "à renseigner"
        facts.append(f"{exam} rank {rank}" if english else f"rang au concours {rank}")
        if average is not None:
            facts.append(f"{f'{exam} average' if english else label} {average:g}/20")
    elif label == LICENCE_AVERAGE:
        # Les deux premières années comptent le plus ; la moyenne générale les remplace à défaut.
        for number, year in enumerate(LICENCE_YEARS[:2], start=1):
            results = [f"{grades[year]:g}/20"] if year in grades else []
            results += [f"({rank_text(label, ranks[year], english)})"] if year in ranks else []
            if results:
                facts.append(" ".join([f"year {number}" if english else year, *results]))
        if len(facts) == 1:
            if average is not None:
                facts.append(f"{'bachelor’s average' if english else label} {average:g}/20")
            facts.append("year 1 and 2 results missing" if english else "résultats de 1re et 2e année à renseigner")
    elif average is not None:
        facts.append(f"{'master’s average' if english else label} {average:g}/20")
    if (bac := getattr(profile, "bac_average", None)) is not None:
        facts.append(f"{'baccalaureate average' if english else BAC_AVERAGE} {bac:g}/20")
    return facts


def score_average(profile) -> Optional[float]:
    """Moyenne qui entre dans le score : 1re et 2e année pour une licence."""
    results = academic_results(profile)
    years = [results.grades[year] for year in LICENCE_YEARS[:2] if year in results.grades]
    return sum(years) / len(years) if years else results.average


# ── Parcours acceptés en cycle ingénieur ────────────────────────────────────

# Pages officielles IIT-036, IIT-038 et IIT-040. Génie Informatique et Génie Industriel
# (IIT-032, IIT-043) acceptent toute prépa. Aucun rang minimum n'est publié.
PREPA_ACCEPTED = ("MP", "PC", "PT")
PREPA_SPECIALTIES = ("civil", "mecanique", "procedes")
# Licences citées par ces pages ; celles du Génie Civil existent mais ne sont pas publiées.
LICENCES_ACCEPTED = {
    "informatique": (
        r"informati|logiciel|reseaux|systemes? (?:d.information|automatise|embarque|mobile|portable)|internet des objets|\biot\b|"
        r"sciences? (?:de l.|et technologies de l.)information|technologies? de l.information|multimedia|\bweb\b|mathemati|"
        r"electroni|electrotechni|automatisation|intelligence d.affaires|big data|analyse de donnees"
    ),
    "mecanique": (
        r"maintenance industrielle|electromecani|mecani|mecatroni|production integree|plastique|construction metallique|"
        r"structures metalliques|materiaux|energi|entretien automobile"
    ),
    "procedes": r"procedes|chimi",
    "civil": r"\bcivil",
}


class Admission(NamedTuple):
    accepted: bool  # Faux : parcours non cité, à confirmer ; jamais un refus.
    continues: bool  # Le cycle ingénieur prolonge le diplôme du candidat.
    reason: tuple  # (français, anglais)


def engineering_admission(specialty: Optional[str], profile) -> Optional[Admission]:
    """Avis des pages officielles sur le parcours, ``None`` si rien n'est à signaler."""
    results = academic_results(profile)
    if results.label == CONCOURS_AVERAGE:
        track = (getattr(profile, "prepa_track", None) or "").strip().upper()
        if specialty not in PREPA_SPECIALTIES or not track or normalize(track).startswith("prepa"):
            return None
        if track in PREPA_ACCEPTED:
            return Admission(True, False, (f"filière {track} acceptée", f"{track} track accepted"))
        listed = ", ".join(PREPA_ACCEPTED)
        return Admission(False, False, (
            f"filière {track} non citée ({listed}) : à confirmer avec l’établissement",
            f"{track} track not listed ({listed}): to be confirmed with the institution",
        ))
    degree = " ".join(filter(None, (getattr(profile, "degree_name", None), getattr(profile, "master_name", None))))
    if not results.studies or not degree or specialty not in LICENCES_ACCEPTED:
        return None
    if re.search(LICENCES_ACCEPTED[specialty], re.sub(r"[’`]", "'", normalize(degree))):
        return Admission(True, True, (
            f"dans la continuité de votre parcours ({results.studies})",
            f"builds on your previous studies ({results.studies})",
        ))
    return Admission(False, False, (
        "spécialité de votre diplôme à confirmer avec l’établissement",
        "the field of your degree must be confirmed with the institution",
    ))
