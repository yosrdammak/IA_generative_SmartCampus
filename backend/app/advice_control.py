"""Contrôle des conseils rédigés par ``agentic_rag`` : notes et formations citées.

Ce module n'appelle aucun modèle ; il compare le texte au profil et aux règles.
"""

import re

from .fact_control import isb_language_errors
from .language import script_errors
from .orientation_rules import TRACKS, evaluate_track, text_mentions_track
from .services import BAC_SECTIONS, SUBJECTS, normalize
from .studies import CONCOURS_AVERAGE, LICENCE_AVERAGE, LICENCE_YEARS, academic_results, rank_appreciation, rank_text, study_level

MAX_MESSAGE_CHARS = 1200

_CAUTION = re.compile(
    r"\b(?:non|pas|ni|deconseill\w*|inferieur\w*|insuffis\w*|faibles?|trop bas\w*|difficile\w*|evite\w*|"
    r"apres|ensuite|d.abord|avant|plus tard|poursui\w*|futur\w*|prepare\w*|mene\w*|vers|acces|acceder|2e cycle|"
    r"not|no|below|weak|after|later|before|then|toward\w*|first|lead\w*|prepares?)\b"
)
_PRAISE = re.compile(
    r"\b(?:solides?|excell\w*|maitrise\w*|fort(?:e|es|s)?|tres bon\w*|bon(?:ne|nes|s)?|atouts?|brillant\w*|strong|good|great)\b"
)
# Trop courants seuls : ils comptent quand la note faible est écrite dans la phrase.
_SUPPORT = re.compile(
    r"\b(?:capacites?|aptitudes?|competences?|base|correspond\w*|suggere\w*|montre\w*|demontre\w*|prouve\w*|confirme\w*|"
    r"ability|abilities|skills?|shows?|suggests?|fits?|matche?s?)\b"
)
# Mots qui présentent honnêtement une note comme une faiblesse.
_WEAKNESS = re.compile(
    r"\b(?:inferieur\w*|insuffis\w*|faibles?|trop bas\w*|difficile\w*|malgre|compens\w*|renforc\w*|amelior\w*|"
    r"travaill\w*|progress\w*|fragil\w*|deconseill\w*|limite\w*|lacunes?|pas|non|ni|"
    r"below|weak\w*|despite|improv\w*|strengthen\w*|compensat\w*|not)\b"
)
_IMPROVE = (
    r"\b(?:amelior\w*|renforc\w*|travaill\w*|improv\w*|strengthen\w*) "
    r"(?:(?:votre|vos|le|la|les|l'|your|en|d'|de|niveau|notes?|encore|davantage)\s*)*"
)
_IDEAL = re.compile(r"\b(?:parfait\w*|ideal\w*|fortement recommande\w*|est recommande\w*|perfect\w*|highly recommended)\b")
_PROMISE = re.compile(
    r"\b(?:vous etes|vous serez|you are|you're|you will be) (?:\w+ ){0,2}(?:eligibles?|admis\w*|accepte\w*|eligible|admitted|accepted)\b"
)
STRONG = 14
# Tutoiement, formules creuses et vocabulaire interne : (motif, consigne de correction).
_STYLE_ERRORS = (
    (re.compile(r"\b(?:tu|te|tes|ton|ta|toi)\b|\bt'"), "vouvoie le candidat"),
    (re.compile(r"choix autoris|formations autoris|regles d'orientation|dans la liste|les donnees"),
     "ne parle pas des règles ni de la liste reçue"),
    (re.compile(r"n'hesitez|bonne continuation|bienvenue|me contacter"), "supprime les formules creuses"),
)
_THRESHOLD = re.compile(r"\b(?:seuil|minimum|au moins|requis\w*|inferieur\w*|superieur\w*|sous|moins de|below|above|least)\b")
_ALIASES = {
    "mathematiques": ("math",), "svt": ("svt", "sciences exp"), "informatique": ("info",),
    "algo_prog": ("algo",), "physique": ("physi",), "sciences_biologiques": ("biolog",),
    "1re année": ("premiere annee", "first year"), "2e année": ("deuxieme annee", "second year"),
    "3e année": ("troisieme annee", "third year"),
}
# Mots qui jugent un rang et appréciations (``RANK_APPRECIATIONS``) qui les permettent.
_GOOD_RANKS = ("excellent", "très bien", "bien", "assez bien")
_RANK_WORDS = {
    **dict.fromkeys(("excellent",), _GOOD_RANKS[:1]),
    **dict.fromkeys(("tres bon", "very good", "great"), _GOOD_RANKS[:2]),
    **dict.fromkeys(("bon", "good", "solide", "strong", "atout", "point fort", "strength"), _GOOD_RANKS),
    **dict.fromkeys(("moyen",), ("moyen",)),
    **dict.fromkeys(("passable",), ("passable",)),
    **dict.fromkeys(("faible", "mauvais", "insuffisant", "weak"), ("passable", "faible")),
    # « Rang élevé » peut vouloir dire bon ou mauvais.
    **dict.fromkeys(("eleve", "high", "low"), ()),
}
_RANK, _RANK_WORD = r"(?:rang|classement|rank\w*)", "|".join(sorted(_RANK_WORDS, key=len, reverse=True))
_RANK_JUDGEMENT = re.compile(
    rf"\b(?P<before>{_RANK_WORD}) (?:entrance exam )?{_RANK}\b(?P<next>[^.;,)]{{0,25}})"
    rf"|\b{_RANK}\b(?P<gap>[^.;,)]{{0,40}}?),? ?\(?\b(?P<after>{_RANK_WORD})\b"
)
# « rang 40, bien » : appréciation recopiée juste après le rang.
_RANK_LABEL = re.compile(r"\brang(?: de)? (\d+)(?:, | \(| : )((?:tres |assez )?bien)\b")
_GENERIC_SUBJECTS = ("matiere", "science", "scientifi", "general", "cours", "bac")


