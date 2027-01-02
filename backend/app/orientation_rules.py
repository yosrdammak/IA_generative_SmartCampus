"""Règles d'orientation : notes et type de formation (parcours du candidat : ``studies``).

Ces règles sont appliquées par le code, jamais laissées au LLM :
- après le bac, seul le 1er cycle est proposé (prépa, licences, architecture) ;
  le cycle d'ingénieur demande une prépa ou une licence, le mastère une licence ;
- note clé >= 13 : recommandé ; entre 10 et 13 : possible ; < 10 : non recommandé ;
- ISB : recommandé pour une moyenne entre 10 et 15.
Pour ajuster l'orientation, modifier les seuils et ``TRACKS`` ci-dessous.
"""

import re
from types import SimpleNamespace
from typing import NamedTuple, Optional

from .services import BAC_SECTIONS, compatibility, normalize
from .studies import academic_results, engineering_admission, score_average, studies_field, study_level

PASS_GRADE = 10
GOOD_GRADE = 13
ISB_MAX_AVERAGE = 15
RECOMMENDED_BONUS = 15  # Points de classement d'une formation recommandée.

SCIENCE_SECTIONS = ("mathematiques", "sciences_experimentales", "informatique", "sciences_techniques")
INFO_SUBJECTS = ("informatique", "algo_prog", "sti")


class Track(NamedTuple):
    label_fr: str
    label_en: str
    min_level: int = 0  # Années validées après le bac.
    # Chaque groupe est une exigence ; les matières d'un groupe sont moyennées.
    subjects: tuple = ()
    sections: tuple = ()  # Bacs admis selon les documents officiels ; vide = tous.
    keywords: str = ""


# Libellé français / anglais de chaque groupe de matières.
GROUP_LABELS = {
    ("mathematiques",): ("Mathématiques", "Mathematics"),
    ("physique",): ("Physique", "Physics"),
    INFO_SUBJECTS: ("Informatique", "Computer science"),
    ("mathematiques", "physique", "technique"): ("Matières scientifiques", "Science subjects"),
    ("svt", "sciences_biologiques"): ("Sciences expérimentales (SVT)", "Life sciences"),
}

TRACKS = {
    "prepa": Track(
        "Cycle préparatoire", "Preparatory cycle",
        subjects=(("mathematiques",), ("physique",)), sections=SCIENCE_SECTIONS,
        keywords="mathématiques physique ingénieur technologies innovation",
    ),
    "licence_info": Track(
        "Licence en informatique", "Bachelor in computer science",
        subjects=(INFO_SUBJECTS,), sections=(*SCIENCE_SECTIONS, "economie_gestion"),
        keywords="informatique logiciel web data intelligence artificielle cybersécurité réseaux "
                 "cloud devops iot embarqués développeur développement",
    ),
    "licence_tech": Track(
        "Licences technologiques (énergie, mécatronique)", "Technology bachelors (energy, mechatronics)",
        subjects=(("mathematiques", "physique", "technique"),), sections=SCIENCE_SECTIONS,
        keywords="mécatronique énergie électrique mécanique robotique technologies embarqués",
    ),
    "health": Track(
        "Licence en sciences infirmières", "Bachelor in nursing",
        subjects=(("svt", "sciences_biologiques"),),
        sections=("sciences_experimentales", "mathematiques", "sport", "lettres"),
        keywords="santé infirmier infirmière infirmières soins médical",
    ),
    "architecture": Track(
        "Architecture", "Architecture", keywords="architecture architecte design dessin",
    ),
    "business": Track(
        "Licences en business et management", "Bachelors in business and management",
        keywords="management business marketing finance banque commerce entrepreneuriat gestion droit",
    ),
    "licence": Track("Licence", "Bachelor"),
    "engineering": Track("Cycle d’ingénieur", "Engineering degree", min_level=2),
    "master": Track("Mastère / MBA", "Master’s / MBA", min_level=3),
}
SPECIALTIES = {
    "civil": ("Génie Civil", "civil construction"),
    "mecanique": ("Génie Mécanique", "mécanique fabrication"),
    "industriel": ("Génie Industriel", "industriel production"),
    "procedes": ("Génie des Procédés", "procédés chimie"),
    "informatique": ("Génie Informatique", TRACKS["licence_info"].keywords),
}


