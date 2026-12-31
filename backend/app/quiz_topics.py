"""Formation visée et niveau du candidat, pour choisir les questions du QCM."""

import re
from types import SimpleNamespace
from typing import NamedTuple

from .orientation_rules import study_level
from .services import normalize


class Domain(NamedTuple):
    label: str
    family: str  # Socle du bac : clé de quiz_bank.BAC.
    keys: tuple  # Domaines de quiz_bank.DOMAIN_ITEMS ; "prepa" pour le cycle préparatoire.


# clé : (libellé, famille, mots reconnus dans la formation ou l'orientation)
DOMAINS = {
    "cyber": ("Réseaux et cybersécurité", "info", r"cyber|reseau|securite|\barsi\b"),
    "logiciel": ("Génie logiciel", "info", r"logiciel|developpe|\bweb\b|\bglid\b|programmation"),
    "data": ("Data et intelligence artificielle", "info", r"\bdata\b|donnees|intelligence artificielle|\bsdia\b|big data"),
    "embarque": ("Systèmes embarqués et IoT", "info", r"embarque|\biot\b|objets connectes"),
    "energie": ("Systèmes électriques et énergies renouvelables", "science", r"energie|electrique|\bseier\b|renouvelable"),
    "mecatronique": ("Mécatronique", "science", r"mecatronique|robotique|automatique"),
    "civil": ("Génie civil", "science", r"genie[ _]civil|construction|batiment|ponts"),
    "mecanique": ("Génie mécanique", "science", r"genie[ _]mecanique|mecanique"),
    "industriel": ("Génie industriel", "science", r"industri|production|logistique"),
    "procedes": ("Génie des procédés", "science", r"procedes?|chimi"),
    "sante": ("Sciences infirmières", "health", r"infirm|sante|\b2i2s\b|soins"),
    "architecture": ("Architecture", "architecture", r"architect|\bisa\b"),
    "marketing": ("Marketing", "business", r"marketing|relation client|distribution"),
    "business": ("Business et management", "business", r"\bisb\b|business|management|gestion|finance|banque|commerce|affaires|\bmba\b"),
    "droit": ("Droit des affaires", "business", r"\bdroit\b|juridique"),
    "prepa": ("Cycle préparatoire", "science", r"prepa|mathematiques|physique"),
}
# Formation générale sans spécialité : un mélange des domaines correspondants.
GENERAL = (
    (r"informatique|\btic\b|numerique|cloud|devops", "Informatique", "info", ("logiciel", "cyber", "data", "embarque")),
    (r"licences?[ _]technologiques?", "Licences technologiques", "science", ("energie", "mecatronique")),
)


def quiz_level(profile: dict) -> str:
    """« bac », « prepa », « licence » ou « master » ; bac si le niveau est inconnu."""
    years = study_level(SimpleNamespace(
        academic_level=profile.get("academic_level"), bac_year=profile.get("bac_year"),
    )) or 0
    if years == 0:
        return "bac"
    if years >= 4:
        return "master"
    return "prepa" if "prepa" in normalize(profile["academic_level"]) else "licence"


def _find(text: str | None) -> Domain | None:
    """Domaine cité en premier dans un texte."""
    # « Non, le cycle préparatoire… » : la formation refusée n'est pas celle visée.
    text = re.sub(r"^\W*non\b[^.\n]*[.\n]", "", normalize(text or "").replace("_", " "))
    found = [
        (match.start(), Domain(label, family, (key,)))
        for key, (label, family, pattern) in DOMAINS.items() if (match := re.search(pattern, text))
    ]
    for pattern, label, family, keys in GENERAL:
        # Une spécialité précise de la même famille l'emporte sur le nom général.
        if (match := re.search(pattern, text)) and all(item[1].family != family for item in found):
            found.append((match.start(), Domain(label, family, keys)))
    return min(found)[1] if found else None


def find_domain(orientation: str, formation: str | None, other_texts: list[str]) -> Domain | None:
    """La filière choisie décide ; le texte libre ne fait que préciser sa spécialité."""
    wanted, selected = _find(orientation), _find(formation)
    if selected:
        refines = wanted and (
            wanted.keys[0] in selected.keys or selected.keys == ("business",) and wanted.family == "business"
        )
        return wanted if refines else selected
    return wanted or next((domain for text in other_texts if (domain := _find(text))), None)