def _subject_stems(grades: dict) -> list[tuple[str, float]]:
    stems = []
    for subject, grade in grades.items():
        words = re.findall(r"[a-z]{5,}", normalize(SUBJECTS.get(subject, subject)))
        words = [word for word in words if word not in {"sciences", "travaux", "pratique", "langue", "annee"}]
        # « UML », « Java » : une matière de master au nom court se cite en entier.
        words = words or [normalize(SUBJECTS.get(subject, subject))]
        stems += [(stem, grade) for stem in (*_ALIASES.get(subject, ()), *words)]
    return stems


def _nearest(stems, text: str, last: bool):
    """Matière citée la plus proche de la note, avant (``last``) ou après elle."""
    found = [(text.rfind(stem) if last else text.find(stem), stem, grade) for stem, grade in stems if stem in text]
    if not found:
        return None
    position = (max if last else min)(item[0] for item in found)
    return {grade for index, _stem, grade in found if index == position}


def _key_subjects(tracks) -> set[str]:
    return {subject for track in tracks for group in TRACKS[track].subjects for subject in group}


def _grade_errors(sentence: str, profile, tracks: set[str]) -> list[str]:
    """Note faible vantée, bonne note dépréciée ou note sans rapport avec la formation."""
    studies, _label, average, grades, _ranks = academic_results(profile)
    by_stem: dict[str, list[tuple[str, float]]] = {}
    for subject, grade in grades.items():
        for stem, _grade in _subject_stems({subject: grade}):
            by_stem.setdefault(stem, []).append((subject, grade))
    # « 10/20 en informatique » cite une matière, pas la licence en informatique.
    named = re.sub(r"(?:/\s*20|sur 20|out of 20) (?:en|in) \w+|\bnotes? (?:\w+ )?(?:en|in) \w+|\w+ \(\d[\d.,]*\s*/\s*20\)", " ", sentence)
    tracks = tracks | {track for track in TRACKS if track != "licence" and text_mentions_track(named, track)}
    keys = _key_subjects(tracks) & set(grades)
    errors = []
    sentence = re.sub(r"(\d),(\d)", r"\1.\2", sentence)
    if (
        studies and average is not None and average < 10 and not _WEAKNESS.search(sentence)
        and re.search(rf"\b{re.escape(f'{average:g}')}0?\s*(?:/\s*20|sur 20|out of 20)", sentence)
    ):
        errors.append(f"la moyenne de {average:g}/20 est à renforcer : dis-le, ou ne la cite pas")
    # « Avec 7/20 en maths, vous avez une bonne base » forme une seule idée.
    sentence = re.sub(r"\b((?:avec|grace|vu|with|thanks)\b[^,]*),", r"\1 ", sentence)
    for clause in re.split(r",|\b(?:mais|malgre|cependant|toutefois|tandis|bien que|meme si|but|although|despite)\b", sentence):
        cited = {stem: items for stem, items in by_stem.items() if stem in clause}
        graded = bool(re.search(r"/\s*20|sur 20|out of 20", clause))
        cautious = _WEAKNESS.search(clause)
        for stem, items in cited.items():
            best, lowest = max(grade for _, grade in items), min(grade for _, grade in items)
            if best < 10 and not cautious and (_PRAISE.search(clause) or graded and _SUPPORT.search(clause)):
                errors.append(f"« {stem} » ({best:g}/20) n'est pas un point fort")
            elif lowest >= STRONG and (
                re.search(_IMPROVE + stem, clause)
                or re.search(rf"{stem}\w*(?: \S+){{0,4}} (?:faible|insuffisante?|weak)\b", clause)
                or re.search(rf"\b(?:faible|weak) (?:niveau )?(?:en |in )?{stem}", clause)
            ):
                errors.append(f"« {stem} » ({lowest:g}/20) n'est pas un point faible")
        # Les matières de master sont libres : aucune n'est une matière clé connue.
        if graded and not cautious and not studies and (keys or average is not None):
            unrelated = [
                stem for stem, items in cited.items()
                if max(grade for _, grade in items) >= 10 and not any(subject in keys for subject, _ in items)
            ]
            if unrelated:
                errors.append(f"la note en « {unrelated[0]} » n'est pas un critère de cette formation : cite plutôt notes_a_citer")
    language = next((stem for stem in ("anglais", "francais", "arabe") if stem in sentence), None)
    if language in by_stem and re.search(r"\bamelior\w* cette langue\b", sentence):
        if min(grade for _, grade in by_stem[language]) >= STRONG:
            errors.append(f"« {language} » n'est pas un point faible")
    return errors


