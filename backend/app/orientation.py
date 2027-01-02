"""Catalogue tool and response formatting for personalized orientation."""

import re

from sqlalchemy.orm import Session

from .config import ORIENTATION_MAX_RECOMMENDATIONS
from .models import Profile, Program
from .language import message_language, to_french
from .orientation_rules import (
    NO_EXCLUSION,
    TRACKS,
    Exclusions,
    asks_specialty,
    evaluate_track,
    profile_from_text,
    program_institution,
    program_label,
    program_specialty,
    program_track,
    rank_programs_for,
    ranked_specialties,
    read_exclusions,
    target_specialty,
    target_tracks,
)
from .services import BAC_SECTIONS, SUBJECTS, normalize, preferred_city
from .studies import academic_results, studies_summary, study_level


ORIENTATION_REQUEST = re.compile(
    r"\b(?:orient(?:e|ez)[ -]moi|recommand\w*|conseill\w*|recommend\w*|sugg\w*|"
    r"my orientation|mon orientation|mon objectif|mon projet|mon cas|pour moi|for me|"
    r"(?:mon|my) (?:profil\w*|budget|niveau|bac)|(?:mes|my) (?:notes?|grades?|inter\w*|chances)|ma moyenne|"
    r"adapt\w*|correspond\w*|suitable|best fit|meilleur choix|compatib\w*|eligib\w*|choisir|choose|"
    r"puis[ -]je|peux[ -]je|je peux|can i|apres (?:le|mon) bac|(?:me|moi) propos\w*|propose[rz]?[ -]moi|"
    r"je (?:veux|voudrais|souhaite) (?:faire|integrer|devenir|etudier))\b"
)
PROGRAM_REQUEST = re.compile(
    r"\b(?:formation\w*|foramtion\w*|filiere\w*|program\w*|parcours|orientation|"
    r"licence\w*|prepa\w*|master\w*|mba|ingenierie|ingenieur\w*|genie|architect\w*|"
    r"infirm\w*|inferm\w*|isb|2i2s|cycle|etud\w*|"
    r"cursus|course\w*|degree\w*|stud(?:y|ies))\b"
)
# « d'après mes notes », « avec mes centres d'intérêt » : conseil même sans nom de formation.
PERSONAL_BASIS = re.compile(
    r"\b(?:selon|d.?apres|avec|vu|sur|suivant|en fonction de|par rapport a|based on|with|given)\b.{0,40}"
    r"\b(?:mes|mon|ma|my) (?:notes?|moyenne|profil\w*|resultats?|grades?|interests?|"
    r"(?:centres? )?(?:d.?\s?)?inter\w*)\b"
)
# « I want to work in… », « je veux travailler dans… » : conseil si un domaine est reconnu.
CAREER_GOAL = re.compile(
    r"\bi(?:'d| would)? (?:really )?(?:want|like|love|hope|plan|wish)(?: to (?:work|be|become|study|do|specialize|build|have)\b| (?!to\b|you\b))"
    r"|\binterested in\b|\bpassion\w*|\bwhat should i (?:study|do|choose)\b"
    r"|\bje (?:veux|voudrais|souhaite|aimerais) (?:bien )?(?:travailler|devenir|etre|faire|etudier|me specialiser)\b"
    r"|\bj'aime(?:rais)?\b(?! (?:savoir|connaitre|avoir))|\bje m'interesse\b"
)
SINGLE_CHOICE = re.compile(
    r"\b(?:un seul|une seule|le meilleur|la meilleure|meilleur choix|only one|single|the best)\b"
)
# Ces questions demandent des faits : elles restent traitées par les documents.
FACT_REQUEST = re.compile(
    r"\b(?:frais|cout\w*|prix|tarif\w*|combien|dure|durent|duree|modules?|contact\w*|adresse|telephone|"
    r"dates?|debouche\w*|documents?|dossier|bourses?|reglement|inscri\w*|pay(?:er|ement)|paiement|"
    r"conditions?|plan d.?etudes?|fees?|costs?|tuition|how long|deadline\w*)\b"
)


