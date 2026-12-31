"""Écriture d'un texte tunisien en arabizi : lettres latines et chiffres, jamais de lettres arabes."""

from __future__ import annotations

import re

from .services import normalize

_ARABIC = re.compile(r"[\u0600-\u06ff]+")
_PUNCTUATION = str.maketrans({"؟": "?", "،": ",", "؛": ";", "ـ": None})


def _words(pairs: str) -> dict[str, str]:
    return {_key(arabic): latin.replace("_", " ") for arabic, latin in (pair.split("=") for pair in pairs.split())}


def _key(word: str) -> str:
    return normalize(word).replace("ة", "ه").replace("ى", "ي")


# Mots de derja : leur présence prouve aussi que le candidat ne parle pas français.
_DERJA = _words(
    "نحب=n7eb تحب=t7eb يحب=y7eb نحبش=n7ebech مانحبش=ma_n7ebech منحبش=ma_n7ebech حبيت=7abbit "
    "نقرا=na9ra تقرا=ta9ra يقرا=ya9ra نقرى=na9ra قريت=9rit قراية=9raya نولي=nwalli ندخل=nod5el نعمل=na3mel تعمل=ta3mel "
    "نجم=najjem ننجم=najjem تنجم=tnajjem ينجم=ynajjem نخدم=ne5dem خدمة=5edma نعرف=na3ref نعرفش=na3refch نكون=nkoun "
    "نسجل=nsajjel نختار=ne5tar نكمل=nkammel نمشي=nemchi نلقى=nal9a نسأل=nes2el "
    "شنوة=chnowa شنوا=chnowa شنو=chnou شنية=chnia شنيا=chnia قداش=9adech بقداش=b9adech كيفاش=kifech كيفيش=kifech وقتاش=wa9tech "
    "علاش=3lech شكون=chkoun وين=win وينو=winou وينها=winha فما=famma فمة=famma اما=ama "
    "تنصحني=tonse7ni تنصحوني=tonse7ouni انصحني=onso7ni تناسبني=tnasebni يناسبني=ynasebni يعجبني=ya3jebni يعجبنيش=ya3jebnich "
    "عندي=3andi عندك=3andek عندكم=3andkom عندنا=3andna جبت=jebt متاع=mta3 متاعي=mta3i متاعكم=mta3kom متاعها=mta3ha "
    "تتكلف=tetkallef يتكلف=yetkallef تسوى=teswa يسوى=yeswa سوم=soum سومها=soumha فلوس=flous مصاريف=masarif "
    "معدل=mo3adel معدلي=mo3adli وراق=wra9 اوراق=wra9 تسجيل=tasjil ترسيم=tarsim فرق=far9 "
    "باش=bech بش=bech بعد=ba3d قبل=9bal توا=tawa برشة=barcha باهي=behi موش=mouch مش=mouch هكا=hakka اللي=elli الي=elli "
    "غدوة=8odwa عام=3am عامين=3amin سنة=sne سنين=snin شهر=chhar عسلامة=3aslema سلام=salem يعيشك=y3aychek "
    "مهندس=mohandes مهندسة=mohandsa هندسة=handsa فرملي=fermli فرملية=fermliya طبيب=tbib قرات=9rat صعيبة=s3iba ساهلة=sehla"
)
# Mots français ou internationaux que le modèle écrit parfois en lettres arabes.
_LOANS = _words(
    "انفورماتيك=informatique اعلامية=informatique بريبا=prépa ليسانس=licence اجازة=licence ماستر=master ماستير=master "
    "ماجستير=master باك=bac باكالوريا=bac بكالوريا=bac ماط=math مات=math فيزيك=physique انجليزية=anglais انترنات=internet "
    "فورماسيون=formation كوموبيوتر=ordinateur ستاج=stage بورصة=bourse منحة=bourse فاك=fac ديبلوم=diplôme "
    "اينجينيور=ingénieur انجينيور=ingénieur ماركتينغ=marketing"
)
# Notes dites à voix haute : les règles d'orientation lisent des chiffres.
_NUMBERS = _words(
    "عشرة=10 حداش=11 احداش=11 اطناش=12 طناش=12 ثناش=12 اثناش=12 ثلطاش=13 تلطاش=13 ثلاثطاش=13 اربعطاش=14 "
    "خمسطاش=15 خمستاش=15 سطاش=16 ستاش=16 سبعطاش=17 ثمنطاش=18 تسعطاش=19 عشرين=20"
)
# Petits mots trop courts pour prouver quoi que ce soit.
_SHORT = _words("و=w في=fi من=men مع=m3a لا=la ما=ma ل=l ب=b على=3la انا=ena انت=enti هو=houwa هي=hiya ولا=walla")
_KNOWN = {**_SHORT, **_LOANS, **_NUMBERS, **_DERJA}
_PREFIXES = (("وال", "w el "), ("بال", "bel "), ("فال", "fel "), ("لل", "lel "), ("ال", "el "))
_ONE_LETTER = (("و", "w "), ("ب", "b "), ("ل", "l "), ("ف", "f "))
_LETTERS = {
    "ا": "a", "ب": "b", "ت": "t", "ث": "th", "ج": "j", "ح": "7", "خ": "5", "د": "d", "ذ": "dh", "ر": "r", "ز": "z",
    "س": "s", "ش": "ch", "ص": "s", "ض": "dh", "ط": "6", "ظ": "dh", "ع": "3", "غ": "8", "ف": "f", "ق": "9", "ك": "k",
    "ل": "l", "م": "m", "ن": "n", "ه": "h", "و": "ou", "ي": "i", "ء": "2", "ڨ": "g", "گ": "g", "پ": "p", "ڤ": "v", "چ": "ch",
}