def citable_grades(profile, track: str) -> dict:
    """Notes qui comptent pour une formation : la moyenne et ses matières clés."""
    studies, label, average, grades, ranks = academic_results(profile)
    found, years = {}, [year for year in LICENCE_YEARS[:2] if year in grades]
    if label in ranks:
        found[f"concours ({studies})"] = rank_text(label, ranks[label])
    if average is not None and not years:
        found[label] = f"{average:g}/20 (moyenne générale, pas une note de matière)"
    for subject in years or sorted(set(grades) if studies else _key_subjects({track}) & set(grades)):
        rank = f" ({rank_text(label, ranks[subject])})" if subject in ranks else ""
        found[SUBJECTS.get(subject, subject)] = f"{grades[subject]:g}/20{rank}"
    if studies and profile.bac_average is not None:
        found["moyenne du bac"] = f"{profile.bac_average:g}/20"
    return found


def _rank_errors(text: str, label: str, ranks: dict) -> list[str]:
    """Rang inventé, ou jugé autrement que dans le tableau des appréciations."""
    errors = [
        f"le rang {rank} ne correspond à aucun rang du candidat"
        for rank in re.findall(r"\b(?:rang|rank(?:ed)?)\b[^.;\d]{0,12}(\d+)", text) if int(rank) not in ranks.values()
    ]
    judged = [(match[1], match[2], None) for match in _RANK_LABEL.finditer(text)]
    judged += [
        (match["next"] or match["gap"] or "", match["before"] or match["after"], _RANK_WORDS[match["before"] or match["after"]])
        for match in _RANK_JUDGEMENT.finditer(text)
    ]
    for context, word, allowed in judged:
        cited = {int(number) for number in re.findall(r"\d+", context)} & set(ranks.values())
        # Sans rang cité à côté, le jugement doit être vrai pour tous les rangs.
        for rank in cited or set(ranks.values()):
            appreciation = rank_appreciation(label, rank)
            if appreciation not in allowed if allowed is not None else normalize(appreciation) != word:
                errors.append(f"« {word} » ne convient pas : {rank_text(label, rank)}")
    return errors


def _studies_errors(text: str, studies: str, label: str, ranks: dict) -> list[str]:
    """Notes du bac citées après un parcours validé, rang inventé ou mal jugé."""
    errors = []
    if studies and re.search(r"\b(?:notes|resultats) (?:\w+ ){0,2}(?:du|au) bac\b|\bbaccalaureate grades\b", text):
        errors.append("du bac, ne cite que la moyenne : appuie-toi sur le parcours validé ensuite")
    return errors + _rank_errors(text, label, ranks)