def is_orientation_request(message: str) -> bool:
    question = normalize(message)
    if question.strip(" ?!.") in {"orientation", "mon orientation", "mes recommandations", "my recommendations"}:
        return True
    if re.search(r"\b(?:orient(?:e|ez)[ -]moi|atteindre mon objectif)\b", question):
        return True
    if PERSONAL_BASIS.search(question):
        return True
    # « parcours X » seul est une demande d'information ; il faut viser une formation.
    if asks_specialty(question) and (target_tracks(question) or re.search(r"\bspe?c|\bsep", question)):
        return True
    if CAREER_GOAL.search(re.sub(r"[’`]", "'", question)) and target_tracks(question):
        return True
    return bool(PROGRAM_REQUEST.search(question) and ORIENTATION_REQUEST.search(question))


def asks_facts(message: str) -> bool:
    return bool(FACT_REQUEST.search(normalize(message)))


def is_orientation_advice(message: str) -> bool:
    """Conseil personnalisé, à traiter par les règles et non par le LLM."""
    if asks_facts(message):
        return False
    # « autre que 2i2s » suffit : refuser une formation, c'est en demander une autre.
    return is_orientation_request(message) or read_exclusions(message)[0] != NO_EXCLUSION


def conversation_exclusions(messages: list[str]) -> Exclusions:
    """Refus du candidat, valables jusqu'à ce qu'il redemande la formation."""
    exclusions = NO_EXCLUSION
    for message in messages:
        refused, rest = read_exclusions(message)
        if not asks_facts(message):
            exclusions = exclusions.without_requested(rest)
        exclusions = exclusions.union(refused)
    return exclusions


def consult_published_programs(
    db: Session, profile: Profile, exclusions: Exclusions = NO_EXCLUSION,
) -> dict:
    """Read published programmes and apply the candidate criteria and rules."""
    missing = [
        label for label, present in (
            ("section du bac", bool(profile.bac_section)),
            ("moyenne du bac", profile.bac_average is not None),
            ("notes par matière", bool(profile.subject_grades)),
        ) if not present
    ]
    has_profile = len(missing) < 3 or any((
        profile.interests, profile.goals, profile.study_duration,
        preferred_city(profile),
        profile.learning_style, profile.max_budget is not None,
        study_level(profile),
    ))
    programs = db.query(Program).filter_by(published=True).all()
    # Les anciens programmes de démonstration ne concurrencent pas les vrais.
    programs = [p for p in programs if not p.name.startswith("[Démo]")] or programs
    result = {
        "missing_profile_fields": missing, "recommendations": [], "excluded": [],
        "eligible": [], "profile": profile, "exclusions": exclusions,
    }
    if not programs:
        return {**result, "status": "catalogue_empty"}
    level = study_level(profile) or 0
    programs = [p for p in programs if not exclusions.refuses(p, program_track(p, level))]
    if not programs:
        return {**result, "status": "all_refused"}
    if not has_profile:
        return {**result, "status": "profile_required"}

    ranked = rank_programs_for(programs, profile)
    for program, match in ranked:
        match["specialties"] = ranked_specialties(program, match["track"], profile, exclusions)
        match["matching_keywords"] = [w for w in match["matching_keywords"] if not exclusions.mentioned_in(w)]
        # « (énergie, mécatronique) » : le nom ne doit pas citer une spécialité refusée.
        match["short_label"] = exclusions.mentioned_in(match["label"])
    eligible = [(program, match) for program, match in ranked if match["eligible"]]
    recommendations = eligible[:ORIENTATION_MAX_RECOMMENDATIONS]
    return {
        **result,
        "status": "ready" if recommendations else "no_match",
        "recommendations": recommendations,
        "eligible": eligible,
        "excluded": [(program, match) for program, match in ranked if not match["eligible"]],
    }


