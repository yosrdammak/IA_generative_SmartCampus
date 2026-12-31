"""Contrôles en code des questions factuelles : sujet, formation concernée et faits cités."""

from __future__ import annotations

import re
from typing import Optional

from .language import script_errors, to_french
from .orientation import asks_facts, is_orientation_advice
from .orientation_rules import read_exclusions, target_specialty, target_tracks
from .services import normalize

_LABELS = {
    "prepa": ("Cycle préparatoire", "du cycle préparatoire", "the preparatory cycle"),
    "licence_info": ("Licence en informatique", "de la licence en informatique", "the computer science bachelor"),
    "licence_tech": ("Licences technologiques", "des licences technologiques", "the technology bachelors"),
    "health": ("Licence en sciences infirmières", "de la licence en sciences infirmières", "the nursing bachelor"),
    "architecture": ("Architecture", "de la formation en architecture", "the architecture program"),
    "business": ("Licences en business et management (ISB)", "des formations de l'ISB", "the ISB programs"),
    "engineering": ("Cycle ingénieur", "du cycle ingénieur", "the engineering cycle"),
    "master": ("Mastère", "du mastère", "the master's program"),
    "licence": ("Licence", "de la licence", "the bachelor"),
}
_SPECIALTY_NAMES = {
    "civil": "génie civil", "mecanique": "génie mécanique", "industriel": "génie industriel",
    "procedes": "génie des procédés", "informatique": "génie informatique",
}
SPECIALTY_DEPT = {"civil": "civil", "mecanique": "meca", "industriel": "indus", "procedes": "procedes", "informatique": "tic"}
_TRACK_PLACE = {  # Département et niveau des passages de chaque formation.
    "prepa": ("prepa", ""), "licence_info": ("tic", "licence"), "licence_tech": ("lictech", ""),
    "health": ("i2s", ""), "architecture": ("archi", ""), "engineering": (None, "cycle ingenieur"),
    "master": (None, "master"),
}


# ── Formation concernée ─────────────────────────────────────────────────────

def question_tracks(question: str) -> set[str]:
    return target_tracks(normalize(question))


def _label(tracks: set[str], text: str) -> str:
    if "licence" in tracks:
        return _LABELS["licence"][0]
    specialty = target_specialty(normalize(text)) if "engineering" in tracks else None
    return " et ".join(
        _LABELS[track][0] + (f" en {_SPECIALTY_NAMES[specialty]}" if track == "engineering" and specialty else "")
        for track in _LABELS if track in tracks
    )


def _covers(document, track: str, specialty: Optional[str]) -> bool:
    metadata = document.metadata
    department, level = metadata.get("dept"), normalize(metadata.get("niveau", ""))
    if track == "business":
        return str(metadata.get("id", "")).startswith("ISB")
    if track == "engineering" and specialty:
        return department == SPECIALTY_DEPT[specialty] and level.startswith("cycle ingenieur")
    wanted, wanted_level = _TRACK_PLACE.get(track, (None, "licence"))
    if track == "master":
        return bool(re.search(r"\bmaste", level))
    return (not wanted or department == wanted) and level.startswith(wanted_level)


def formation_documents(question: str, documents: list) -> list:
    """Passages qui portent sur les formations nommées dans la question."""
    tracks = question_tracks(question)
    specialty = target_specialty(normalize(question))
    return [d for d in documents if any(_covers(d, track, specialty) for track in tracks)]


def same_formation(question: str, documents: list) -> list:
    """Écarte les passages d'une autre formation ; garde tout si aucune n'est nommée."""
    concerned = formation_documents(question, documents)
    if not concerned:
        return documents
    tracks = question_tracks(question)
    isb_only, health_only = tracks == {"business"}, tracks == {"health"}

    def general(document):
        # Admission, frais et contacts communs à l'établissement.
        if document.metadata.get("dept") != "general":
            return False
        isb = str(document.metadata.get("id", "")).startswith("ISB")
        return not isb and not isb_only and not health_only

    return [d for d in documents if d in concerned or general(d)]


# ── Question de suite ───────────────────────────────────────────────────────

_DEPENDENT = re.compile(
    r"^\s*(?:et|and|what about)\b|\b(?:elles?|ils?|ca|cela|celle-ci|celui-ci|it|this one)\b"
    r"|\b(?:cette|ce|this|that) (?:formation|licence|cycle|diplome|filiere|parcours|programme?|degree)\b"
)
_IMPERSONAL = re.compile(r"\b(?:faut|a-t|est|existe-t|y a-t)[- ]il\b|\bil (?:faut|y a|est|existe)\b|\bqu'?il\b")