# Spécialités publiées dans les documents officiels, par type de formation, avec
# les mots qui les relient aux intérêts. GLID, ARSI et SDIA sont des parcours du
# cycle ingénieur : ils ne doivent jamais être présentés comme des licences.
TRACK_SPECIALTIES = {
    "licence_info": {
        "Licence Réseaux et Cybersécurité":
            "cybersécurité réseaux sécurité cloud devops systèmes administration",
        "Licence Génie Logiciel et Systèmes Intelligents":
            "logiciel web mobile développement développeur application applications programmation cloud devops",
        "Licence Big Data et Analyse de Données":
            "data données intelligence artificielle big analyse statistiques python",
        "Licence Systèmes Embarqués et Internet des Objets (IoT)":
            "embarqués iot électronique objets connectés robotique industriel",
    },
    "licence_tech": {
        "Licence Systèmes Électriques Intelligents et Énergies Renouvelables":
            "énergie énergies électrique renouvelables solaire réseaux",
        "Licence Mécatronique et Systèmes Intelligents":
            "mécatronique mécanique robotique industriel production fabrication embarqués",
    },
    "business": {
        "Licence en administration des affaires (LBA)":
            "management business entrepreneuriat gestion finance banque affaires international",
        "Licence Marketing, Distribution & Relation Client":
            "marketing digital commerce vente communication distribution",
        "Licence nationale en droit des affaires": "droit juridique avocat affaires",
    },
    "engineering": {
        "Génie Informatique — parcours GLID (Génie Logiciel et Informatique Décisionnelle)":
            "logiciel web mobile développement développeur application décisionnelle devops",
        "Génie Informatique — parcours ARSI (Administration Réseau et Sécurité Informatique)":
            "cybersécurité réseaux sécurité cloud systèmes administration",
        "Génie Informatique — parcours SDIA (Science des Données et Intelligence Artificielle)":
            "data données intelligence artificielle big analyse statistiques",
    },
}


class Verdict(NamedTuple):
    status: str  # "recommended" | "possible" | "not_recommended"
    reasons: tuple  # Paires (français, anglais).

    def text(self, english: bool = False) -> list[str]:
        return [reason[english] for reason in self.reasons]


# ── Type de formation ───────────────────────────────────────────────────────

def _program_text(program) -> str:
    return normalize((program.name or "").replace("_", " "))


def _is_department(program) -> bool:
    """Le département Informatique regroupe des licences et le cycle ingénieur."""
    name = _program_text(program)
    return name.startswith("departement") and "informatique" in name


def program_track(program, level: int = 0) -> str:
    name = _program_text(program)
    category = normalize(program.category or "")
    if re.search(r"\b(?:master\w*|mastere\w*|mba|msc)\b", f"{name} {category}"):
        return "master"
    if re.search(r"infirm|\b2i2s\b", name):
        return "health"
    if _is_department(program):
        return "engineering" if level >= 2 else "licence_info"
    if "prepa" in f"{name} {category}":
        return "prepa"
    if "architect" in name:
        return "architecture"
    if program.institution == "ISB":
        return "master" if level >= 3 and name == "isb" else "business"
    if "licence" in f"{name} {category}":
        if "technologique" in name or "mecatronique" in name or "electrique" in name:
            return "licence_tech"
        if re.search(r"informatique|logiciel|data|reseau|cyber|embarque|\biot\b", name):
            return "licence_info"
        return "licence"
    if re.search(r"ingenie|\bgenie\b", f"{name} {category}"):
        return "engineering"
    return "licence"


def program_specialty(program) -> Optional[str]:
    return next((key for key in SPECIALTIES if key in _program_text(program)), None)


def program_label(program, track: str, english: bool = False) -> str:
    """Nom lisible : les filières de l'administration portent un nom technique."""
    if program.filiere_id is None or track == "licence":
        return (program.name or "").replace("_", " ")
    label = TRACKS[track][english]
    if track == "engineering" and (specialty := program_specialty(program)):
        return f"{label} — {SPECIALTIES[specialty][0]}"
    if track == "master" and program.institution != "ISB":
        return (program.name or "").replace("_", " ").replace("Mastere", "Mastère")
    return label


def program_institution(program, track: str) -> str:
    return "2I2S" if track == "health" else program.institution


# ── Application des règles ──────────────────────────────────────────────────