def find_errors(message: str, profile, decision: dict, choice: str, documents: str = "") -> list[str]:
    """Erreurs factuelles du message, formulées pour que l'agent les corrige."""
    errors = script_errors(message)
    text = re.sub(r"[’`]", "'", normalize(message))
    studies, label, average, grades, ranks = academic_results(profile)
    subjects = _subject_stems(grades)
    stems = [*subjects]
    if average is not None:
        stems += [("moyenne", average), ("average", average)]
        if studies:
            stems.append(("concours", average))
    if studies and profile.bac_average is not None:
        stems += [("bac", profile.bac_average), ("baccalaureate", profile.bac_average)]
    known_numbers = {number.replace(",", ".") for number in re.findall(r"\d+(?:[.,]\d+)?", f"{decision['reply']} {documents}")}
    known_numbers |= {str(rank) for rank in ranks.values()}
    # « 2e année » devient « deuxieme annee » : son chiffre n'est pas une donnée.
    for number, word in (("1", "premiere"), ("2", "deuxieme"), ("3", "troisieme")):
        text = re.sub(rf"\b{number}(?:re|ere|e|eme|nde)? annee\b", f"{word} annee", text)
    errors += _studies_errors(text, studies, label, ranks)
    plain = re.sub(r"\b2i2s\b|\bbac\s*\+\s*\d|\b[12](?:er|e|eme|nd)\b|industries? 4[.,]0", " ", text)

    for sentence in re.split(r"[!?;\n]|\.(?!\d)", plain):
        previous_end = 0
        for match in re.finditer(r"(\d+(?:[.,]\d+)?)\s*(/\s*20|sur 20|out of 20)?", sentence):
            value = float(match[1].replace(",", "."))
            if not match[2]:
                if match[1].replace(",", ".") not in known_numbers:
                    errors.append(f"le chiffre {match[1]} n'existe pas dans les données")
                continue
            before, after = sentence[previous_end:match.start()], sentence[match.end():]
            previous_end = match.end()
            follows = re.match(r"\s*(?:en|in|de|d'|of|au|du)\s", after)
            owner = _nearest(stems, after, False) if follows else _nearest(stems, before, True)
            if owner is None:
                owner = _nearest(stems, before, True) if follows else _nearest(stems, after, False)
            is_threshold = value in (10, 13, 15) and _THRESHOLD.search(before)
            if not is_threshold and (owner is None or value not in owner):
                errors.append(f"la note {match[1]}/20 ne correspond à aucune note du candidat pour cette matière")

        for match in re.finditer(r"\bnotes? (?:[a-z]+ ){0,2}en ([a-z]+)", sentence):
            if not any(match[1].startswith(stem[:5]) for stem, _ in subjects) and not match[1].startswith(_GENERIC_SUBJECTS):
                errors.append(f"le candidat n'a pas de note en « {match[1]} »")
        errors += _grade_errors(sentence, profile, {decision["choices"][choice]} if choice in decision["choices"] else set())
        for track in TRACKS:
            if (
                track != "licence" and text_mentions_track(sentence, track)
                and evaluate_track(track, profile).status == "not_recommended"
                and not _CAUTION.search(sentence)
            ):
                errors.append(f"« {TRACKS[track].label_fr} » n'est pas autorisé pour ce candidat")

    if decision.get("statuses", {}).get(choice) == "possible" and _IDEAL.search(text):
        errors.append("cette formation est seulement possible, pas idéale : dis-le et indique ce qui reste à renforcer")
    if "@" in text:
        # Les documents reçus peuvent être ceux d'une autre formation.
        errors.append("ne donne aucune adresse e-mail")
    if _PROMISE.search(text):
        errors.append("ne dis pas que le candidat est éligible ou admis : l'établissement décide")
    if decision["choices"].get(choice) == "business":
        errors += isb_language_errors(message, documents)
    exclusions = decision.get("exclusions")
    if exclusions and exclusions.mentioned_in(text):
        errors.append("ne nomme pas ce que le candidat a refusé, même pour l'écarter")
    for pattern, advice in _STYLE_ERRORS:
        if pattern.search(text):
            errors.append(advice)
    # Une note faible de licence ou de concours n'a pas à être citée ; un rang suffit.
    ranked = bool(ranks and re.search(r"\b(?:rang|rank\w*)\b[^.;\d]{0,12}\d", text))
    if not ranked and any(not studies or grade >= 10 for _stem, grade in stems) and not re.search(r"/\s*20|sur 20|out of 20", text):
        errors.append("cite au moins une note réelle du candidat, avec sa matière")
    institution = decision["institutions"].get(choice, "").lower()
    cited = set(re.findall(r"\b(?:iit|isb|2i2s|isa)\b", text))
    if cited and institution not in cited:
        errors.append(f"l'établissement de cette formation est {institution.upper()}")
    chosen = decision["choices"].get(choice)
    if chosen is None:
        errors.append("le choix ne fait pas partie de « formations »")
    elif normalize(choice) not in normalize(message) and (
        decision.get("exact") or not text_mentions_track(text, chosen)
    ):
        errors.append(f"le message ne nomme pas la formation choisie : {choice}")
    says_no = re.match(r"\W*(?:non|no)\b", text)
    if decision["refused"] and not says_no:
        errors.append("commence par « Non » : la formation demandée n'est pas conseillée")
    if says_no and not decision["refused"]:
        errors.append("ne commence pas par « Non » : aucune formation demandée n'est refusée")
    if not 40 <= len(message) <= MAX_MESSAGE_CHARS:
        errors.append("la longueur doit être entre 50 et 110 mots")
    return list(dict.fromkeys(errors))