def _depends_on_history(question: str) -> bool:
    text = _IMPERSONAL.sub(" ", normalize(question))
    return bool(_DEPENDENT.search(text)) or asks_facts(question) and len(re.findall(r"\w+", text)) <= 3


def resolve_follow_up(question: str, history: list[dict]) -> Optional[str]:
    """« et elle dure combien de temps ? » → même question, avec la formation en cours."""
    if question_tracks(question) or re.search(r"\b(?:iit|isb|isa)\b", normalize(question)):
        return None
    if not _depends_on_history(question):
        return None
    advice_reply = None
    for message in reversed(history or []):
        text = message["text"]
        if message["sender"] != "user":
            advice_reply = text
            continue
        refused, rest = read_exclusions(text)
        tracks = target_tracks(rest)
        if tracks:
            return f"{_label(tracks, rest)} : {question}"
        if is_orientation_advice(text):
            # La formation en cours est celle que le conseil vient de proposer.
            first = re.split(r"[.\n:]", advice_reply or "")[0]
            tracks = question_tracks(first) - refused.tracks
            return f"{_label(tracks, first)} : {question}" if len(tracks) == 1 else None
    return None


# ── Hors sujet ──────────────────────────────────────────────────────────────

_DOMAIN = re.compile(
    r"\b(?:iit|isb|isa|2i2s|smartcampus|sfax|univers\w*|ecoles?|instituts?|etabliss\w*|facult\w*|campus|etud\w*|"
    r"formations?|filieres?|specialit\w*|parcours|licences?|lic\w*nce|masters?|masteres?|mba|prepa\w*|ingenie\w*|cycles?|"
    r"diplom\w*|bacs?|bacheliers?|baccalaureat|modules?|matieres?|cours|semestres?|credits?|stages?|examens?|notes?|"
    r"moyenne|admissions?|admis\w*|inscri\w*|preinscri\w*|candidat\w*|dossiers?|entretiens?|rentree|calendrier|frais|tarifs?|"
    r"bourses?|pay\w*|paiement|cout\w*|prix|duree|debouche\w*|metiers?|carrieres?|emplois?|travail\w*|salaires?|"
    r"reglement|absences?|discipline|contacts?|telephone|mail|email|adresse|horaires?|foyers?|logement|hebergement|"
    r"residence|manger|restaura\w*|resto\w*|cantine|buvette|transport|bus|parking|garer|internet|ambiance|moudir\w*|bibliotheque|clubs?|sports?|activites?|"
    r"laborato\w*|labos?|wifi|langues?|anglais|francais|etranger|echanges?|visa|equivalence|accredit\w*|labels?|partenari\w*|"
    r"enseign\w*|professeurs?|profs?|enca\w*|directeur|orient\w*|choisir|conseil\w*|handicap\w*|"
    r"schools?|stud\w*|degrees?|bachelors?|courses?|programs?|fees?|costs?|tuition|scholarships?|appl\w*|enrol\w*|"
    r"register|housing|dorms?|careers?|jobs?|internships?|requirements?|deadlines?|exams?|grades?)\b"
)
_DOUBT = re.compile(
    r"^\W*(?:bonjour|bonsoir|salut|salam|salem|aslema|ahla|coucou|hello|hi|hey|merci|thanks?|thank you|ok|d'accord|au revoir|bye)\b"
    r"|[؀-ۿ]|\b[a-z]*[a-z][2-9][a-z]+\b|\b[2-9][a-z]{2,}\w*\b"
    r"|\b(?:chnou\w*|chn[iy]a|kif\w*|kad\w*ch|win|wa9t\w*|famm?a|chkoun|nheb|n7eb|najem|najm\w*|mta\w*|barcha|behi)\b"
)
_OFF_TOPIC = re.compile(
    r"\b(?:capital(?:e|s)? (?:de|du|des|of)|meteo|weather|coupe du monde|world cup|ligue des champions|"
    r"blagues?|jokes?|recettes? de|recipe|horoscope|president (?:de la|du|des|of)|bitcoin|"
    r"traduis|poeme|poem|chansons?|films?)\b"
)
_STOP_WORDS = frozenset(
    "quel quelle quels quelles quoi comment pourquoi quand combien est-ce avec sans dans pour cette leur leurs votre vous "
    "nous elle elles sont etre avoir fait faire peux peut puis dois veux voudrais plus moins tres bien aussi alors donc "
    "gagne what which when where does will would should could have much many long this that there from with your please "
    "about raconte-moi dites dire donne donner donnez savoir temps chose choses exactement encore toujours".split()
)