def evaluate_track(track_key: str, profile, check_sections: bool = True) -> Verdict:
    """Verdict indicatif pour un type de formation, avec ses raisons."""
    track = TRACKS[track_key]
    level = study_level(profile) or 0
    if level < track.min_level:
        if track_key == "master":
            return Verdict("not_recommended", ((
                "formation de 2e cycle : il faut d’abord une licence",
                "second-cycle program: a bachelor’s degree is required first",
            ),))
        return Verdict("not_recommended", ((
            "formation de 2e cycle : il faut d’abord un cycle préparatoire ou une licence",
            "second-cycle program: a preparatory cycle or a bachelor’s degree is required first",
        ),))
    if track.min_level:
        return Verdict("recommended", ((
            "accessible avec votre niveau d’études", "open to your level of study",
        ),))

    section = getattr(profile, "bac_section", None)
    if check_sections and section and track.sections and section not in track.sections:
        name = BAC_SECTIONS.get(section, section)
        return Verdict("not_recommended", ((
            f"bac {name} non listé parmi les bacs admis",
            f"{name} baccalaureate is not listed among accepted sections",
        ),))

    average = getattr(profile, "bac_average", None)
    if average is not None and average < PASS_GRADE:
        return Verdict("not_recommended", ((
            f"moyenne du bac {average:g}/20, inférieure à {PASS_GRADE}",
            f"baccalaureate average {average:g}/20, below {PASS_GRADE}",
        ),))

    if level >= 2:
        return Verdict("possible", ((
            "vous avez déjà un parcours après le bac : vos notes par matière du bac ne sont pas prises en compte",
            "you already studied after the baccalaureate: your subject grades are not taken into account",
        ),))

    if track_key == "business":
        return _evaluate_business(average, section)

    # Toute matière clé compte : la plus faible détermine le verdict.
    grades = getattr(profile, "subject_grades", None) or {}
    measures, missing = [], []
    for group in track.subjects:
        values = [grades[subject] for subject in group if subject in grades]
        if values:
            measures.append((*GROUP_LABELS[group], round(sum(values) / len(values), 2)))
        else:
            missing.append(GROUP_LABELS[group])
    if not track.subjects and average is not None:
        measures.append(("moyenne du bac", "baccalaureate average", average))
    elif not track.subjects:
        missing.append(("moyenne du bac", "baccalaureate average"))

    weak = [measure for measure in measures if measure[2] < PASS_GRADE]
    if weak:
        return Verdict("not_recommended", tuple(
            (f"{fr} {grade:g}/20, inférieur à {PASS_GRADE}", f"{en} {grade:g}/20, below {PASS_GRADE}")
            for fr, en, grade in weak
        ))
    reasons = [(f"{fr} {grade:g}/20", f"{en} {grade:g}/20") for fr, en, grade in measures]
    reasons += [(f"{fr} : note à renseigner", f"{en}: grade missing") for fr, en in missing]
    good = not missing and all(grade >= GOOD_GRADE for *_labels, grade in measures)
    if track_key == "health" and section == "lettres":
        good = False
        reasons.append((
            "bac Lettres admis sous conditions", "Arts baccalaureate accepted under conditions",
        ))
    return Verdict("recommended" if good else "possible", tuple(reasons))


def _evaluate_business(average: Optional[float], section: Optional[str]) -> Verdict:
    if average is None:
        return Verdict("possible", ((
            "moyenne du bac : à renseigner", "baccalaureate average: missing",
        ),))
    reason = (f"moyenne du bac {average:g}/20", f"baccalaureate average {average:g}/20")
    fits = average < ISB_MAX_AVERAGE or section == "economie_gestion"
    return Verdict("recommended" if fits else "possible", (reason,))


def assess_program(program, profile) -> dict:
    """Compatibilité du catalogue complétée par les règles d'orientation."""
    level = study_level(profile) or 0
    track_key = program_track(program, level)
    track = TRACKS[track_key]
    keywords, specialty = track.keywords, program_specialty(program)
    if track_key == "engineering" and specialty:
        keywords = SPECIALTIES[specialty][1]
    # Les filières créées par l'administration n'ont ni critères ni description.
    view = SimpleNamespace(
        name=program.name,
        category=program.category,
        description=program.description or keywords,
        outcomes=program.outcomes,
        accepted_bac_sections=program.accepted_bac_sections,
        min_average=program.min_average,
        key_subjects=program.key_subjects or [s for group in track.subjects for s in group],
        annual_tuition=program.annual_tuition,
        duration_years=program.duration_years,
        city=program.city,
        learning_style=program.learning_style,
    )
    verdict = evaluate_track(track_key, profile, check_sections=not program.accepted_bac_sections)
    after_bac = bool(academic_results(profile).studies)
    admission = engineering_admission(specialty, profile) if track_key == "engineering" else None
    if admission:
        verdict = Verdict("recommended" if admission.accepted else "possible", (*verdict.reasons, admission.reason))
    if after_bac:
        # Les notes par matière du bac ne jugent pas une prépa ou une licence.
        view.key_subjects = []
        profile = SimpleNamespace(**{field: getattr(profile, field, None) for field in PROFILE_FIELDS})
        profile.subject_grades = {}
    match = compatibility(view, profile)
    if after_bac:
        # Le seuil du catalogue juge la moyenne du bac ; le score, celle du parcours.
        profile.bac_average = score_average(profile)
        scored = compatibility(view, profile)
        match |= {"score": scored["score"], "breakdown": scored["breakdown"]}
    if verdict.status == "not_recommended":
        match["ineligibility_reasons"] = [
            *(reason[0].upper() + reason[1:] for reason in verdict.text()),
            *match["ineligibility_reasons"],
        ]
        match["eligible"] = False
    return {
        **match,
        "track": track_key,
        "follows_studies": bool(admission and admission.continues),
        "label": program_label(program, track_key),
        "recommendation": verdict.status if match["eligible"] else "not_recommended",
        "rule_reasons": verdict.text(),
        "verdict": verdict,
    }


