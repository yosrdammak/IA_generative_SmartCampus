"""Moteur de pré-analyse des équivalences académiques (SA-71).

Compare les matières suivies par un candidat dans son établissement d'origine
avec le référentiel officiel de la formation visée, puis propose pour chaque
matière du référentiel un statut indicatif :

* ``equivalent``      — contenu proche, volume suffisant, matière validée ;
* ``partiel``         — correspondance incomplète (volume, contenu ou note à vérifier) ;
* ``non_equivalent``  — aucune correspondance exploitable.

Le calcul est volontairement déterministe et explicable (chaque statut est
accompagné de ses raisons) : il prépare la décision, il ne la prend jamais.
La décision officielle reste humaine (SA-72).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Iterable, Optional

from .services import normalize

# --- Seuils (centralisés pour être ajustés par l'équipe pédagogique) --------
PASS_GRADE = 10.0  # Note minimale (sur 20) pour qu'une matière soit validée
CANDIDATE_MIN_SIMILARITY = 0.35  # En dessous, la matière source est ignorée
EQUIVALENT_SIMILARITY = 0.60
EQUIVALENT_COVERAGE = 0.80
PARTIAL_COVERAGE = 0.50
YEAR_VALIDATION_RATE = 0.80  # Part de l'année à couvrir pour proposer l'année suivante
UNKNOWN_COVERAGE_FACTOR = 0.8  # Pénalité de score quand le volume n'est pas comparable

STATUSES = ("equivalent", "partiel", "non_equivalent")
STATUS_LABELS = {
    "equivalent": "Équivalente",
    "partiel": "Partielle",
    "non_equivalent": "Non équivalente",
}

DISCLAIMER = (
    "Pré-analyse automatique indicative. Elle ne constitue pas une décision "
    "d'équivalence : seule la commission pédagogique habilitée statue."
)

# Mots sans valeur discriminante dans un intitulé de matière.
_STOPWORDS = set(
    """
    de du des la le les l d et en a au aux un une pour sur avec par dans
    the of and to in for an on with
    introduction initiation intro generale general cours module unite ue
    fondamentaux notion notions element elements principe principes
    i ii iii iv v vi
    """.split()
)

# Abréviations et équivalents (après normalisation + racinisation légère).
_SYNONYMS: dict[str, tuple[str, ...]] = {
    "algo": ("algorithmique",),
    "algorithme": ("algorithmique",),
    "algorithm": ("algorithmique",),
    "algorithmic": ("algorithmique",),
    "prog": ("programmation",),
    "programming": ("programmation",),
    "poo": ("programmation", "objet"),
    "oop": ("programmation", "objet"),
    "object": ("objet",),
    "oriente": (),
    "orientee": (),
    "oriented": (),
    "bdd": ("base", "donnee"),
    "bd": ("base", "donnee"),
    "sgbd": ("base", "donnee"),
    "database": ("base", "donnee"),
    "data": ("donnee",),
    "math": ("mathematique",),
    "maths": ("mathematique",),
    "mathematic": ("mathematique",),
    "proba": ("probabilite",),
    "probability": ("probabilite",),
    "stat": ("statistique",),
    "statistic": ("statistique",),
    "analysi": ("analyse",),
    "analysis": ("analyse",),
    "algebra": ("algebre",),
    "physic": ("physique",),
    "elec": ("electronique",),
    "electronic": ("electronique",),
    "info": ("informatique",),
    "computer": ("informatique",),
    "network": ("reseau",),
    "os": ("systeme", "exploitation"),
    "ia": ("intelligence", "artificielle"),
    "ai": ("intelligence", "artificielle"),
    "artificial": ("artificielle",),
    "english": ("anglais",),
    "french": ("francais",),
    "architecture": ("architecture",),
    "web": ("web",),
}

_TOKEN = re.compile(r"[a-z0-9]+")


def _stem(token: str) -> str:
    if len(token) > 3 and token[-1] in "sx":
        token = token[:-1]
    return token


def tokens(text: Optional[str]) -> list[str]:
    """Normalise un texte en jetons comparables (sans accents, chiffres ni mots vides)."""
    if not text:
        return []
    out: list[str] = []
    for raw in _TOKEN.findall(normalize(text)):
        if raw.isdigit():
            continue
        token = _stem(raw)
        if token in _STOPWORDS or raw in _STOPWORDS:
            continue
        expanded = _SYNONYMS.get(token, _SYNONYMS.get(raw))
        if expanded is None:
            out.append(token)
        else:
            out.extend(expanded)
    # Conserver l'ordre d'apparition sans doublon.
    return list(dict.fromkeys(out))


@dataclass
class TargetSubject:
    """Matière du référentiel de la formation visée."""

    id: int
    name: str
    semester: int = 1
    credits: Optional[float] = None
    hours: Optional[float] = None
    keywords: list[str] = field(default_factory=list)
    code: str = ""
    description: str = ""


@dataclass
class SourceSubject:
    """Matière suivie par le candidat."""

    id: int
    name: str
    credits: Optional[float] = None
    hours: Optional[float] = None
    grade: Optional[float] = None
    description: str = ""
    code: str = ""
    year_label: str = ""


def name_similarity(a: Iterable[str], b: Iterable[str]) -> float:
    """Similarité d'intitulés : Dice, inclusion d'un intitulé dans l'autre, fautes de frappe."""
    ta, tb = list(a), list(b)
    if not ta or not tb:
        return 0.0
    sa, sb = set(ta), set(tb)
    common = len(sa & sb)
    dice = 2 * common / (len(sa) + len(sb))
    containment = common / min(len(sa), len(sb))
    # Le rapprochement approximatif ne sert qu'à absorber les fautes de frappe
    # (« Algorithmque » ~ « Algorithmique ») : en dessous de 0.85 il est ignoré.
    fuzzy = SequenceMatcher(None, " ".join(sorted(sa)), " ".join(sorted(sb))).ratio()
    fuzzy = fuzzy if fuzzy >= 0.85 else 0.0
    return round(max(dice, 0.75 * containment, 0.9 * fuzzy), 4)