def is_off_topic(question: str, vocabulary: set[str]) -> bool:
    """Vrai si rien ne relie la question aux études. En cas de doute, la recherche est faite."""
    text = normalize(question)
    if _DOMAIN.search(text) or question_tracks(question) or is_orientation_advice(question):
        return False
    if _OFF_TOPIC.search(text):
        return True
    if _DOUBT.search(text):
        return False
    words = [w for w in re.findall(r"[^\W\d_]+", text) if len(w) >= 4 and w not in _STOP_WORDS]
    return bool(words) and not any(word in vocabulary for word in words)


# ── Durée non publiée ───────────────────────────────────────────────────────

_ASKS_DURATION = re.compile(
    r"\b(?:duree|dure|durent|how long|combien d.?annees|nombre d.?annees|combien de temps|en combien d)\b"
)
_OTHER_DURATION = re.compile(r"\b(?:stages?|frais|pay\w*|inscri\w*|reponse|admission|internship|examens?|entretien)\b")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def missing_duration(question: str, documents: list, language: str) -> Optional[tuple[str, list]]:
    """Réponse claire quand aucun passage ne publie la durée de la formation demandée."""
    text = normalize(question)
    tracks = question_tracks(question)
    if len(tracks) != 1 or not _ASKS_DURATION.search(text) or _OTHER_DURATION.search(text):
        return None
    concerned = formation_documents(question, documents)
    if not concerned or any(unit == "an" for d in concerned for _, unit in _quantities(d.page_content)):
        return None
    track = next(iter(tracks))
    name = _LABELS[track][2 if language == "en" else 1]
    specialty = target_specialty(text) if track == "engineering" else None
    if specialty and language != "en":
        name += f" en {_SPECIALTY_NAMES[specialty]}"
    silent = [d for d in concerned if "non indiquee" in normalize(d.page_content)] or concerned
    departments = {d.metadata.get("dept") for d in concerned}
    contact = "info@iit.tn" if len(departments) > 1 else next((m[0] for d in [*silent, *concerned] if (m := _EMAIL.search(d.page_content))), None)
    if language == "en":
        reply = f"The duration of {name} is not given in our documents."
        return reply + (f" To confirm it, contact {contact}." if contact else ""), silent[:1]
    reply = f"La durée {name} n'est pas indiquée dans nos documents."
    return reply + (f" Pour la confirmer, contactez {contact}." if contact else ""), silent[:1]


# ── Faits cités dans une réponse ────────────────────────────────────────────

_NUMBER_WORDS = {
    word: str(value) for value, words in enumerate((
        ("un", "une", "one"), ("deux", "two"), ("trois", "three"), ("quatre", "four"), ("cinq", "five"),
        ("six",), ("sept", "seven"), ("huit", "eight"), ("neuf", "nine"), ("dix", "ten"),
    ), start=1) for word in words
}
_UNITS = {
    "an": r"ans?\b|annees?\b|years?\b", "mois": r"mois\b|months?\b", "semestre": r"semestres?\b|semesters?\b",
    "dt": r"dt\b|dinars?\b|tnd\b", "eur": r"€|euros?\b|eur\b", "%": r"%",
}
_NUMBER = r"\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?!\d)|\d+(?:[.,]\d+)?"
_CITATION = re.compile(r"\[\s*(?:[^\W\d_]+\s+)?([A-Z0-9]{2,8}-\d{3,}(?:-\d+)?(?:\s*[,;]\s*[A-Z0-9]{2,8}-\d{3,}(?:-\d+)?)*)\s*\]")


def _with_digits(text: str) -> str:
    text = normalize(text)
    return re.sub(
        rf"\b({'|'.join(_NUMBER_WORDS)})(?= (?:{'|'.join(_UNITS.values())}))",
        lambda match: _NUMBER_WORDS[match[1]], text,
    )


def _value(number: str) -> str:
    number = re.sub(r"\s", "", number).replace(",", ".")
    return f"{float(number):g}" if number.count(".") <= 1 else number


def _quantities(text: str) -> set[tuple[str, str]]:
    """Nombres suivis d'une unité : « 667 DT », « trois ans »."""
    text = _with_digits(text)
    return {
        (_value(match[1]), unit)
        for unit, pattern in _UNITS.items()
        for match in re.finditer(rf"(?<![\w.,])({_NUMBER})\s*(?:{pattern})", text)
    }


def _numbers(text: str) -> set[str]:
    text = _EMAIL.sub(" ", _with_digits(text))
    # « 1. », « 2) » en début de ligne et « 2e année » ne sont pas des faits chiffrés.
    text = re.sub(r"(?m)^\s*\d+[.)]\s", " ", text)
    return {_value(n) for n in re.findall(rf"(?<![\w.,/-])({_NUMBER})(?![\w-])", text)}