def ranked_specialties(program, track: str, profile, exclusions=None) -> list[tuple[str, list[str]]]:
    """Spécialités de la formation et intérêts communs, la plus proche d'abord."""
    if track == "engineering" and program_specialty(program) != "informatique":
        return []
    wanted = normalize(f"{getattr(profile, 'interests', '') or ''} {getattr(profile, 'goals', '') or ''}")
    words = set(re.findall(r"\w+", wanted))
    found = [
        (name, [word for word in keywords.split() if normalize(word) in words])
        for name, keywords in TRACK_SPECIALTIES.get(track, {}).items()
        if not (exclusions and exclusions.mentioned_in(name))
    ]
    return sorted(found, key=lambda item: -len(item[1]))


def rank_programs_for(programs, profile) -> list[tuple]:
    """Admissibles d'abord, puis cycle adapté au niveau, suite du parcours, score et règles."""
    level = study_level(profile) or 0

    def key(item):
        program, match = item
        second_cycle = TRACKS[match["track"]].min_level > 0
        bonus = RECOMMENDED_BONUS if match["recommendation"] == "recommended" else 0
        return (
            not match["eligible"],
            level >= 2 and not second_cycle,
            not match["follows_studies"],
            -(match["score"] + bonus),
            program.id,
        )

    return sorted(((program, assess_program(program, profile)) for program in programs), key=key)


# ── Informations données dans la conversation ───────────────────────────────

PROFILE_FIELDS = (
    "academic_level", "interests", "goals", "preferred_language", "bac_section", "bac_year",
    "bac_average", "subject_grades", "max_budget", "study_duration", "city", "learning_style",
    "degree_name", "institution", "degree_year", "degree_average",
    "degree_average_1", "degree_rank_1", "degree_average_2", "degree_rank_2", "degree_average_3", "degree_rank_3",
    "prepa_track", "concours_year", "concours_average", "concours_rank",
    "master_name", "master_institution", "master_year", "master_average", "master_subject_grades",
)
_GRADE = r"(?<![\d.,+])(\d{1,2}(?:[.,]\d{1,2})?)(?![\d])\s*(?:/\s*20)?"
_SUBJECT_PATTERNS = {
    "mathematiques": r"math\w*",
    "physique": r"(?:sciences? )?physi\w*",
    "svt": r"svt|sciences? (?:exp\w*|nat\w*|de la vie)|biolog\w*",
    "informatique": r"info(?:rmatique)?",
    "technique": r"techn(?:ique|ologie)",
    "economie": r"eco(?:nomie)?",
    "gestion": r"gestion",
    "francais": r"francais",
    "anglais": r"anglais",
}
_SECTION_PATTERNS = {
    "mathematiques": r"math\w*",
    "sciences_experimentales": r"sciences? exp\w*|sc\.? exp\w*|science",
    "sciences_techniques": r"(?:sciences? )?techni\w*",
    "informatique": r"(?:sciences? )?(?:de l.)?info(?:rmatique)?",
    "economie_gestion": r"eco(?:nomie)?(?: et)?(?: gestion)?",
    "lettres": r"lettres?",
    "sport": r"sport\w*",
}
_BAC = r"\bbac(?:calaureat)?\s+(?:(?:en|section|est|:)\s+)?"
_OWNED = (
    r"\b(?:j.?ai|je suis|titulaire d.?|diplome d.?)\s*"
    r"(?:deja )?(?:eu|obtenu|termine|fini|valide|fait|en)?\s*(?:une?|le|la|ma|mon|e|en)?\s*"
)
_LEVEL_PATTERNS = (
    r"\bbac\s*\+\s*\d\b",
    _OWNED + r"(?:master\w*|mastere|licence|prepa\w*|bts)(?:\s*\d)?\b(?:\s+en\s+\w+)?",
)
_BACHELOR_PATTERN = (
    r"\b(?:nouveau )?bacheli\w*\b|"
    r"\b(?:j.?ai|obtenu|eu)\s+(?:eu |obtenu )?(?:mon|le|un) bac(?:calaureat)?\b(?!\s*\+)"
)