# Paires (français, anglais), indexées par le booléen ``english``.
FIRST_CYCLE_OVERVIEW = (
    "Après le bac, vous pouvez viser le cycle préparatoire, une licence (informatique, technologique, "
    "sciences infirmières, business) ou l’architecture. Le cycle d’ingénieur et le mastère viennent ensuite.",
    "After the baccalaureate you can aim for the preparatory cycle, a bachelor’s degree (computer science, "
    "technology, nursing, business) or architecture. Engineering and master’s degrees come later.",
)
ASK_PROFILE = (
    "Complétez Mon profil avec votre section, vos notes ou vos préférences pour obtenir des recommandations "
    "personnalisées, ou écrivez-moi ici votre section du bac, votre moyenne et vos notes principales "
    "(ex. « bac info, 14 de moyenne, 15 en info, 12 en maths »).",
    "Add your academic background, grades or preferences in My profile to receive personalized "
    "recommendations, or tell me here your baccalaureate section, average and main grades.",
)
# Formations de 1er cycle qui mènent à chaque formation de 2e cycle.
PATHS = {
    "engineering": ("prepa", "licence_info", "licence_tech"),
    "master": ("licence_info", "licence_tech", "licence", "business"),
}
ALL_REFUSED = (
    "Il ne reste aucune formation à vous proposer : vous avez écarté toutes celles qui sont publiées. "
    "Dites-moi laquelle vous accepteriez de reconsidérer.",
    "There is no program left to suggest: you ruled out every published one. "
    "Tell me which one you would be willing to reconsider.",
)
NONE_LEFT = (
    "Il ne reste aucune formation adaptée à votre profil, une fois écarté ce que vous ne voulez pas.",
    "No program that fits your profile is left once what you ruled out is removed.",
)
REFUSAL_NOTED = (
    "C’est noté : je ne vous proposerai pas ce que vous avez écarté.",
    "Noted: I will not suggest what you ruled out.",
)
NO_CHOICE = {"matches": [], "choices": {}, "institutions": {}, "refused": False, "single": False, "details": ""}
DISCLAIMER = (
    "Avis indicatif : l’établissement décide de l’admission.",
    "Scores are indicative. The institution makes the admission decision.",
)
STATUS_LABELS = {"recommended": ("recommandé", "recommended"), "possible": ("possible", "possible")}
TARGET_VERDICTS = {
    "recommended": ("Oui, ce choix correspond à votre profil :", "Yes, this choice fits your profile:"),
    "possible": (
        "C’est possible, mais votre profil reste à confirmer ou à renforcer :",
        "It is possible, but your profile needs confirming or strengthening:",
    ),
}


def _label(program: Program, match: dict, english: bool = False) -> str:
    label = program_label(program, match["track"], english)
    return label.split(" (")[0] if match["short_label"] else label


def _program_line(program: Program, match: dict, english: bool, profile=None) -> str:
    details = match["verdict"].text(english)
    if match["matching_keywords"]:
        name = "shared interests" if english else "affinités"
        details.append(f"{name} : {', '.join(match['matching_keywords'][:3])}")
    if program.annual_tuition is not None:
        details.append(f"{program.annual_tuition:g} {'TND/year' if english else 'DT/an'}")
    if program.duration_years is not None:
        unit = "year" if english else "an"
        details.append(f"{program.duration_years} {unit}{'s' if program.duration_years != 1 else ''}")
    specialties = match["specialties"] if profile else []
    if specialties and specialties[0][1]:
        name = "suggested specialization" if english else "spécialité conseillée"
        details.append(f"{name} : {specialties[0][0]}")
    label = _label(program, match, english)
    institution = program_institution(program, match["track"])
    status = STATUS_LABELS[match["recommendation"]][english]
    return f"• {label} ({institution}) — {status} : {' · '.join(details)}"


def _refusal_line(program: Program, match: dict, english: bool) -> str:
    if match["verdict"].status == "not_recommended":
        reasons = match["verdict"].text(english)
    elif english:
        reasons = ["outside the program criteria or your budget, duration or location preferences"]
    else:
        reasons = match["ineligibility_reasons"]
    return f"• {_label(program, match, english)} : {' ; '.join(reasons)}"


def _headline(profile, level: int, english: bool, single: bool = False) -> str:
    facts = []
    if level:
        facts.append(f"bac+{level}")
        facts += studies_summary(profile, english)
    else:
        if profile.bac_section:
            section = BAC_SECTIONS.get(profile.bac_section, profile.bac_section)
            facts.append(f"{section} baccalaureate" if english else f"bac {section}")
        if profile.bac_average is not None:
            facts.append(f"{'average' if english else 'moyenne'} {profile.bac_average:g}/20")
    suffix = f" ({', '.join(facts)})" if facts else ""
    if single:
        return f"{'The best choice for your profile' if english else 'Le meilleur choix pour votre profil'}{suffix} :"
    if english:
        return f"Published programs that fit your profile{suffix}:"
    return f"Formations adaptées à votre profil{suffix} :"