def subject_similarity(target: TargetSubject, source: SourceSubject) -> float:
    """Similarité (0..1) entre une matière cible et une matière source."""
    target_name = tokens(target.name)
    source_name = tokens(source.name)
    name_score = name_similarity(target_name, source_name)

    keywords = set()
    for keyword in target.keywords or []:
        keywords.update(tokens(keyword))
    if not keywords or not (source.description or "").strip():
        return name_score

    source_all = set(source_name) | set(tokens(source.description))
    content_score = len(keywords & source_all) / len(keywords)
    return round(max(0.6 * name_score + 0.4 * content_score, 0.85 * content_score), 4)


def _weighted_average(values: list[tuple[Optional[float], float]]) -> Optional[float]:
    known = [(value, weight) for value, weight in values if value is not None]
    if not known:
        return None
    total_weight = sum(weight for _, weight in known)
    if total_weight <= 0:
        return round(sum(value for value, _ in known) / len(known), 2)
    return round(sum(value * weight for value, weight in known) / total_weight, 2)


def _coverage(target: TargetSubject, sources: list[SourceSubject]) -> tuple[Optional[float], Optional[str]]:
    """Couverture du volume de la matière cible par les matières sources."""
    if target.hours and all(s.hours for s in sources):
        return min(1.0, round(sum(s.hours for s in sources) / target.hours, 4)), "heures"
    if target.credits and all(s.credits for s in sources):
        return min(1.0, round(sum(s.credits for s in sources) / target.credits, 4)), "crédits"
    return None, None


def _fmt(value: Optional[float]) -> str:
    if value is None:
        return "?"
    return f"{value:g}"