def profile_from_text(texts: list[str], profile=None) -> tuple[SimpleNamespace, str]:
    """Complète le profil avec les faits écrits par le candidat, sans rien enregistrer.

    Retourne aussi le dernier message sans ces faits : « bac info » ou « 15 en
    maths » décrivent le candidat, pas la formation qu'il vise.
    """
    values = {field: getattr(profile, field, None) for field in PROFILE_FIELDS}
    grades = dict(values["subject_grades"] or {})
    remaining, studies_average = "", None
    for text in texts:
        remaining = re.sub(r"[’`]", "'", normalize(text))
        # « pas 15 mais 9 » : la note corrigée ne compte plus.
        remaining = re.sub(rf"\b(?:et )?(?:pas|not)\s+{_GRADE}(?!\s*(?:dt|ans?|mois|dinars?))", " ", remaining)

        def take(pattern):
            nonlocal remaining
            found = re.search(pattern, remaining)
            if found:
                remaining = f"{remaining[:found.start()]} ; {remaining[found.end():]}"
            return found

        # Le bac n'est pas retiré du texte : sa section est lue juste après.
        said_level = "bac" if re.search(_BACHELOR_PATTERN, remaining) else None
        for pattern in _LEVEL_PATTERNS:
            if found := take(pattern):
                said_level = found[0]
                break
        if said_level:
            # L'année enregistrée ne doit pas contredire ce que dit le candidat.
            values["academic_level"], values["bac_year"] = said_level, None
        for section, pattern in _SECTION_PATTERNS.items():
            if take(rf"{_BAC}(?:{pattern})\b"):
                values["bac_section"] = section
                break
        for pattern in (
            rf"\bmoyenne\s*(?:(?:generale|du bac|au bac|est|de|:|=)\s*)*{_GRADE}",
            rf"{_GRADE}\s*(?:de|comme)\s+moyenne(?: generale)?",
        ):
            if (found := take(pattern)) and (grade := _to_grade(found[1])) is not None:
                # « une licence avec 14 de moyenne » : cette moyenne n'est pas celle du bac.
                if "bac" not in found[0] and studies_field(SimpleNamespace(**values)):
                    studies_average = grade
                else:
                    values["bac_average"] = grade
                break
        # « 15 en maths » avant « maths : 15 » pour ne pas décaler les notes.
        for template in (
            rf"{_GRADE}\s*(?:en|in)\s+(?:%s)\b",
            rf"\b(?:%s)\s*(?:(?:est|de|a|:|=|,|mais|plutot|c'est|j'ai|eu|is|i have|i got)\s*)*{_GRADE}",
        ):
            for subject, pattern in _SUBJECT_PATTERNS.items():
                found = take(template % pattern)
                if found and (grade := _to_grade(found[1])) is not None:
                    if subject == "informatique":
                        for other in INFO_SUBJECTS:
                            grades.pop(other, None)
                    grades[subject] = grade
    values["subject_grades"] = grades
    if studies_average is not None and (field := studies_field(SimpleNamespace(**values))):
        values[field] = studies_average
    return SimpleNamespace(**values), remaining


def _to_grade(value: str) -> Optional[float]:
    grade = float(value.replace(",", "."))
    return grade if 0 <= grade <= 20 else None


# ── Formation visée par la question ─────────────────────────────────────────

_TARGET_PATTERNS = {
    "master": r"\b(?:master\w*|mastere\w*|mba)\b",
    "engineering": r"\bingenie\w*|\bgenie (?:civil|mecanique|industriel|des? procedes?|informatique)\b",
    "prepa": r"\bprepa\w*",
    "health": r"\binf[ei]r[ml]\w*|\b2i2s\b|\bnursing\b",
    "architecture": r"\barchitect\w*",
    "business": r"\bisb\b|\b(?:business|management|marketing|finance|commerce|gestion)\b",
    "licence_tech": r"\bmecatronique\b|\blicences? techno\w*|\benergies? renouvelables?\b",
    "licence_info": (
        r"\binformatique\b|\b(?:lic\w+|sciences?|filiere|parcours|en) (?:en )?info\b|\blogiciel\w*"
        r"|\bcyber\w*|\bbig data\b|\bdeveloppeur\b|\bcomputer science\b"
    ),
}