def grades_notice(saved, known, language: str) -> str:
    """Notes écrites dans le chat quand elles diffèrent du profil enregistré."""
    if saved is None or academic_results(known).studies:
        return ""
    before = {**(saved.subject_grades or {}), "": saved.bac_average}
    changed = {
        subject: grade for subject, grade in {"": known.bac_average, **(known.subject_grades or {})}.items()
        if grade is not None and grade != before.get(subject)
    }
    if not changed:
        return ""
    title, average, given, profile_name = {
        "en": ("Grades used", "Baccalaureate average", "given in the chat", "profile"),
    }.get(language, ("Notes utilisées", "Moyenne du bac", "donnée dans le chat", "profil"))
    parts = []
    for subject, grade in changed.items():
        old = before.get(subject)
        parts.append(
            f"{SUBJECTS.get(subject, subject) if subject else average} {grade:g}/20 "
            f"({given}{f' ; {profile_name} : {old:g}/20' if old is not None else ''})"
        )
    return f"{title} : {', '.join(parts)}."


def second_cycle_reason(track: str, profile, english: bool) -> str:
    """Première phrase d'un refus de 2e cycle, écrite par le code et non par le modèle."""
    needed = {
        "master": ("une licence", "a bachelor’s degree"),
        "engineering": ("un cycle préparatoire ou une licence", "a preparatory cycle or a bachelor’s degree"),
    }[track][english]
    name = {
        "master": ("un mastère ou un MBA", "a master’s degree or an MBA"),
        "engineering": ("le cycle d’ingénieur", "an engineering degree"),
    }[track][english]
    if english:
        return f"No, not at this stage: {name} first requires {needed}."
    return f"Non, pas à ce stade : {name} demande d’abord {needed}."


def second_cycle_notice(profile, target: str, language: str) -> str:
    """Rappel de la règle quand la question vise un 2e cycle encore inaccessible."""
    english = language == "en"
    for track in ("engineering", "master"):
        if track in target_tracks(target) and (study_level(profile) or 0) < TRACKS[track].min_level:
            reason = evaluate_track(track, profile).text(english)[0]
            return f"{'Not directly' if english else 'Non, pas directement'} — {TRACKS[track][english]} : {reason}."
    return ""


def _matching_target(items: list, targets: set[str], specialty: str | None) -> list:
    found = [
        (program, match) for program, match in items
        if match["track"] in targets
        # Après une prépa ou une licence, « informatique » vise le cycle ingénieur.
        or ("licence_info" in targets and program_specialty(program) == "informatique")
    ]
    precise = [item for item in found if program_specialty(item[0]) == specialty]
    return precise if specialty and precise else found


def _target_lines(
    result: dict, targets: set[str], specialty: str | None, english: bool, names_licence: bool = False,
) -> tuple[list, list, bool]:
    """Verdict sur la formation citée, formations à présenter ensuite, refus éventuel."""
    level = study_level(result["profile"]) or 0
    # « MBA à l'ISB », « master en informatique » : la demande porte sur le mastère.
    master_only = (
        "master" in targets and "licence" not in targets and level < TRACKS["master"].min_level
        and targets <= {"master", "business", "licence_info", "licence_tech"} and not names_licence
    )
    wanted = [] if master_only else _matching_target(result["eligible"], targets, specialty)
    if wanted:
        statuses = {match["recommendation"] for _program, match in wanted}
        status = "recommended" if "recommended" in statuses else "possible"
        return [TARGET_VERDICTS[status][english]], wanted[:ORIENTATION_MAX_RECOMMENDATIONS], False

    lines = ["Not at this stage:" if english else "Non, pas à ce stade :"]
    second_cycle = next((t for t in ("engineering", "master") if t in targets), None)
    if second_cycle and level < TRACKS[second_cycle].min_level:
        # Montrer le chemin vers l'objectif plutôt que toutes les spécialités refusées.
        reason = evaluate_track(second_cycle, result["profile"]).text(english)[0]
        lines.append(f"• {TRACKS[second_cycle][english]} : {reason}")
        path = [item for item in result["eligible"] if item[1]["track"] in PATHS[second_cycle]]
        path = [item for item in path if item[1]["track"] in targets] or path
        if path:
            lines.append("To get there, start with:" if english else "Pour y arriver, commencez par :")
            return lines, path[:ORIENTATION_MAX_RECOMMENDATIONS], True
        if result["recommendations"]:
            lines.append("What fits your profile today:" if english else "Ce qui vous correspond aujourd’hui :")
        return lines, result["recommendations"], True

    refused = _matching_target(result["excluded"], targets, specialty)
    if refused:
        lines += [_refusal_line(program, match, english) for program, match in refused[:2]]
    else:
        for track in sorted(targets)[:2]:
            verdict = evaluate_track(track, result["profile"])
            reasons = verdict.text(english) if verdict.status == "not_recommended" else [
                "no published program" if english else "aucune formation publiée"
            ]
            lines.append(f"• {TRACKS[track][english]} : {' ; '.join(reasons)}")
    if result["recommendations"]:
        lines.append("What fits your profile today:" if english else "Ce qui vous correspond aujourd’hui :")
    return lines, result["recommendations"], True


