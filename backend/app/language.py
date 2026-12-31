"""Langue du message, lecture de l'arabe et de l'arabizi par les règles d'orientation."""

from __future__ import annotations

import re

from .services import normalize

_ARABIC_WORD = re.compile(r"[ء-ي]{2,}")
_ENGLISH_WORDS = frozenset(
    "the what how is are am i want to my of which can do does study work become would like not and long much it "
    "should could with about at there when where who you your have an tell please thanks thank hello".split()
)
_FRENCH_WORDS = frozenset(
    "le la les un une des du je tu vous nous est sont et ou que quel quelle quels quelles pour en dans avec mes mon ma "
    "bonjour merci salut pas ne combien veux au aux il elle ce cette sur qui quoi puis moi me ai donne".split()
)
_TUNISIAN = re.compile(r"\b(?:chnou\w*|chn[iy]a|kif\w*|nheb|najem|famm?a|mta\w*|[a-z]+[23579][a-z]+|[379][a-z]{2,}\w*)\b")


# La réponse est toujours en français ou en anglais, même à une question en arabe ou en arabizi.
WRONG_SCRIPT = "la réponse doit être écrite en français ou en anglais, jamais en arabe"


def script_errors(answer: str) -> list[str]:
    return [WRONG_SCRIPT] if _ARABIC_WORD.search(answer) else []


def message_language(text: str, default: str = "fr") -> str:
    """Langue de la réponse, français ou anglais ; celle du profil si le message est trop court."""
    if _ARABIC_WORD.search(text):
        return "fr"
    text = normalize(text)
    words = re.findall(r"[a-z]+", text)
    english = len({w for w in words if w in _ENGLISH_WORDS})
    french = len({w for w in words if w in _FRENCH_WORDS})
    if _TUNISIAN.search(text):
        return "fr"
    if english > french and english >= 2:
        return "en"
    return "fr" if french and french >= english else default


# Mots arabes utiles aux règles → mots français qu'elles savent lire. L'ordre compte :
# les expressions précises passent avant les mots courts.
_ARTICLE = r"(?<![ء-ي])[وف]?(?:بال|كال|لل|ال|ب|ل)?"
_GLOSSARY = tuple(
    (re.compile((_ARTICLE if prefixed else r"(?<![ء-ي])[وف]?") + rf"(?:{arabic})(?![ء-ي])"), f" {french} ")
    for prefixed, arabic, french in (
        (True, r"عاصمة", "capitale de"), (False, r"مرحبا|اهلا|السلام عليكم|سلام", "bonjour"), (False, r"شكرا", "merci"),
        # Refus, envies et demandes de conseil.
        (False, r"(?:لا|ما|لن|مش|موش) ?(?:اريد|ارغب|احب|نحب|نحبش|احبذ|يعجبني|يعجبنيش|تعجبني)(?: في)?(?: ان)?", "je ne veux pas"),
        (False, r"(?:باستثناء|ما عدا|ماعدا|عدا|سوى|غير)", "sauf"),
        (False, r"(?:اريد|ارغب|احب|نحب|اود|اتمنى)(?: في)?(?: ان)?", "je veux faire"),
        (False, r"(?:تنصحني|تنصحونني|تنصحوني|انصحني|انصحوني|تقترح|اقترح|اقترحوا|تنصح)", "conseillez-moi quelle formation"),
        (False, r"(?:هل )?(?:يمكنني|استطيع|بامكاني|نجم|ننجم)", "puis-je"),
        # Derja parlée : verbes d'intention et mots français transcrits en lettres arabes.
        (False, r"(?:نولي|ندخل|نعمل)", ""),
        (True, r"انفورماتيك", "informatique"), (True, r"بريبا", "prepa"), (True, r"فرملي(?:ة)?", "infirmier"),
        (False, r"ب?قداش", "combien"), (True, r"تتكلف|يتكلف|سوم", "frais"),
        # Formations.
        (True, r"هندسه معماريه|هندسة (?:ال)?معمارية|معمار(?:ية|ي)?", "architecture"),
        (True, r"هندسة (?:ال)?مدنية", "genie civil"), (True, r"هندسة (?:ال)?ميكانيكية", "genie mecanique"),
        (True, r"هندسة (?:ال)?صناعية", "genie industriel"),
        (True, r"هندسة|مهندس(?:ة|ا)?", "ingenieur"),
        (True, r"(?:مرحلة |دراسات |سنة )?(?:ال)?تحضيرية?", "prepa"),
        (True, r"ماجستير|ماستر", "master"), (True, r"اجازة|ليسانس", "licence"),
        (True, r"اعلامية|معلوماتية|حاسوب|برمجة|برمجيات", "informatique"),
        (True, r"ذكاء (?:ال)?اصطناعي", "intelligence artificielle"),
        (True, r"امن (?:ال)?سيبراني", "cybersecurite"),
        (True, r"تمريض|ممرض(?:ة|ا)?", "infirmier"),
        (True, r"ادارة (?:ال)?اعمال", "business"), (True, r"تسويق", "marketing"), (True, r"مالية", "finance"),
        (True, r"تصرف", "gestion"), (True, r"محاسبة", "comptabilite"),
        # Faits demandés ou cités.
        (True, r"انجليزية", "en anglais"),
        (True, r"مصاريف(?:ها)?|رسوم(?:ها)?|معاليم(?:ها)?|تكلفة|تكلفتها|سعر|ثمن", "frais"),
        (True, r"كم (?:من )?(?:سنة|عام)", "combien d'annees"), (True, r"مدة|مدتها|مدته|تدوم|يدوم|تستمر", "duree"),
        (True, r"كم", "combien"), (True, r"شروط(?:ها)?", "conditions"), (True, r"تسجيل|ترسيم", "inscription"),
        (True, r"منح(?:ة)?", "bourses"), (True, r"افاق(?:ها)?|مهن", "debouches"), (True, r"وثايق|ملف", "documents"),
        (True, r"مصادر", "sources"), (True, r"هاتف", "telephone"), (True, r"عنوان", "adresse"),
        (True, r"سكن|مبيت", "logement"), (True, r"تخصص(?:ات)?|اختصاص(?:ات)?|تكوين|شعبة", "formation"),
        (True, r"ادرس|ندرس|نقرا|اقرا|دراسة", "etudier"),
        (False, r"لا (?:اعرف|اعلم)", "je ne sais pas"),
        (False, r"غير (?:مذكورة?|محددة?|متوفرة?|موجودة?)", "non precise"),
        # Bac, notes et unités.
        (True, r"باكالوريا|بكالوريا|باك", "bac"), (True, r"معدل(?:ي)?", "moyenne"), (True, r"رياضيات", "mathematiques"),
        (True, r"فيزياء|فيزيا", "physique"), (True, r"علوم (?:ال)?(?:حياة|طبيعية|تجريبية)(?: و(?:ال)?ارض)?", "sciences exp"),
        (True, r"سنتان|سنتين", "2 ans"), (True, r"سنوات|سنة|عام|اعوام", "ans"), (True, r"اشهر|شهر", "mois"),
        (True, r"سداسيات|سداسي|فصول", "semestres"), (True, r"دينار(?:ا)?", "DT"), (True, r"يورو", "€"),
        *((True, rf"{word}ة?", str(number)) for number, word in enumerate(
            ("ثلاث", "اربع", "خمس", "ست", "سبع", "ثماني", "تسع", "عشر"), start=3)),
        (False, r"في|عندي|لدي", "en"),
        (False, r"ان|اصبح|الالتحاق|الدخول الى|الى", ""),
    )
)