# Métiers et domaines, en français et en anglais : ils servent seulement à lire la
# demande du candidat, jamais à contrôler un texte rédigé (mots trop courants).
_COMPUTING_JOB = r"(?:software|web|mobile|app|data|network|security|cloud|devops|ai)"
_CAREER_PATTERNS = {
    "licence_info": (
        rf"\b{_COMPUTING_JOB} (?:develop\w*|engineer\w*|architect\w*|analy\w*|scien\w*)|\bsoftware\b|\bdevelopers?\b"
        r"|\bdeveloppement\b(?! (?:durable|personnel|commercial|humain|social|economique))|\bprogramm(?:ing|er|eur|euse|ation)\b"
        r"|\bcoding\b|\binformaticien\w*|\binformation technology\b|\bscience des donnees\b|\bintelligence artificielle\b"
        r"|\bartificial intelligence\b|\bmachine learning\b|\b(?:in|and|or|with) ai\b|\bl'ia\b|\bdevops\b|\bcloud\b"
        r"|(?<!social )\bnetwork(?:s|ing)?\b|\breseaux\b(?! sociaux)|\bembedded systems?\b|\bsystemes? embarques?\b|\biot\b"
    ),
    "health": r"\bnurses?\b|\bhealth ?care\b|\b(?:domaine|secteur|metiers?) de la sante\b|\bdans la sante\b|\bsoins infirmiers\b",
    "licence_tech": r"\brenewable energ\w*|\bmechatronics\b|\brobot(?:ics|ique)\b",
    "engineering": (
        r"(?<!software )(?<!web )(?<!mobile )(?<!app )(?<!data )(?<!network )(?<!security )(?<!cloud )(?<!devops )(?<!ai )"
        r"\bengineer(?:s|ing)?\b"
    ),
    "prepa": r"\bpreparatory (?:cycle|class\w*|program\w*)\b",
    "business": (
        r"\baccounting\b|\baccountant\b|\bcomptab\w*|\bbanking\b|\bbanque\b|\bentrepreneur\w*|\bsocial media\b"
        r"|\breseaux sociaux\b|\bbusiness law\b|\bdroit des affaires\b|\bjuriste\b"
    ),
}
_REQUEST_PATTERNS = {
    track: "|".join(filter(None, (pattern, _CAREER_PATTERNS.get(track)))) for track, pattern in _TARGET_PATTERNS.items()
}
_ENGLISH_SPECIALTIES = {
    "civil": r"civil", "mecanique": r"mechanical", "industriel": r"industrial",
    "procedes": r"(?:chemical|process)", "informatique": r"computer",
}


# ── Formations et établissements refusés ────────────────────────────────────

_INSTITUTION = r"\b(iit|isb|isa)\b"
# Refuser une spécialité (« pas cybersécurité ») n'écarte pas toute la formation.
_SPECIALTY_TERMS = {
    "cyber": r"\bcyber\w*|\breseaux?\b(?! sociaux)|(?<!social )\bnetwork(?:s|ing)?\b",
    "logiciel": r"\b(?:genie )?logiciel\w*|\bdeveloppe\w*|\b(?:software|web|mobile)\b(?: (?:develop|engineer)\w*)?|\bdevelopers?\b",
    "data": r"\b(?:big )?data\b|\bintelligence artificielle\b|\bartificial intelligence\b",
    "embarque": r"\b(?:systemes? )?embarque\w*|\bembedded\b|\biot\b",
    "energie": r"\b(?:renewable )?energ(?:y|ies?)\b",
    "mecatronique": r"\bmecatronique\b|\bmechatronics\b|\brobot(?:ics|ique)\b",
    "marketing": r"\bmarketing\b",
    "droit": r"\bdroit\b",
    **{f"genie {key}": rf"\bgenie (?:des? )?{key}\b" for key in SPECIALTIES},
}
# Mots trop courants pour prouver, dans un texte rédigé, qu'une formation y est citée.
_MENTIONS = {
    "licence_info": r"\b(?:lic\w+|formations?|filiere|parcours|departement|genie|etudes?)(?: \w+){0,2} informatique\b",
    "business": r"\bisb\b|\b(?:business|management)\b|\blic\w+ en (?:gestion|finance|commerce)\b",
    "engineering": r"\b(?:cycle|ecole|formation|diplome) (?:d.)?ingenie\w*|\bgenie (?:civil|mecanique|industriel|des? procedes?|informatique)\b",
}
_LICENCE_TRACKS = frozenset(("licence", "licence_info", "licence_tech", "health", "business"))