def profile_facts(profile, exclusions=None, tracks=()) -> dict:
    # Le modèle ne reçoit que les notes qui comptent pour les formations proposées.
    results = academic_results(profile)
    studies = results.studies
    keys, grades = _key_subjects(tracks), {} if studies else profile.subject_grades or {}
    if tracks and (profile.bac_average is not None or keys & set(grades)):
        grades = {subject: grade for subject, grade in grades.items() if subject in keys}
    interests = profile.interests
    if exclusions and interests:
        interests = ", ".join(part for part in interests.split(", ") if not exclusions.mentioned_in(part))

    # Notes de master (matières libres)
    master_grades = getattr(profile, "master_subject_grades", None) or {}

    facts = {
        "niveau": profile.academic_level or "bac (supposé)",
        "annees_validees_apres_le_bac": study_level(profile) or 0,
        "parcours_valide": studies,
        "section_du_bac": BAC_SECTIONS.get(profile.bac_section, profile.bac_section),
        "moyenne_du_bac": f"{profile.bac_average:g}/20" if profile.bac_average is not None else None,
        "notes_bac": {SUBJECTS.get(k, k): f"{g:g}/20" for k, g in grades.items()},
        # Licence
        "licence_filiere": getattr(profile, "degree_name", None),
        "licence_etablissement": getattr(profile, "institution", None),
        "licence_annee": getattr(profile, "degree_year", None),
        "licence_moyenne": f"{profile.degree_average:g}/20" if getattr(profile, "degree_average", None) is not None else None,
        "licence_par_annee": {
            year: ", ".join(filter(None, (
                f"{results.grades[year]:g}/20" if year in results.grades else "",
                rank_text(LICENCE_AVERAGE, results.ranks[year]) if year in results.ranks else "",
            ))) for year in LICENCE_YEARS if year in results.grades or year in results.ranks
        },
        # Master
        "master_filiere": getattr(profile, "master_name", None),
        "master_etablissement": getattr(profile, "master_institution", None),
        "master_annee": getattr(profile, "master_year", None),
        "master_moyenne": f"{profile.master_average:g}/20" if getattr(profile, "master_average", None) is not None else None,
        "master_notes": {k: f"{v:g}/20" for k, v in master_grades.items()} if master_grades else None,
        # Prépa
        "prepa_filiere": getattr(profile, "prepa_track", None),
        "prepa_annee_concours": getattr(profile, "concours_year", None),
        "prepa_moyenne_concours": f"{profile.concours_average:g}/20" if getattr(profile, "concours_average", None) is not None else None,
        "prepa_rang_concours": rank_text(CONCOURS_AVERAGE, profile.concours_rank) if getattr(profile, "concours_rank", None) else None,
        # Préférences
        "ville": getattr(profile, "city", None),
        "budget_max": getattr(profile, "max_budget", None),
        "duree_souhaitee": getattr(profile, "study_duration", None),
        "style_apprentissage": getattr(profile, "learning_style", None),
        "centres_d_interet": interests,
        "objectif": profile.goals,
    }
    return {key: value for key, value in facts.items() if value not in (None, "", {})}