def _specialty_decision(result: dict, targets: set[str], english: bool) -> dict | None:
    """Spécialités de la formation visée, ou de la première recommandée."""
    items = _matching_target(result["eligible"], targets, None) if targets else result["eligible"]
    for program, match in items:
        specialties = match["specialties"]
        if not specialties:
            continue
        label = _label(program, match, english)
        institution = program_institution(program, match["track"])
        best = len(specialties[0][1])
        advised = [name for name, shared in specialties if best and len(shared) == best]
        title = f"Specializations of {label}" if english else f"Spécialités — {label}"
        details = [f"{title} ({institution}) :"]
        for name, shared in specialties:
            line = f"• {name}"
            if name in advised:
                line += " — suggested for you" if english else " — conseillée pour vous"
            if shared:
                line += f" ({'shared interests' if english else 'vos intérêts'} : {', '.join(shared[:4])})"
            details.append(line)
        lines = [*details, *match["verdict"].text(english)]
        if not best:
            lines.append(
                "Add your interests in My profile so I can suggest one." if english
                else "Ajoutez vos centres d’intérêt dans Mon profil pour que je vous en conseille une."
            )
        names = advised or [name for name, _shared in specialties]
        return {
            "reply": "\n".join([*lines, DISCLAIMER[english]]),
            "choices": {name: match["track"] for name in names},
            "institutions": {name: institution for name in names},
            "statuses": {name: match["recommendation"] for name in names},
            "matches": [(program, match)], "specialties": names,
            "refused": False, "single": False, "exact": True, "exclusions": result["exclusions"], "details": "\n".join(details),
        }
    return None


def orientation_decision(result: dict, language: str, target: str = "") -> dict:
    """Décision des règles ; ``target`` est la question normalisée.

    ``reply`` est une réponse complète, ``choices`` associe chaque formation que
    l'agent peut conseiller à son type, ``refused`` signale une demande refusée.
    """
    english = language == "en"
    if result["status"] == "catalogue_empty":
        return {**NO_CHOICE, "reply": (
            "There are currently no published programs." if english
            else "Aucune formation n’est publiée actuellement."
        )}
    exclusions = result["exclusions"]
    if result["status"] == "all_refused":
        return {**NO_CHOICE, "reply": ALL_REFUSED[english]}
    if result["status"] == "profile_required":
        # La présentation générale citerait la formation refusée.
        overview = REFUSAL_NOTED if exclusions != NO_EXCLUSION else FIRST_CYCLE_OVERVIEW
        return {**NO_CHOICE, "reply": f"{overview[english]}\n{ASK_PROFILE[english]}"}

    level = study_level(result["profile"])
    recommendations = result["recommendations"]
    targets = target_tracks(target) - exclusions.tracks
    if asks_specialty(target) and (decision := _specialty_decision(result, targets, english)):
        return decision
    single = bool(recommendations and SINGLE_CHOICE.search(target))
    refused_target = False
    if targets:
        lines, recommendations, refused_target = _target_lines(
            result, targets, target_specialty(target), english, bool(re.search(r"\blic\w+|\bbachelor", target)),
        )
    elif recommendations:
        lines = [_headline(result["profile"], level or 0, english, single)]
    elif exclusions != NO_EXCLUSION:
        lines = [NONE_LEFT[english]]
    else:
        lines = [
            "No published program meets your current criteria." if english
            else "Aucune formation publiée ne satisfait vos critères actuels."
        ]
    asked_track = next((t for t in ("engineering", "master", *sorted(targets)) if t in targets), None)
    if single:
        recommendations = recommendations[:1]
    program_lines = [_program_line(p, m, english, result["profile"]) for p, m in recommendations]
    lines += program_lines

    if not targets and not single:
        # Le 2e cycle est résumé en une phrase. Les refus dus au budget ou au campus
        # ne sont détaillés que s'il ne reste aucune formation à proposer.
        refused = [
            item for item in result["excluded"]
            if TRACKS[item[1]["track"]].min_level <= (level or 0)
            and (not recommendations or item[1]["verdict"].status == "not_recommended")
        ][:2]
        if refused:
            lines.append("Not advised for now:" if english else "Non conseillé pour le moment :")
            lines += [_refusal_line(program, match, english) for program, match in refused]
        if not level and not exclusions.tracks & {"engineering", "master"}:
            lines.append(
                "Engineering and master’s degrees are second-cycle programs, open after a preparatory "
                "cycle or a bachelor’s degree." if english else
                "Le cycle d’ingénieur et le mastère sont des formations de 2e cycle : ils viennent après "
                "une prépa ou une licence."
            )
    if level is None:
        lines.append(
            "Your level of study is not set, so I assumed you hold the baccalaureate." if english
            else "Votre niveau d’études n’est pas précisé : je considère que vous avez le bac."
        )
    if result["missing_profile_fields"] and not level:
        lines.append(
            "Complete your academic information to refine these suggestions." if english
            else f"Pour affiner, précisez : {', '.join(result['missing_profile_fields'])}."
        )
    summary = ", ".join(studies_summary(result["profile"], english))
    summary = f"{'Taken into account' if english else 'Pris en compte'} : {summary}." if summary else ""
    if summary and targets:
        lines.append(summary)
    lines.append(DISCLAIMER[english])
    # « Possible » n'est proposé à l'agent que si les intérêts y correspondent, ou à défaut.
    preferred = [
        (p, m) for p, m in recommendations
        if m["recommendation"] == "recommended" or m["matching_keywords"]
    ] or recommendations
    return {
        "reply": "\n".join(lines),
        "choices": {_label(p, m, english): m["track"] for p, m in preferred},
        "institutions": {
            _label(p, m, english): program_institution(p, m["track"]) for p, m in preferred
        },
        "statuses": {_label(p, m, english): m["recommendation"] for p, m in preferred},
        "refused": refused_target,
        "reason": second_cycle_reason(asked_track, result["profile"], english) if (
            refused_target and TRACKS[asked_track].min_level > (level or 0)
        ) else "",
        "asked_track": asked_track,
        "matches": recommendations,
        "single": single,
        "exclusions": exclusions,
        # Le code ajoute la liste complète : l'agent n'explique que son choix.
        "details": "\n\n".join(filter(None, (summary, "\n".join([
            "Programs open to you:" if english else "Formations possibles pour vous :", *program_lines,
        ]) if len(program_lines) > 1 and not refused_target else ""))),
    }