_REFUSAL = re.compile(
    r"\b(?:veux|voudrais|souhaite|aime|aimerais|envie|interesse\w*)\s+(?:vraiment |du tout )?(?:pas|plus)\b"
    r"|\b(?:do not|don'?t|not|wouldn'?t)\s+(?:really )?(?:want|like|interested in)\b"
    r"|\bma ?n ?[h7]eb\w*ch\b"
    r"|\bautres?\s+(?:\w+\s+){0,2}qu(?:e\b|')|\bother than\b"
    r"|\b(?:sauf|hormis|excepte|a part|en dehors de|except|anything but|apart from)\b"
    r"|\b(?:deteste|refuse|exclu[st]?|exclure|evite[rz]?|hate|avoid)\b"
    r"|\b(?:ni|pas|not|no)\b"
)
_POSTPOSED = re.compile(r"\bne m'(?:interesse|attire|plait|convient)\w* (?:pas|plus)\b|\bne me (?:plait|convient|tente)\w* (?:pas|plus)\b")
_CLAUSE_END = re.compile(
    r"[.;!?\n,:]|\b(?:mais|but|plutot|car|parce|because|alors|donc|je|j'|propos\w*|donn\w*|conseill\w*|"
    r"sugg\w*|recomm\w*|que me|quel\w*|what|which|ni|pas|not)(?=\W|$)"
)
# « pas X » ne refuse rien dans « pourquoi pas X » ou « je ne suis pas X ».
_NOT_A_REFUSAL_BEFORE = re.compile(r"\b(?:pourquoi|why|ai|as|a|suis|est|es|etes|sais|peux|ou|or|is|am|did)\s*$")
_ONLY_BEFORE = re.compile(r"\b(?:rien|pas|aucune?|nothing)\b[^.;!?\n,]*$")
_NOT_ONLY = re.compile(r"\s*(?:\w+ ){0,2}?(?:que\b|seulement|uniquement|juste|forcement|only|just|necessarily)")
_OTHER_THAN = re.compile(r"\s*(?:\w+ |d')*?autres?\s+(?:\w+\s+){0,2}qu(?:e\b|')")
_FILLER = re.compile(
    r"(?:\s|\b[dl]'|\b(?:faire|etudier|etre|devenir|aller|integrer|m'inscrire|choisir|suivre|entrer|travailler|"
    r"du|des?|la|les?|une?|en|a|au|aux|dans|pour|vers|the|an?|to|do|study|be|become|in|at|for|any|"
    r"lic\w+|bachelors?|formations?|filieres?|cycles?|etudes?|parcours|specialites?|sciences?|domaine|metier|"
    r"ecole|etablissement|institut|degree|program\w*|comme|surtout|du tout|vraiment)\b)*"
)


class Exclusions(NamedTuple):
    """Ce que le candidat ne veut pas, tel qu'il l'a écrit dans la conversation."""
    tracks: frozenset = frozenset()
    specialties: frozenset = frozenset()
    institutions: frozenset = frozenset()

    def refuses(self, program, track: str) -> bool:
        specialty = program_specialty(program)
        return (
            track in self.tracks
            or program_institution(program, track) in self.institutions
            or bool(specialty) and f"genie {specialty}" in self.specialties and track == "engineering"
            # « Informatique » désigne aussi le cycle ingénieur en informatique.
            or specialty == "informatique" and "licence_info" in self.tracks
        )

    def mentioned_in(self, text: str) -> bool:
        """Vrai si un texte cite une formation, une spécialité ou un établissement refusé."""
        text = normalize(text)
        patterns = [
            *(_MENTIONS.get(track, _TARGET_PATTERNS.get(track, r"(?!)")) for track in self.tracks),
            *(_SPECIALTY_TERMS[key] for key in self.specialties),
            *(rf"\b{name.lower()}\b" for name in self.institutions),
        ]
        return any(re.search(pattern, text) for pattern in patterns)

    def without_requested(self, text: str) -> "Exclusions":
        """Retire du refus ce que le candidat demande de nouveau."""
        asked = {track for track, pattern in _REQUEST_PATTERNS.items() if re.search(pattern, text)}
        institutions = {name.upper() for name in re.findall(_INSTITUTION, text)}
        if "business" in asked:
            institutions.add("ISB")
        return Exclusions(
            self.tracks - asked,
            frozenset(key for key in self.specialties if not re.search(_SPECIALTY_TERMS[key], text)),
            self.institutions - institutions,
        )

    def union(self, other: "Exclusions") -> "Exclusions":
        return Exclusions(*(mine | theirs for mine, theirs in zip(self, other)))


NO_EXCLUSION = Exclusions()


def _enumeration_end(text: str, start: int, end: int) -> int:
    """Fin de « sauf IIT, ISB et 2I2S » ; sans « et », la virgule termine le refus."""
    stop = end
    while text[stop:stop + 1] == ",":
        following = _CLAUSE_END.search(text, stop + 1)
        stop = following.start() if following else len(text)
    items = [part for part in re.split(r",|\b(?:et|ou|and|or)\b", text[start:stop]) if part.strip()]
    is_list = re.search(r"\b(?:et|ou|and|or)\b", text[end:stop])
    return stop if is_list and all(_read_refused(item) != NO_EXCLUSION for item in items) else end