def classify(
    target: TargetSubject, sources: list[SourceSubject], similarities: dict[int, float]
) -> dict:
    """Calcule le statut indicatif d'une matière cible à partir des sources retenues."""
    result = {
        "target_id": target.id,
        "source_ids": [s.id for s in sources],
        "similarity": 0.0,
        "coverage": None,
        "grade": None,
        "score": 0.0,
        "status": "non_equivalent",
        "reasons": [],
    }
    if not sources:
        result["reasons"].append("Aucune matière suivie ne correspond à cet intitulé.")
        return result

    weights = [s.hours or s.credits or 1.0 for s in sources]
    similarity = _weighted_average(
        [(similarities[s.id], w) for s, w in zip(sources, weights)]
    ) or 0.0
    coverage, unit = _coverage(target, sources)
    grade = _weighted_average([(s.grade, w) for s, w in zip(sources, weights)])
    result.update(similarity=round(similarity, 4), coverage=coverage, grade=grade)

    names = ", ".join(f"« {s.name} »" for s in sources)
    reasons = result["reasons"]
    reasons.append(f"Correspondance avec {names} (similarité {similarity:.0%}).")

    if grade is not None and grade < PASS_GRADE:
        reasons.append(
            f"Note insuffisante : {_fmt(grade)}/20 (minimum {_fmt(PASS_GRADE)}/20)."
        )
        status = "non_equivalent"
    else:
        coverage_ok = coverage is None or coverage >= EQUIVALENT_COVERAGE
        coverage_partial = coverage is None or coverage >= PARTIAL_COVERAGE
        if similarity >= EQUIVALENT_SIMILARITY and coverage_ok:
            status = "equivalent"
        elif similarity >= CANDIDATE_MIN_SIMILARITY and coverage_partial:
            status = "partiel"
            if similarity < EQUIVALENT_SIMILARITY:
                reasons.append("Contenu seulement partiellement comparable.")
        else:
            status = "non_equivalent"

        if coverage is not None:
            target_volume = target.hours if unit == "heures" else target.credits
            source_volume = sum((s.hours if unit == "heures" else s.credits) or 0 for s in sources)
            if coverage < EQUIVALENT_COVERAGE:
                reasons.append(
                    f"Volume insuffisant : {_fmt(source_volume)} {unit} suivis "
                    f"pour {_fmt(target_volume)} {unit} attendus ({coverage:.0%})."
                )
        else:
            reasons.append("Volume (heures/crédits) non comparable : à vérifier.")

        if grade is None:
            reasons.append("Note non renseignée : validation de la matière à confirmer.")
            if status == "equivalent":
                status = "partiel"
        if not any((s.description or "").strip() for s in sources) and target.keywords:
            reasons.append("Contenu détaillé non fourni : comparaison sur l'intitulé uniquement.")

    result["status"] = status
    failed = grade is not None and grade < PASS_GRADE
    factor = coverage if coverage is not None else UNKNOWN_COVERAGE_FACTOR
    result["score"] = 0.0 if failed else round(similarity * factor, 4)
    return result


def compare_subjects(
    targets: list[TargetSubject], sources: list[SourceSubject]
) -> list[dict]:
    """Associe chaque matière source à la matière cible la plus proche puis classe chaque cible.

    Une matière source n'est utilisée qu'une seule fois (pour sa meilleure
    correspondance) ; plusieurs sources peuvent couvrir une même cible
    (ex. « Analyse 1 » + « Analyse 2 » → « Analyse »).
    """
    similarities = {
        (t.id, s.id): subject_similarity(t, s) for t in targets for s in sources
    }
    assigned: dict[int, list[SourceSubject]] = {t.id: [] for t in targets}
    ordered_targets = sorted(targets, key=lambda t: (t.semester, t.id))
    for source in sources:
        best: Optional[TargetSubject] = None
        best_score = CANDIDATE_MIN_SIMILARITY
        for target in ordered_targets:
            score = similarities[(target.id, source.id)]
            if score > best_score or (best is None and score >= best_score):
                best, best_score = target, score
        if best is not None:
            assigned[best.id].append(source)

    return [
        classify(
            target,
            assigned[target.id],
            {s.id: similarities[(target.id, s.id)] for s in assigned[target.id]},
        )
        for target in ordered_targets
    ]


