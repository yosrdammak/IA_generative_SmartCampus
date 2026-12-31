"""Agent QCM : choisit des questions techniques selon la formation et le niveau.

Les questions viennent de ``quiz_bank`` et non du modèle local, dont les corrigés étaient
trop souvent faux pour un score transmis à l'administration.
"""

import random

from .config import QUIZ_QUESTIONS_COUNT
from .quiz_bank import BAC, DIFFICULTIES, DOMAIN_ITEMS, PREPA, Item, build
from .quiz_topics import Domain, find_domain, quiz_level

DOMAIN_QUESTIONS_AFTER_BAC = 4
DOMAIN_QUESTIONS_IN_PREPA = 3
# Spécialités de l'ISB, complétées par des questions générales de gestion.
_COMPLEMENT = {"marketing": "business", "droit": "business"}
_LEVEL_ORDER = {"licence": "LB", "master": "MLB"}


class QuizAgentError(RuntimeError):
    """Le QCM demandé ne peut pas être constitué."""


def _pick(domain: Domain, levels: str, rng: random.Random) -> list[Item]:
    """Questions du domaine, par niveau préféré puis en alternant ses spécialités."""
    picked = []
    for level in levels:
        groups = [[item for item in DOMAIN_ITEMS[key] if item.level == level] for key in domain.keys]
        for group in groups:
            rng.shuffle(group)
        rng.shuffle(groups)
        for position in range(max(map(len, groups))):
            picked.extend(group[position] for group in groups if position < len(group))
    return picked


def select_items(domain: Domain | None, level: str, count: int, rng: random.Random) -> list[Item]:
    general = list(PREPA)
    rng.shuffle(general)
    if domain is None or domain.keys == ("prepa",):
        if level == "bac":
            general = rng.sample(BAC["science"], len(BAC["science"]))
        return general[:count]
    if level == "bac":
        base = BAC[domain.family]
        own = _pick(domain, "B", rng)[:DOMAIN_QUESTIONS_AFTER_BAC]
        return [*own, *rng.sample(base, len(base))][:count]
    if level == "prepa" and domain.family in ("info", "science"):
        return [*_pick(domain, "B", rng)[:DOMAIN_QUESTIONS_IN_PREPA], *general][:count]
    levels = _LEVEL_ORDER.get(level, "LB")
    items = _pick(domain, levels, rng)
    if complement := _COMPLEMENT.get(domain.keys[0]):
        items += _pick(Domain("", "business", (complement,)), levels, rng)
    return items[:count]


class PersonalizedQuizAgent:
    def generate_questions(
        self,
        orientation: str,
        profile: dict,
        conversation_context: list[str] | None = None,
        formation: str | None = None,
        rng: random.Random | None = None,
    ) -> list[dict]:
        rng = rng or random.Random()
        domain = find_domain(orientation, formation, [
            *reversed(conversation_context or []), profile.get("interests"), profile.get("goals"),
        ])
        items = select_items(domain, quiz_level(profile), QUIZ_QUESTIONS_COUNT, rng)
        if len(items) < QUIZ_QUESTIONS_COUNT:
            raise QuizAgentError("Pas assez de questions pour cette formation.")
        items.sort(key=lambda item: list(DIFFICULTIES).index(item.level))
        return [build(item, rng) for item in items]