def _read_refused(scope: str, allow_generic: bool = True) -> Exclusions:
    """Formations nommées juste après un refus : « infirmier et ISB »."""
    found = NO_EXCLUSION
    for part in re.split(r"\b(?:et|ou|and|or)\b|[/&+,]", scope):
        named = part[_FILLER.match(part).end():]
        if specialty := next((k for k, p in _SPECIALTY_TERMS.items() if re.match(p, named)), None):
            found = found.union(Exclusions(specialties=frozenset((specialty,))))
        elif institution := re.match(_INSTITUTION, named):
            found = found.union(Exclusions(institutions=frozenset((institution[1].upper(),))))
        elif track := next((k for k, p in _REQUEST_PATTERNS.items() if re.match(p, named)), None):
            found = found.union(Exclusions(tracks=frozenset((track,))))
        elif allow_generic and not named.strip() and re.search(r"\blic\w*n\w*e\w*", part):
            found = found.union(Exclusions(tracks=_LICENCE_TRACKS))
        else:
            # « je ne veux pas payer cher pour une formation en informatique »
            break
    return found


def read_exclusions(text: str) -> tuple[Exclusions, str]:
    """Refus exprimés dans un message, et le message sans les formations refusées."""
    text = re.sub(r"[’`]", "'", normalize(text))
    found = NO_EXCLUSION
    for match in reversed(list(_POSTPOSED.finditer(text))):
        start = max((end.end() for end in _CLAUSE_END.finditer(text, 0, match.start())), default=0)
        refused = _read_refused(text[start:match.start()], allow_generic=False)
        if refused != NO_EXCLUSION:
            found, text = found.union(refused), f"{text[:start]} ; {text[match.end():]}"

    kept, position = "", 0
    while match := _REFUSAL.search(text, position):
        end = _CLAUSE_END.search(text, match.end())
        end = end.start() if end else len(text)
        direct = match[0] in ("pas", "not", "no")
        if not direct:
            end = _enumeration_end(text, match.end(), end)
        before, scope = text[:match.start()], text[match.end():end]
        other_than = re.match(r"autre|other|sauf|hormis|excepte|a part|en dehors|except|apart", match[0])
        only = other_than and _ONLY_BEFORE.search(before) or _OTHER_THAN.match(scope)
        kept += text[position:match.start()]
        if not only and not (direct and _NOT_A_REFUSAL_BEFORE.search(before)):
            refused = _read_refused(scope)
            if _NOT_ONLY.match(scope) or re.search(r"\b(?:seulement|uniquement|only)\b", scope):
                scope = " ; "  # « pas seulement X » : la question reste ouverte.
            elif refused != NO_EXCLUSION:
                found, scope = found.union(refused), " ; "
        kept += scope
        position = end
    return found, kept + text[position:]


def text_mentions_track(text: str, track: str) -> bool:
    """Vrai si un texte normalisé cite ce type de formation."""
    pattern = _TARGET_PATTERNS.get(track)
    return bool(pattern and re.search(pattern, text))


def target_tracks(text: str) -> set[str]:
    """Types de formation cités dans un texte normalisé (vide = question ouverte)."""
    # « software architect » est un métier de l'informatique, pas de l'architecture.
    text = re.sub(rf"\b{_COMPUTING_JOB} architect\w*|\barchitecte? (?:logiciel|cloud|reseaux?|data)\b", "software", text)
    targets = {track for track, pattern in _REQUEST_PATTERNS.items() if re.search(pattern, text)}
    if "engineering" in targets:
        targets.discard("licence_info")
    elif not targets and re.search(r"\b(?:lic[a-z]*n[a-z]*e[a-z]*|bachelors?)\b", text):
        targets = {"licence", "licence_info", "licence_tech", "health", "business"}
    return targets


_SPECIALTY_WORD = r"\b(?:se?pe?c[a-z]*i[a-z]*|specail[a-z]*|speciality|parcours|options?|majors?)\b"


def asks_specialty(text: str) -> bool:
    """« Quelle spécialité… », fautes de frappe comprises (« specailté », « sepecialieté »)."""
    return bool(re.search(_SPECIALTY_WORD, text) and re.search(
        r"\bqu\w*|\bmeill?eu\w*|\bcho\w*|\bdonn\w*|\bpropos\w*|\blist\w*|\bplusi\w*|\bwhich\b|\bwhat\b|\bbest\b", text
    ))


def target_specialty(text: str) -> Optional[str]:
    return next((
        key for key in SPECIALTIES
        if re.search(rf"\bgenie (?:des? )?{key}|\b{_ENGLISH_SPECIALTIES[key]} engineer", text)
    ), None)