def best_program_line(result: dict, language: str) -> tuple[str, str]:
    """Nom et présentation de la première recommandation (vides si aucune)."""
    if not result["recommendations"]:
        return "", ""
    program, match = result["recommendations"][0]
    line = _program_line(program, match, language == "en")
    return f"{_label(program, match)} {program_institution(program, match['track'])}", line


def decide_orientation(
    db: Session, known, question: str, previous_messages: list[str] | None = None,
    exclusions: Exclusions | None = None,
) -> dict:
    """Décision des règles pour une question, avec le profil déjà complété.

    ``exclusions`` vient des messages d'origine quand ``question`` a pu être reformulée.
    """
    if exclusions is None:
        exclusions = conversation_exclusions([*(previous_messages or []), question])
    _, target = profile_from_text([read_exclusions(question)[1]])
    if asks_specialty(target) and not target_tracks(target):
        # « Quelle spécialité ? » porte sur la dernière formation dont on a parlé.
        previous = (normalize(text) for text in reversed(previous_messages or []))
        target = f"{target} {next((text for text in previous if target_tracks(text)), '')}"
    language = known.preferred_language or "fr"
    result = consult_published_programs(db, known, exclusions)
    return orientation_decision(result, language, target)


def answer_orientation_request(
    db: Session, profile: Profile | None, message: str,
    previous_messages: list[str] | None = None, exclusions: Exclusions | None = None,
) -> dict | None:
    """Conseil écrit par les règles seules, quand l'agent RAG n'est pas utilisé."""
    written, message = message, to_french(message)
    if not is_orientation_advice(message):
        return None
    previous_messages = [to_french(text) for text in previous_messages or []]
    known, _ = profile_from_text([*previous_messages, message], profile)
    language = known.preferred_language = message_language(written, known.preferred_language or "fr")
    reply = decide_orientation(db, known, message, previous_messages, exclusions)["reply"]
    return {
        "reply": "\n".join(filter(None, (reply, grades_notice(profile, known, language)))),
        "sources": [],
        "steps": ["consult_published_programs"],
        "mode": "orientation",
    }