# Arabizi : derja en lettres latines. Dans les motifs, un chiffre couvre aussi ses
# écritures sans chiffre : 7 = h, 9 = q/k, 3 = rien ou a, 5 = kh, 8 = gh, 6 = t, 2 = rien.
_DIGITS = {"7": "[7h]h?", "9": "(?:9|q|k|g)", "3": "[3a]?", "5": "(?:5|kh)", "8": "(?:8|4|gh)", "6": "[6t]", "2": "2?"}


def _arabizi(pattern: str) -> re.Pattern:
    return re.compile(r"\b(?:" + re.sub(r"[2356789]", lambda digit: _DIGITS[digit[0]], pattern) + r")\b")


# Mots propres à la derja : un seul suffit pour lire le message comme de l'arabizi.
_LIKE = r"(?:n7ebb?|nhebb?|n7eb|n7abb?|t7ebb?|n7ib)"
_REFUSE = r"(?:ma ?n7ebb?(?:e?ch|ich)|ma ?ne?7ebb?ch|ma ?(?:y|t)a?3jebni(?:e?ch)|mani(?:ch)? 7ab|mouch 7abb?)"
_ENTER = r"(?:no?d5ol|no?d5el|no?d5oul|na3mel|na3ml|n3amel)"
_ARABIZI_WORDS = ((re.compile(r"\bba3d\b"), " apres "),) + tuple((_arabizi(pattern), f" {french} ") for pattern, french in (
    # Refus et envies : les expressions précises passent avant les mots courts.
    (rf"{_REFUSE}(?: (?:na9ra|{_ENTER}|nwall?i))?", "je ne veux pas"),
    (rf"{_LIKE} (?:n?bech )?na3ref", "je veux savoir"),
    (rf"{_LIKE} n?koun|{_LIKE} n?wall?i|{_LIKE} n5dem|{_LIKE} ne5dem", "je veux devenir"),
    (rf"{_LIKE} na9ra", "je veux etudier"),
    (rf"{_LIKE}(?: {_ENTER})?", "je veux faire"),
    (r"(?:ma ?na3rafch|ma ?na3refch|mouch 3aref|mana3rach)", "je ne sais pas"),
    # Conseils.
    (r"(?:chnou?w?a|chnia|chniya|chnou|ach) (?:tonsa?e?7ni|tonso7ni|tnasa?7ni|tansa?7ni)(?: na9ra)?",
     "que me conseillez-vous d'etudier"),
    (r"tonsa?e?7ni|tonso7ni|tansa?7ni|onso7ni|ensa7ni", "conseillez-moi"),
    (r"(?:elli|eli|lli|li) (?:tnasebni|ynasebni|ynasbouni|twe?lemni|tse?le7li|yse?le7li)|tnasebni|ynasebni|ynasbouni",
     "me correspondent"),
    (r"(?:nn?ajj?em|nn?ajm) (?:na9ra|no?d5ol|no?d5el|na3mel)", "puis-je faire"),
    (r"nn?ajj?em|nn?ajm", "puis-je"),
    # Questions.
    (r"b?9add?e?h?e?ch men (?:3am|sne)|9add?eh men (?:3am|sne)|b?9add?ech t?y?od3?od", "combien d'annees"),
    (r"b?9add?e?h?e?(?:ch)? (?:teswa|yeswa|tatkallef|titkallef|soumha|soumou)|b9add?e?h(?:ch)?|b9add?ech", "combien coute"),
    (r"9add?e?h?ch|9add?eh", "combien"),
    (r"(?:chnou?w?a|chnou|ach) na9ra", "quelle formation etudier"),
    (r"chnia|chniya|chneya|chnouma", "quelles sont"), (r"chnou?w?a|chnou", "c'est quoi"),
    (r"kifech|kifeh|kifach", "comment"), (r"wa9tech|wa9teh", "quand"), (r"3lech|3lah", "pourquoi"),
    (r"win (?:wo?se?le?t|wsolt)", "ou en est"), (r"winou|winek|winha|finou|finha|win (?:el|l)", "ou est"), (r"famm?a|femm?a", "y a-t-il"),
    # Études, notes et démarches.
    (r"3andi|jebt|jibt", "j'ai"), (r"3andkom", "vous avez"), (r"mou?3add?el|m3add?el", "moyenne"),
    (r"na9ra|ne9ra", "etudier"), (r"nwall?i", "devenir"), (_ENTER, "faire"), (r"na3ref", "savoir"),
    (r"wra9|awra9|wre9", "documents"), (r"mos?ta9bel", "avenir"), (r"mos5ar|flous", "frais"),
    (r"mohand[ei]s\w*|mouhand[ei]s\w*", "ingenieur"), (r"far9", "difference"), (r"s3ib(?:a|in)?", "difficile"),
    (r"fermli(?:ya|a)?", "infirmier"), (r"ha?ndsa", "ingenieur"), (r"tasjil|tarsim", "inscription"),
    (r"t[ei]tkall?ef|y[ei]tkall?ef|soumha|soum|masarif", "frais"),
    (r"mte3i|mta3i", "ma"), (r"mta3|mte3", "de"), (r"baad", "apres"), (r"9bal", "avant"), (r"5ater", "car"), (r"tawa", "maintenant"),
    (r"men 8ir|8ir", "sauf"), (r"barcha", "beaucoup"), (r"behi|bahi", "bien"), (r"3as?lema|a3?slema", "bonjour"),
    (r"y3aychek|3aychek", "merci"),
))
# Mots courts, ambigus seuls (« el », « w », « men ») : lus seulement avec les précédents.
_ARABIZI_LINKS = tuple((re.compile(rf"\b(?:{pattern})\b"), f" {french} ") for pattern, french in (
    (r"fel|fil|fi", "en"), (r"lel|lil", ""), (r"mel|men", "de"), (r"w", "et"), (r"b|bel|bil", "avec"),
    (r"wa?lla|walla", "ou"), (r"elli|eli|lli|li", "que"), (r"el|il", ""), (r"bech|bch", "pour"),
    (r"3am|sne|snin", "ans"), (r"bin", "entre"),
))


def arabizi_to_french(text: str) -> str:
    """Traduit les mots d'arabizi connus ; sans mot propre à la derja, rend le texte tel quel."""
    french = normalize(text).replace("’", "'")
    found = 0
    for pattern, word in _ARABIZI_WORDS:
        french, count = pattern.subn(word, french)
        found += count
    if not found:
        return text
    for pattern, word in _ARABIZI_LINKS:
        french = pattern.sub(word, french)
    return re.sub(r"\s+", " ", french).strip()


def to_french(text: str) -> str:
    """Remplace les mots arabes ou d'arabizi connus ; un autre message est rendu tel quel."""
    text = arabizi_to_french(text)
    if not _ARABIC_WORD.search(text):
        return text
    text = normalize(text).replace("؟", "?").replace("،", ",").replace("ـ", "")
    for pattern, french in _GLOSSARY:
        text = pattern.sub(french, text)
    return re.sub(r"\s+", " ", text).strip()