def _spell(word: str) -> str:
    """Mot inconnu : lettre à lettre, avec un « e » là où l'arabe n'écrit pas la voyelle."""
    ending = "a" if len(word) > 2 and word.endswith("ه") else ""
    letters = [_LETTERS.get(letter, "") for letter in (word[:-1] if ending else word)]
    if len(letters) > 1:
        # « و » et « ي » sont des consonnes au début d'un mot.
        letters[0] = {"ou": "w", "i": "y"}.get(letters[0], letters[0])
    vowels = {"a", "ou", "i"}
    written = ""
    for index, letter in enumerate(letters):
        final = index == len(letters) - 1 and not ending
        if final and index and letter not in vowels and letters[index - 1] not in vowels:
            written += "e"
        written += letter
    return written + ending


def _word(word: str) -> str:
    if word in _KNOWN:
        return _KNOWN[word]
    for prefix, latin in _PREFIXES:
        if word.startswith(prefix) and len(word) > len(prefix) + 1:
            rest = word[len(prefix):]
            return latin + _KNOWN.get(rest, _spell(rest))
    for prefix, latin in _ONE_LETTER:
        # « و » ou « ب » collé : séparé seulement si la suite est un mot connu.
        if word.startswith(prefix) and len(word) > 3 and word[1:] in _KNOWN:
            return latin + _KNOWN[word[1:]]
    return _spell(word)


def _arabic_words(text: str) -> list[str]:
    return _ARABIC.findall(_key(text.translate(_PUNCTUATION)))


def has_arabic(text: str) -> bool:
    return bool(_ARABIC.search(text.translate(_PUNCTUATION)))


def has_derja_words(text: str) -> bool:
    stems = [re.sub(r"^(?:وال|بال|فال|لل|ال|و(?=.{3}))", "", word) for word in _arabic_words(text)]
    return any(word in _DERJA or stem in _DERJA for word, stem in zip(_arabic_words(text), stems))


def to_arabizi(text: str) -> str:
    """« نحب نقرا informatique » → « n7eb na9ra informatique » ; les mots latins sont gardés tels quels."""
    text = text.translate(_PUNCTUATION)
    text = _ARABIC.sub(lambda match: " ".join(_word(word) for word in _ARABIC.findall(_key(match[0]))), text)
    return re.sub(r"\s+", " ", text).strip()