_ISB_PROGRAMS = {
    "LBA": r"\blba\b|administration des affaires", "MBA": r"\bmba\b", "finance": r"\bfinance\b",
    "droit": r"\bdroit\b", "marketing": r"\bmarketing\b",
}
_ENGLISH = re.compile(r"\b(?:en|in) (?:anglais|english)\b|\benglish-taught\b")


def _isb_errors(answer: str, question: str, sources: str) -> list[str]:
    """Une durée ou une langue de l'ISB ne vaut que pour le programme auquel elle est rattachée."""
    answer = _with_digits(answer)
    entries = [
        part for bullet in _with_digits(sources).split("•") for part in re.split(r"\.\s", bullet)
        if any(re.search(p, part) for p in _ISB_PROGRAMS.values())
    ]
    if not entries:
        return []
    named = {k for text in (answer, normalize(question)) for k, p in _ISB_PROGRAMS.items() if re.search(p, text)}
    concerned = " ".join(e for e in entries if any(re.search(_ISB_PROGRAMS[k], e) for k in named))
    errors = [
        f"« {number} {unit}s » n'est pas indiqué pour ce programme de l'ISB"
        for number, unit in sorted(_quantities(answer)) if unit == "an" and (number, unit) not in _quantities(concerned)
    ]
    if _ENGLISH.search(answer) and not _ENGLISH.search(concerned):
        errors.append("les cours en anglais ne sont pas indiqués pour ce programme de l'ISB")
    return errors


def isb_language_errors(answer: str, sources: str) -> list[str]:
    """Pour un conseil : langue des cours attribuée au mauvais programme de l'ISB."""
    return [error for error in _isb_errors(answer, "", sources) if "anglais" in error]


def fact_errors(answer: str, question: str, documents: list) -> list[str]:
    """Chiffres et adresses absents des passages de la formation demandée."""
    wrong_script = script_errors(answer)
    answer = to_french(_CITATION.sub(" ", answer))
    documents = same_formation(question, documents)
    sources = "\n".join(d.page_content for d in documents)
    known = _quantities(sources) | _quantities(question)
    errors = wrong_script + [f"« {n} {unit} » est absent des sources" for n, unit in sorted(_quantities(answer) - known)]
    errors += [
        f"le nombre {n} est absent des sources"
        for n in sorted(_numbers(answer) - _numbers(sources) - _numbers(question) - {n for n, _ in _quantities(answer)})
    ]
    allowed = {m.lower() for m in _EMAIL.findall(sources)} | OFFICIAL_CONTACTS
    errors += [f"l'adresse {m} est absente des sources" for m in _EMAIL.findall(answer) if m.lower().rstrip(".") not in allowed]
    if question_tracks(question) in ({"business"}, {"master"}):
        errors += _isb_errors(answer, question, sources)
    return errors


OFFICIAL_CONTACTS = {"info@iit.tn", "info@isb.ens.tn", "contact@2i2s.tn"}
_UNKNOWN = re.compile(
    r"\bje ne sais pas\b|\bi (?:do not|don't) know\b"
    r"|\b(?:non (?:precise|indique|mentionne)|pas (?:precise|indique|mentionne|disponible))\w*\b.{0,30}\b(?:sources|documents|contexte)\b"
    r"|\bnot (?:specified|mentioned|available)\b"
)


def is_unknown(answer: str) -> bool:
    """La réponse dit seulement que l'information manque."""
    text = normalize(to_french(_CITATION.sub("", answer))).strip()
    return not text or len(text) < 160 and bool(_UNKNOWN.search(text)) and not _numbers(text)


def cited_sources(answer: str, documents: list) -> tuple[str, list]:
    """Sources réellement utilisées, et réponse sans identifiant inventé."""
    known = {d.metadata["id"]: d for d in documents}
    cited = []

    def keep(match):
        ids = [i for i in re.split(r"\s*[,;]\s*", match[1]) if i in known]
        cited.extend(ids)
        return f"[{', '.join(ids)}]" if ids else ""

    answer = re.sub(r"[ \t]+(?=\n|$)", "", _CITATION.sub(keep, answer)).strip()
    if cited:
        return answer, [known[i] for i in dict.fromkeys(cited)]
    # Pas de citation : le passage qui contient les chiffres, sinon le plus proche du texte.
    facts, mails = _quantities(answer) or _numbers(answer), {m.lower() for m in _EMAIL.findall(answer)}
    words = {w for w in re.findall(r"\w{4,}", normalize(answer))}

    def support(document):
        text = document.page_content
        values = _quantities(text) if _quantities(answer) else _numbers(text)
        return (
            len(facts & values) + sum(mail in text.lower() for mail in mails),
            len(words & set(re.findall(r"\w{4,}", normalize(text)))),
        )

    return answer, [max(documents, key=support)] if documents else []