def year_of(semester: Optional[int]) -> int:
    return max(1, ((semester or 1) + 1) // 2)


def _ordinal_year(year: int) -> str:
    return "1re année" if year == 1 else f"{year}e année"


def summarize(
    targets: list[TargetSubject],
    sources: list[SourceSubject],
    matches: list[dict],
    status_key: str = "status",
) -> dict:
    """Synthèse chiffrée et proposition de niveau d'admission (indicative)."""
    by_id = {t.id: t for t in targets}
    if targets and all(t.credits for t in targets):
        unit = "crédits"
        weight = lambda t: t.credits  # noqa: E731
    elif targets and all(t.hours for t in targets):
        unit = "heures"
        weight = lambda t: t.hours  # noqa: E731
    else:
        unit = "matières"
        weight = lambda t: 1.0  # noqa: E731

    counts = {status: 0 for status in STATUSES}
    totals = {status: 0.0 for status in STATUSES}
    years: dict[int, dict] = {}
    for match in matches:
        target = by_id[match["target_id"]]
        status = match.get(status_key) or match["status"]
        counts[status] += 1
        totals[status] += weight(target)
        year = years.setdefault(
            year_of(target.semester),
            {"total": 0.0, "equivalent": 0.0, "partiel": 0.0, "subjects": 0},
        )
        year["total"] += weight(target)
        year["subjects"] += 1
        if status in ("equivalent", "partiel"):
            year[status] += weight(target)

    total = sum(totals.values())
    by_year = []
    for year in sorted(years):
        data = years[year]
        rate = data["equivalent"] / data["total"] if data["total"] else 0.0
        by_year.append({
            "year": year,
            "label": _ordinal_year(year),
            "subjects": data["subjects"],
            "total": round(data["total"], 2),
            "equivalent": round(data["equivalent"], 2),
            "partiel": round(data["partiel"], 2),
            "rate": round(rate, 4),
        })

    validated_years = 0
    for entry in by_year:
        if entry["rate"] >= YEAR_VALIDATION_RATE and entry["year"] == validated_years + 1:
            validated_years += 1
        else:
            break
    max_year = by_year[-1]["year"] if by_year else 1
    if not by_year:
        proposal = "Référentiel vide : aucune proposition possible."
        proposed_year = None
    elif validated_years >= max_year:
        proposed_year = max_year
        proposal = (
            "L'ensemble du référentiel est couvert : niveau d'admission à "
            "déterminer par la commission."
        )
    else:
        proposed_year = validated_years + 1
        proposal = f"Admission envisageable en {_ordinal_year(proposed_year)}"
        if counts["partiel"] or counts["equivalent"]:
            proposal += ", avec dispenses possibles pour les matières reconnues."
        else:
            proposal += "."

    used = {sid for match in matches for sid in match["source_ids"]}
    return {
        "unit": unit,
        "total": round(total, 2),
        "counts": counts,
        "totals": {status: round(value, 2) for status, value in totals.items()},
        "recognition_rate": round(totals["equivalent"] / total, 4) if total else 0.0,
        "by_year": by_year,
        "proposed_year": proposed_year,
        "proposal": proposal,
        "unmatched_sources": [
            {"id": s.id, "name": s.name} for s in sources if s.id not in used
        ],
        "disclaimer": DISCLAIMER,
    }


def analyze(targets: list[TargetSubject], sources: list[SourceSubject]) -> dict:
    """Point d'entrée : comparaison complète + synthèse."""
    matches = compare_subjects(targets, sources)
    return {"matches": matches, "summary": summarize(targets, sources, matches)}
