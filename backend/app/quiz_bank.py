"""Banque de questions techniques du QCM.

Le modèle local (llama3.2:3b) donnait des corrigés faux : les réponses sont donc calculées
ici (``N``) ou écrites à la main (``T``). La première réponse est la bonne ;
elle est mélangée ensuite.

Niveau d'une question : "B" accessible après le bac, "L" licence, "M" master.
"""

import random
from math import log, log2, pi, sqrt
from typing import Callable, NamedTuple

DIFFICULTIES = {"B": "Fondamental", "L": "Intermédiaire", "M": "Avancé"}


class Item(NamedTuple):
    level: str
    category: str
    text: str
    params: dict
    answers: Callable
    unit: str
    why: str
    digits: int


def N(level, category, text, params, answers, unit, why, digits=2):
    """Question à valeurs variables : ``answers`` calcule la bonne réponse puis trois erreurs."""
    return Item(level, category, text, params, answers, unit, why, digits)


def T(level, category, text, right, wrong1, wrong2, wrong3, why):
    """Question à texte fixe."""
    return Item(level, category, text, {}, lambda: (right, wrong1, wrong2, wrong3), "", why, 0)


def _format(value, digits: int, unit: str) -> str:
    if not isinstance(value, str):
        value = f"{value:.{digits}f}"
        if "." in value:
            value = value.rstrip("0").rstrip(".")
        value = value.replace(".", ",").replace("-", "−")
    return f"{value} {unit}".strip()


def build(item: Item, rng: random.Random) -> dict:
    """Tire les valeurs, calcule les réponses et mélange les options."""
    for _ in range(50):
        values = {name: rng.choice(choices) for name, choices in item.params.items()}
        options = [_format(value, item.digits, item.unit) for value in item.answers(**values)]
        if len(set(options)) == 4:
            break
    else:
        raise ValueError(f"Options non distinctes : {item.text}")
    right = options[0]
    rng.shuffle(options)
    shown = {name: str(value).replace(".", ",") for name, value in values.items()}
    # ``replace`` et non ``format`` : les énoncés contiennent du code avec des accolades.
    question, why = item.text, item.why.replace("{ans}", right)
    for name, value in shown.items():
        question, why = question.replace(f"{{{name}}}", value), why.replace(f"{{{name}}}", value)
    return {
        "question": question, "options": options, "answer": options.index(right),
        "category": item.category, "difficulty": DIFFICULTIES[item.level], "explanation": why,
    }


# ── Socle du baccalauréat, par famille de formations ────────────────────────
BAC = {
"info": [
    N("B", "Algorithmique", "s ← 0\nPour i de 1 à {n} : si i est pair alors s ← s + i\nQuelle est la valeur finale de s ?", {"n": [8, 10, 12, 14]},
      lambda n: ((n//2)*(n//2+1), n*(n+1)//2, (n//2)**2, (n//2)*(n//2+1)-n), "", "On additionne seulement les nombres pairs 2 + 4 + … + {n} = {ans}."),
    T("B", "Algorithmique", "Le tableau [5, 2, 8, 1, 9] subit UN SEUL passage de tri à bulles croissant, de gauche à droite. Que contient-il ?", "[2, 5, 1, 8, 9]", "[1, 2, 5, 8, 9]", "[2, 5, 8, 1, 9]", "[1, 5, 2, 8, 9]", "Échanges successifs : 5↔2, puis 8↔1 ; 5 < 8 et 8 < 9 ne bougent pas."),
    N("B", "Récursivité", "f(0) = 2 et f(n) = 2 × f(n − 1) + 1. Quelle est la valeur de f({n}) ?", {"n": [3, 4, 5]},
      lambda n: (3*2**n-1, 3*2**(n-1)-1, 3*2**n, 2**(n+1)), "", "On calcule f(1) = 5, f(2) = 11, f(3) = 23… donc f({n}) = {ans}."),
    N("B", "Numération", "Quelle est l'écriture binaire du nombre décimal {x} ?", {"x": [45, 53, 77, 90]},
      lambda x: tuple(format(v, "b") for v in (x, x+2, x-4, x+8)), "", "Par divisions successives par 2, on obtient {ans}."),
    N("B", "Numération", "Quelle est la valeur décimale du nombre hexadécimal {h} ?", {"h": ["2F", "3C", "A7", "B4"]},
      lambda h: (int(h, 16), int(h, 16)+16, int(h, 16)-1, int(h, 16)-16), "", "Premier chiffre × 16 + second chiffre = {ans} (A = 10, …, F = 15)."),
    T("B", "Logique", "A et B sont deux booléens. NON (A ET B) est équivalent à :", "(NON A) OU (NON B)", "(NON A) ET (NON B)", "A OU B", "(NON A) OU B", "C'est la loi de De Morgan : la négation change ET en OU."),
    T("B", "Bases de données", "Table Eleve(nom, section, note) : (Ali, info, 15), (Sami, info, 9), (Ines, math, 14), (Rim, math, 8).\nCombien de lignes renvoie SELECT * FROM Eleve WHERE note >= 10 OR section = 'math' ?", "3", "2", "1", "4", "Ali et Ines ont au moins 10, et Rim est en section math : 3 lignes."),
    N("B", "Probabilités", "Une urne contient {r} boules rouges et 3 bleues. On en tire deux sans remise. Quelle est la probabilité d'obtenir deux rouges ?", {"r": [4, 5, 6]},
      lambda r: (r*(r-1)/((r+3)*(r+2)), (r/(r+3))**2, r/(r+3), r*(r-1)/(r+3)**2), "", "Sans remise, le second tirage se fait avec une boule rouge et une boule en moins : {ans}.", 3),
    N("B", "Algorithmique", "n = {n} ; c = 0\nTant que n > 1 : n ← n div 2 ; c ← c + 1\nQuelle est la valeur finale de c ?", {"n": [20, 40, 100, 200]},
      lambda n: (int(log2(n)), int(log2(n))+1, int(log2(n))-1, n//2), "", "n est divisé par 2 (division entière) jusqu'à 1 : {ans} tours."),
],
"science": [
    N("B", "Intégration", "Quelle est la valeur de l'intégrale de 3x² + 2x entre 0 et {a} ?", {"a": [4, 5]},
      lambda a: (a**3+a**2, 3*a**2+2*a, a**3+2*a, 6*a+2), "", "Une primitive est x³ + x², évaluée en {a} : {ans}."),
    T("B", "Dérivation", "f(x) = x·e^(2x). Quelle est la valeur de f'(0) ?", "1", "0", "2", "3", "f'(x) = e^(2x)(1 + 2x), donc f'(0) = 1."),
    N("B", "Nombres complexes", "Quel est le module du nombre complexe {z}i ?", {"z": ["3 + 4", "5 + 12", "6 + 8", "8 + 15"]},
      lambda z: (lambda a, b: (sqrt(a*a+b*b), a+b, a*a+b*b, b-a))(*map(int, z.split(" + "))), "", "|a + bi| = √(a² + b²) = {ans}."),
    T("B", "Limites", "Quelle est la limite de (3x² − 5)/(2x² + x) quand x tend vers +∞ ?", "3/2", "−5", "0", "+∞", "On garde les termes de plus haut degré : 3x²/2x² = 3/2."),
    N("B", "Mécanique", "Un solide de {m} kg est tiré horizontalement par une force de 50 N ; les frottements valent 20 N. Quelle est son accélération ?", {"m": [5, 10, 15]},
      lambda m: (30/m, 50/m, 70/m, 30*m), "m/s²", "ΣF = m·a, donc a = (50 − 20)/{m} = {ans}."),
    N("B", "Énergie", "Une bille est lâchée sans vitesse d'une hauteur de {h} m, sans frottement (g = 10 m/s²). Quelle est sa vitesse au sol ?", {"h": [5, 20, 45]},
      lambda h: (sqrt(20*h), sqrt(10*h), 20*h, 10*h), "m/s", "½mv² = mgh, donc v = √(2gh) = {ans}.", 1),
    N("B", "Électricité", "Un circuit RC contient R = {r} kΩ et C = 20 µF. Quelle est la constante de temps ?", {"r": [5, 10, 25]},
      lambda r: (20*r, 2*r, r/20*1000, 20*r*1000), "ms", "τ = R·C = {r}×10³ × 20×10⁻⁶ s = {ans}."),
    N("B", "Électricité", "Une résistance de {r} Ω est soumise à une tension de 12 V. Quelle puissance dissipe-t-elle ?", {"r": [4, 6, 8, 24]},
      lambda r: (144/r, 12/r, 12*r, 144*r), "W", "P = U²/R = 144/{r} = {ans}."),
    N("B", "Chimie", "Quel est, à 25 °C, le pH d'une solution d'hydroxyde de sodium de concentration 10^−{n} mol/L ?", {"n": [2, 3, 4]},
      lambda n: (14-n, n, 7+n, 7-n), "", "Base forte : pH = 14 + log c = 14 − {n} = {ans}."),
    N("B", "Suites", "u₀ = 1 et uₙ₊₁ = 0,5·uₙ + {a}. Vers quelle valeur converge la suite ?", {"a": [3, 4, 6]},
      lambda a: (2*a, a, a/2, a+0.5), "", "La limite vérifie L = 0,5L + {a}, donc L = {ans}."),
],
"health": [
    T("B", "Physiologie", "Après un repas riche en glucides, quelle réponse hormonale ramène la glycémie à la normale ?", "Hausse de l'insuline et stockage du glucose en glycogène", "Hausse du glucagon et stockage du glucose en glycogène", "Baisse de l'insuline et libération de glucose par le foie", "Hausse de l'adrénaline et arrêt de l'absorption du glucose", "L'insuline, hormone hypoglycémiante, favorise l'entrée du glucose et la glycogenèse."),
    T("B", "Neurophysiologie", "Quel mouvement ionique provoque la dépolarisation d'un neurone lors du potentiel d'action ?", "Entrée de Na⁺", "Sortie de K⁺", "Entrée de Cl⁻", "Sortie de Na⁺", "L'ouverture des canaux sodium voltage-dépendants fait entrer Na⁺ ; la sortie de K⁺ repolarise."),
    T("B", "Immunologie", "Quelles cellules sécrètent les anticorps après activation par un antigène ?", "Les plasmocytes issus des lymphocytes B", "Les lymphocytes T cytotoxiques", "Les macrophages", "Les lymphocytes T4 auxiliaires", "Les LB activés se multiplient et se différencient en plasmocytes."),
    T("B", "Génétique", "Deux parents sains sont porteurs hétérozygotes d'une maladie autosomique récessive. Quelle est la probabilité qu'un enfant SAIN soit porteur ?", "2/3", "1/2", "1/4", "3/4", "Parmi AA, Aa, aA (enfants sains), deux sur trois sont porteurs."),
    N("B", "Physiologie", "La fréquence cardiaque est de {f} battements/min et le volume d'éjection de 70 mL. Quel est le débit cardiaque ?", {"f": [60, 80, 100]},
      lambda f: (f*0.07, f*0.7, f/70, f*0.035), "L/min", "Débit = fréquence × volume d'éjection = {f} × 0,070 = {ans}."),
    T("B", "Biologie moléculaire", "Le brin d'ADN transcrit porte la séquence TAC GGA. Quel est l'ARN messager correspondant ?", "AUG CCU", "ATG CCT", "UAC GGA", "AUG GGA", "Complémentarité avec U à la place de T : T→A, A→U, C→G, G→C."),
    N("B", "Calcul de dilution", "On prélève {v} mL d'une solution à 10 g/L et on complète à 100 mL. Quelle est la concentration finale ?", {"v": [5, 20, 25]},
      lambda v: (v/10, 1000/v, v, 10-v/10), "g/L", "C₂ = C₁·V₁/V₂ = 10 × {v}/100 = {ans}."),
    T("B", "Microbiologie", "Pourquoi un antibiotique qui bloque la synthèse de la paroi bactérienne est-il inefficace contre la grippe ?", "Le virus ne possède pas de paroi bactérienne", "Le virus possède une paroi trop épaisse", "Le virus détruit l'antibiotique par une enzyme", "Le virus se multiplie hors des cellules", "La cible du médicament, le peptidoglycane, n'existe pas chez un virus."),
    T("B", "Physiologie rénale", "On trouve du glucose dans l'urine d'un patient dont la glycémie est très élevée. Quelle est la cause ?", "La capacité de réabsorption du tubule est dépassée", "Le glomérule fabrique du glucose", "Le glucose est sécrété par la vessie", "Le glucose n'est normalement jamais filtré", "Le glucose est filtré puis normalement réabsorbé en totalité, jusqu'à un seuil d'environ 1,8 g/L."),
],
"business": [
    N("B", "Calcul commercial", "Un prix augmente de {p} % puis baisse de {p} %. Quelle est la variation totale ?", {"p": [10, 20, 30]},
      lambda p: (-p*p/100, 0, p*p/100, -2*p), "%", "(1 + {p} %)(1 − {p} %) − 1 = {ans}."),
    N("B", "Coûts", "Un article coûte {c} DT et se vend 100 DT hors taxes. Quel est le taux de marque (marge / prix de vente HT) ?", {"c": [60, 75, 80]},
      lambda c: (100-c, (100-c)/c*100, c, 10000/c), "%", "(100 − {c})/100 = {ans}.", 1),
    N("B", "Seuil de rentabilité", "Charges fixes : {f} DT. Prix : 50 DT. Coût variable unitaire : 30 DT. Combien d'unités faut-il vendre pour atteindre le seuil de rentabilité ?", {"f": [12000, 24000, 30000]},
      lambda f: (f/20, f/50, f/30, f/80), "unités", "Seuil = charges fixes / marge unitaire = {f}/(50 − 30) = {ans}.", 0),
    N("B", "Microéconomie", "Le prix d'un produit augmente de 10 % et la quantité demandée baisse de {q} %. Quelle est l'élasticité-prix ?", {"q": [5, 15, 25]},
      lambda q: (-q/10, -10/q, q/10, -q*10), "", "Élasticité = variation de quantité / variation de prix = −{q}/10 = {ans}."),
    N("B", "Mathématiques financières", "On place {c} DT à 10 % par an à intérêts composés. Quelle somme obtient-on après 2 ans ?", {"c": [1000, 2000, 5000]},
      lambda c: (c*1.21, c*1.2, c*1.1, c*1.331), "DT", "{c} × 1,10² = {ans}."),
    N("B", "Fiscalité", "Un article est vendu {t} DT toutes taxes comprises avec une TVA de 19 %. Quel est son prix hors taxes ?", {"t": [119, 238, 595]},
      lambda t: (t/1.19, t*0.81, t*0.9, t*1.19), "DT", "HT = TTC/1,19 = {ans}."),
    N("B", "Microéconomie", "Demande : Q = {a} − 2P. Offre : Q = 3P. Quel est le prix d'équilibre ?", {"a": [100, 150, 200]},
      lambda a: (a/5, a/2, a/3, a), "DT", "{a} − 2P = 3P, donc P = {a}/5 = {ans}.", 1),
    N("B", "Macroéconomie", "Les salaires augmentent de 5 % et les prix de {i} %. Comment évolue approximativement le pouvoir d'achat ?", {"i": [2, 7, 8]},
      lambda i: (5-i, 5+i, i-5, 5*i), "%", "Variation réelle ≈ 5 − {i} = {ans}."),
],
"architecture": [
    N("B", "Lecture de plan", "Sur un plan au 1/50, un mur mesure {c} cm. Quelle est sa longueur réelle ?", {"c": [6, 9, 12]},
      lambda c: (c/2, c*5, c/5, c*2), "m", "{c} cm × 50 = {ans}."),
    N("B", "Géométrie", "Un toit à deux pans couvre une largeur de 8 m ; le faîtage est à {h} m au-dessus des murs. Quelle est la longueur d'un pan ?", {"h": [3, 4, 2]},
      lambda h: (sqrt(16+h*h), 4+h, sqrt(64+h*h), sqrt(16+h*h)/2), "m", "Pythagore avec la demi-largeur : √(4² + {h}²) = {ans}."),
    N("B", "Géométrie", "Une rampe monte de {h} cm avec une pente de 5 %. Quelle est sa longueur horizontale ?", {"h": [30, 40, 60]},
      lambda h: (h/5, h/20, h*5/10, h/50), "m", "Longueur = hauteur/pente = {h}/0,05 cm = {ans}."),
    N("B", "Métré", "Une dalle de {l} m sur 5 m a une épaisseur de 20 cm. Quel volume de béton faut-il ?", {"l": [6, 8, 10]},
      lambda l: (l, l*5, l*10, l*0.1), "m³", "{l} × 5 × 0,20 = {ans}."),
    N("B", "Statique", "Une poutre de 6 m sur deux appuis porte une charge ponctuelle de 12 kN à {a} m de l'appui gauche. Quelle est la réaction de l'appui gauche ?", {"a": [1, 2, 4]},
      lambda a: (12*(6-a)/6, 12*a/6, 6, 12), "kN", "Équilibre des moments : R = 12 × (6 − {a})/6 = {ans}."),
    T("B", "Climat", "En Tunisie, quelle protection est la plus efficace contre le soleil d'été sur une grande baie orientée plein sud ?", "Un auvent horizontal au-dessus de la baie", "Des brise-soleil verticaux sur les côtés", "Un rideau intérieur foncé", "Une plus grande hauteur de vitrage", "En été, le soleil est haut au sud : une protection horizontale l'arrête et laisse entrer le soleil bas d'hiver."),
    N("B", "Thermique", "Un mur de {s} m² a un coefficient U = 0,5 W/(m²·K). L'écart de température est de 20 K. Quelle est la perte de chaleur ?", {"s": [15, 30, 40]},
      lambda s: (s*10, s*40, s*0.5, s*20), "W", "P = U·S·ΔT = 0,5 × {s} × 20 = {ans}."),
    T("B", "Matériaux", "Pourquoi place-t-on des barres d'acier en partie basse d'une poutre en béton posée sur deux appuis ?", "Le béton résiste mal à la traction, qui apparaît en bas", "Le béton résiste mal à la compression, qui apparaît en bas", "L'acier rend la poutre plus légère", "L'acier empêche le béton de sécher", "Sous charge, la fibre inférieure est tendue et l'acier reprend cette traction."),
],
}

PREPA = [
    N("L", "Algèbre linéaire", "Quelle est la plus grande valeur propre de la matrice [[{a}, 1], [1, {a}]] ?", {"a": [3, 5, 6]},
      lambda a: (a+1, a, a-1, a*a-1), "", "det(A − λI) = ({a} − λ)² − 1 = 0, donc λ = {a} ± 1."),
    T("L", "Séries", "Laquelle de ces séries (n ≥ 2) converge sans converger absolument ?", "Σ (−1)ⁿ/√n", "Σ 1/n²", "Σ (−1)ⁿ/n²", "Σ (−1)ⁿ·n/(n+1)", "1/√n décroît vers 0 (critère de Leibniz) mais Σ 1/√n diverge."),
    N("L", "Équations différentielles", "y' + {a}y = {b} avec y(0) = 0. Quelle est la limite de y(t) quand t → +∞ ?", {"a": [2, 4, 5], "b": [10, 30]},
      lambda a, b: (b/a, b, a*b, 0), "", "y(t) = ({b}/{a})(1 − e^(−{a}t)) tend vers {ans}."),
    N("L", "Intégrales généralisées", "Quelle est la valeur de l'intégrale de 1/x^{a} entre 1 et +∞ ?", {"a": [3, 4, 5]},
      lambda a: (f"1/{a-1}", f"1/{a}", f"1/{a+1}", "Elle diverge"), "", "Une primitive est −x^(1−{a})/({a}−1) ; l'intégrale vaut {ans}."),
    N("L", "Algèbre linéaire", "f est une application linéaire de R^{n} dans R³, de rang 2. Quelle est la dimension de son noyau ?", {"n": [6, 7, 8]},
      lambda n: (n-2, n-3, 2, n), "", "Théorème du rang : dim Ker f = {n} − 2 = {ans}."),
    T("L", "Électrostatique", "Une sphère de rayon R porte une charge Q répartie uniformément dans son volume. Comment varie le champ E à l'intérieur (r < R) ?", "Proportionnellement à r", "Proportionnellement à 1/r²", "Il est nul", "Il est constant et non nul", "Gauss : E·4πr² = Q(r/R)³/ε₀, donc E = Qr/(4πε₀R³)."),
    N("L", "Thermodynamique", "{n} mol de gaz parfait se détend de façon isotherme réversible à 300 K jusqu'au double de son volume (R = 8,31). Quel travail le gaz fournit-il ?", {"n": [1, 2, 3]},
      lambda n: (n*8.31*300*log(2)/1000, n*8.31*300/1000, n*1.5*8.31*300/1000, n*8.31*300*2/1000), "kJ", "W = nRT·ln(V₂/V₁) = {n} × 8,31 × 300 × ln 2 = {ans}."),
    T("L", "Algorithmique", "T(n) = 2T(n/2) + n, comme dans le tri fusion. Quelle est la complexité ?", "O(n log n)", "O(n)", "O(n²)", "O(log n)", "log₂ n niveaux de récursion, chacun de coût n."),
    N("L", "Électrocinétique", "Un circuit RLC série a L = {l} mH et C = 10 µF. Quelle est sa pulsation de résonance ?", {"l": [1, 4, 25]},
      lambda l: (1/sqrt(l*1e-8), 1/sqrt(l*1e-8)/(2*pi), 1/(l*1e-8)/1000, sqrt(l*10)), "rad/s", "ω₀ = 1/√(LC) = {ans}.", 0),
    T("L", "Mécanique", "Une patineuse en rotation sans frottement ramène ses bras et divise son moment d'inertie par 2. Que devient son énergie cinétique de rotation ?", "Elle est multipliée par 2", "Elle est conservée", "Elle est divisée par 2", "Elle est multipliée par 4", "L = Iω est conservé, donc ω double et ½Iω² = L²/(2I) double."),
    T("L", "Développements limités", "Quelle est la limite de (1 − cos x)/x² quand x → 0 ?", "1/2", "0", "1", "+∞", "cos x = 1 − x²/2 + o(x²)."),
    N("L", "Optique", "Une lentille convergente a une distance focale de 10 cm. Un objet est à {d} cm devant elle. À quelle distance se forme l'image ?", {"d": [15, 30, 60]},
      lambda d: (10*d/(d-10), 10*d/(d+10), d-10, d+10), "cm", "1/OA' = 1/10 − 1/{d}, donc OA' = {ans}.", 1),
]

# ── Questions propres à chaque domaine ──────────────────────────────────────
DOMAIN_ITEMS = {
"cyber": [
    N("B", "Adressage IP", "Un réseau utilise un masque /{p}. Combien d'appareils peut-on y adresser au maximum ?", {"p": [24, 25, 26, 27, 28]},
      lambda p: (2**(32-p)-2, 2**(32-p), 2**(33-p)-2, 2**(32-p)-1), "", "2^(32 − {p}) adresses, moins l'adresse réseau et l'adresse de diffusion : {ans}."),
    T("B", "Protocoles", "Un appel vidéo en direct utilise UDP plutôt que TCP. Quelle propriété d'UDP explique ce choix ?", "Il n'attend pas la retransmission des paquets perdus", "Il chiffre les paquets automatiquement", "Il garantit l'ordre d'arrivée des paquets", "Il évite toute perte de paquets", "En temps réel, attendre un ancien paquet perdu est pire que de l'ignorer."),
    T("B", "Cryptographie", "Alice veut envoyer à Bob un secret par chiffrement asymétrique. Quelle clé utilise-t-elle pour chiffrer ?", "La clé publique de Bob", "La clé privée de Bob", "La clé publique d'Alice", "La clé privée d'Alice", "Seule la clé privée de Bob peut déchiffrer ce que sa clé publique a chiffré."),
    T("L", "Adressage IP", "À quel sous-réseau appartient l'hôte 192.168.10.77/27 ?", "192.168.10.64", "192.168.10.0", "192.168.10.72", "192.168.10.96", "Un /27 découpe par pas de 32 : 64 ≤ 77 < 96."),
    T("L", "Pare-feu", "Règles lues dans l'ordre, la première qui correspond s'applique :\n1) DENY TCP 10.0.0.0/8 → any:22\n2) ALLOW TCP 10.0.0.5 → any:22\n3) ALLOW any → any:443\n4) DENY any\nLa machine 10.0.0.5 ouvre une connexion SSH. Que se passe-t-il ?", "Refusée par la règle 1", "Acceptée par la règle 2", "Refusée par la règle 4", "Acceptée par la règle 3", "10.0.0.5 appartient à 10.0.0.0/8 : la règle 1 s'applique avant la règle 2."),
    T("L", "Sécurité web", "query = \"SELECT * FROM users WHERE login='\" + login + \"'\"\nQuelle correction supprime l'injection SQL à la source ?", "Utiliser une requête paramétrée", "Limiter le champ login à 50 caractères", "Vérifier le champ en JavaScript", "Chiffrer la connexion avec TLS", "Le paramètre est transmis comme donnée et ne peut plus modifier la structure de la requête."),
    T("L", "Réseau", "Deux postes sont dans les VLAN 10 et 20 du même switch de niveau 2. Que faut-il pour qu'ils communiquent ?", "Un équipement de niveau 3 qui route entre les VLAN", "Un second câble entre les deux postes", "Un même masque sur les deux postes", "Un port en mode access dans le VLAN 1", "Chaque VLAN est un domaine de diffusion distinct : il faut un routage inter-VLAN."),
    T("L", "Linux", "Après « chmod 640 rapport.txt », que peut faire un membre du groupe du fichier ?", "Lire seulement", "Lire et écrire", "Rien", "Lire et exécuter", "6 = rw pour le propriétaire, 4 = r pour le groupe, 0 pour les autres."),
    T("L", "Diagnostic", "« ping 8.8.8.8 » fonctionne mais « ping www.exemple.tn » répond « hôte inconnu ». Que faut-il vérifier d'abord ?", "La configuration du serveur DNS", "La passerelle par défaut", "Le câble réseau", "Le masque de sous-réseau", "La connectivité IP fonctionne : seule la résolution de nom échoue."),
    T("L", "Mots de passe", "Pourquoi ajoute-t-on un sel unique à chaque mot de passe avant le hachage ?", "Pour rendre inutiles les tables de hachage précalculées", "Pour pouvoir retrouver le mot de passe oublié", "Pour réduire la taille du hachage stocké", "Pour accélérer la vérification", "Deux mots de passe identiques donnent alors deux hachages différents."),
    T("M", "TLS", "Quel avantage apporte l'échange de clés éphémère (ECDHE) imposé par TLS 1.3 ?", "Le vol futur de la clé privée ne permet pas de déchiffrer les anciennes sessions", "Le serveur n'a plus besoin de certificat", "Les données restent chiffrées dans la base du serveur", "Le client est toujours authentifié", "C'est la confidentialité persistante (forward secrecy)."),
    T("M", "Active Directory", "Un compte de service a un SPN et un mot de passe faible. Quelle attaque permet de casser ce mot de passe hors ligne ?", "Kerberoasting", "ARP spoofing", "Pass-the-Hash", "DNS tunneling", "Tout utilisateur du domaine peut demander un ticket de service chiffré avec une clé dérivée de ce mot de passe."),
    N("M", "Détection", "Un IDS analyse 1 000 000 d'événements dont 100 attaques. Il détecte 99 % des attaques et a {f} % de faux positifs. Quelle part des alertes correspond à de vraies attaques ?", {"f": [2, 5]},
      lambda f: (99/(99+999900*f/100)*100, 99, 100-f, 99-f*10), "%", "99 vraies alertes pour environ {f} % de 999 900 fausses : {ans} (erreur du taux de base).", 1),
],
"logiciel": [
    T("B", "Python", "a = [1, 2, 3]\nb = a\nb.append(4)\nprint(len(a))\nQu'affiche ce code ?", "4", "3", "Une erreur", "7", "a et b désignent la même liste : l'ajout est visible par les deux noms."),
    N("B", "Python", "print([x*x for x in range({n}) if x % 2 == 1][-1])\nQu'affiche ce code ?", {"n": [6, 8, 10]},
      lambda n: ((n-1)**2, n**2, (n-2)**2, n-1), "", "Le dernier nombre impair inférieur à {n} est mis au carré : {ans}."),
    N("B", "Complexité", "Une liste triée contient {n} éléments. Combien de comparaisons une recherche dichotomique fait-elle au maximum ?", {"n": [1000, 500, 4000]},
      lambda n: (int(log2(n))+1, n//2, n, int(log2(n))*2+4), "", "L'intervalle est divisé par 2 à chaque étape : ⌊log₂ {n}⌋ + 1 = {ans}."),
    T("L", "Programmation objet", "class A:\n    def f(self): return 'A'\n    def g(self): return self.f()\nclass B(A):\n    def f(self): return 'B'\nQue renvoie B().g() ?", "'B'", "'A'", "Une erreur : g n'existe pas dans B", "None", "g est héritée, mais self.f() appelle la version redéfinie dans B : c'est le polymorphisme."),
    T("L", "SQL", "Clients : 3 lignes. Commandes : 4 lignes, toutes du client 1.\nCombien de lignes renvoie\nSELECT * FROM Clients c LEFT JOIN Commandes o ON o.client_id = c.id ?", "6", "4", "3", "12", "4 lignes pour le client 1, plus une ligne avec NULL pour chacun des 2 autres clients."),
    T("L", "API REST", "Un client envoie deux fois la même requête à cause d'une coupure réseau. Quelle méthode risque de créer deux ressources ?", "POST", "PUT", "DELETE", "GET", "GET, PUT et DELETE sont idempotentes ; POST ne l'est pas."),
    T("L", "API REST", "Un utilisateur connecté demande une ressource réservée aux administrateurs. Quel code HTTP le serveur doit-il renvoyer ?", "403", "401", "404", "500", "401 signifie « non authentifié » ; ici l'identité est connue mais le droit manque."),
    T("L", "Git", "Un commit défectueux a déjà été poussé sur la branche partagée. Quelle commande annule ses effets sans réécrire l'historique ?", "git revert", "git reset --hard", "git commit --amend", "git rebase -i", "revert crée un nouveau commit inverse : les collègues gardent un historique cohérent."),
    T("L", "Conception", "Une application doit prévenir plusieurs modules à chaque changement d'état d'une commande, sans les connaître. Quel patron convient ?", "Observateur", "Singleton", "Fabrique", "Adaptateur", "Les modules s'abonnent et sont notifiés : le sujet reste indépendant d'eux."),
    T("L", "Bases de données", "Commande(id_commande, id_produit, nom_produit, quantite), clé (id_commande, id_produit). Quelle forme normale est violée ?", "2NF", "1NF", "BCNF seulement", "Aucune", "nom_produit dépend seulement de id_produit, une partie de la clé."),
    T("M", "Transactions", "Deux transactions lisent un solde de 100, retirent chacune 80, puis écrivent. Les deux réussissent. Quelle anomalie s'est produite ?", "Mise à jour perdue", "Lecture fantôme", "Lecture sale", "Interblocage", "La seconde écriture écrase la première ; il faut un verrou (SELECT FOR UPDATE) ou SERIALIZABLE."),
    T("M", "Architecture", "Une commande touche trois microservices ayant chacun leur base. Quelle approche garde la cohérence sans transaction distribuée bloquante ?", "Une saga avec actions de compensation", "Un verrou global sur les trois bases", "Une jointure SQL entre les trois bases", "Un cache partagé entre les services", "Chaque étape est locale ; en cas d'échec, les étapes précédentes sont compensées."),
    N("M", "Performance", "Un cache répond en 2 ms et la base en 50 ms (le cache est consulté avant). Le taux de succès du cache est de {h} %. Quel est le temps moyen de réponse ?", {"h": [80, 90, 95]},
      lambda h: (2+50*(100-h)/100, 50*(100-h)/100, 26, 2+50*h/100), "ms", "2 + (1 − {h} %) × 50 = {ans}."),
],
"data": [
    T("B", "Statistiques", "Les salaires d'une équipe sont 1, 1, 2, 2 et 24 milliers de dinars. Quelle mesure décrit le mieux le salaire typique ?", "La médiane : 2", "La moyenne : 6", "Le maximum : 24", "L'étendue : 23", "La valeur extrême 24 tire la moyenne vers le haut ; la médiane y résiste."),
    N("B", "Probabilités", "Un test détecte 90 % des malades et donne 10 % de faux positifs. {p} % de la population est malade. Quelle est la probabilité d'être malade si le test est positif ?", {"p": [1, 5, 20]},
      lambda p: (90*p/(90*p+10*(100-p))*100, 90, 100-p, 90*p/100), "%", "Bayes : 0,9 × {p} / (0,9 × {p} + 0,1 × (100 − {p})) = {ans}.", 1),
    N("B", "Statistiques", "Une droite de régression donne : note = 6 + 1,5 × heures de travail. Quelle note prévoit-elle pour {h} heures ?", {"h": [2, 4, 6]},
      lambda h: (6+1.5*h, 7.5*h, 1.5*h, 6+h), "", "6 + 1,5 × {h} = {ans}."),
    N("L", "Évaluation de modèle", "Vrais positifs : 40. Faux positifs : 10. Faux négatifs : {f}. Quel est le rappel ?", {"f": [10, 20, 60]},
      lambda f: (40/(40+f)*100, 80 if f != 10 else 50, 40/(50+f)*100, f/(40+f)*100), "%", "Rappel = VP/(VP + FN) = 40/(40 + {f}) = {ans}.", 1),
    T("L", "Apprentissage", "Un modèle a 99 % de précision à l'entraînement et 71 % en validation. Quelle action est la plus adaptée ?", "Ajouter de la régularisation ou des données", "Augmenter la profondeur du modèle", "Entraîner beaucoup plus longtemps", "Retirer les données de validation", "L'écart révèle un surapprentissage : il faut réduire la variance."),
    T("L", "SQL", "On veut les villes ayant plus de 100 clients. Quelle clause complète la requête ?\nSELECT ville, COUNT(*) FROM clients GROUP BY ville …", "HAVING COUNT(*) > 100", "WHERE COUNT(*) > 100", "ORDER BY COUNT(*) > 100", "LIMIT 100", "WHERE filtre les lignes avant le regroupement ; HAVING filtre les groupes."),
    T("L", "Classification", "99 % des transactions sont normales. Un modèle prédit toujours « normale ». Quel est son problème ?", "Exactitude de 99 % mais rappel nul sur les fraudes", "Exactitude de 1 % mais rappel parfait", "Précision et rappel de 99 % sur les fraudes", "Aucun : 99 % est un bon résultat", "Avec des classes déséquilibrées, l'exactitude est trompeuse."),
    T("L", "Clustering", "Avant un k-means sur l'âge (0–100) et le revenu (0–100 000), quelle étape est indispensable ?", "Mettre les variables à la même échelle", "Étiqueter chaque individu", "Supprimer la variable âge", "Trier les individus par revenu", "La distance euclidienne serait dominée par le revenu."),
    T("L", "Pandas", "df a les colonnes ville et ventes. Quelle instruction donne le total des ventes par ville ?", "df.groupby('ville')['ventes'].sum()", "df['ventes'].sum('ville')", "df.sort_values('ville')['ventes']", "df['ville'].groupby('ventes').sum()", "On regroupe par ville puis on additionne la colonne ventes."),
    T("L", "Préparation", "Une variable « couleur » vaut rouge, vert ou bleu. Pourquoi éviter de la coder 1, 2, 3 dans une régression linéaire ?", "Le modèle y verrait un ordre et des écarts qui n'existent pas", "Une régression n'accepte pas les entiers", "Cela crée des valeurs manquantes", "Cela augmente trop le nombre de colonnes", "On utilise plutôt un encodage one-hot."),
    T("M", "Validation", "On normalise tout le jeu de données, puis on fait une validation croisée. Quel est le problème ?", "Une fuite d'information du jeu de validation vers l'entraînement", "La normalisation empêche la convergence", "Les plis deviennent de taille différente", "Aucun, car la cible n'est pas utilisée", "La moyenne et l'écart-type doivent être calculés sur les seules données d'entraînement de chaque pli."),
    T("M", "Régularisation", "On veut qu'un modèle linéaire mette à zéro les coefficients des variables inutiles. Quelle pénalité choisir ?", "L1 (Lasso)", "L2 (Ridge)", "Dropout", "Aucune pénalité", "La pénalité L1 produit des solutions creuses ; L2 réduit les coefficients sans les annuler."),
    N("M", "Deep learning", "Une couche d'attention traite une séquence de {n} jetons. Par combien le nombre de scores d'attention est-il multiplié si la longueur est multipliée par 3 ?", {"n": [500, 1000]},
      lambda n: (9, 3, 6, 27), "", "Il y a n² scores : 3² = {ans}."),
],
"embarque": [
    N("B", "Conversion analogique-numérique", "Un convertisseur 10 bits (1024 niveaux) mesure de 0 à 5 V. Quelle tension correspond environ à la valeur {v} ?", {"v": [256, 512, 768]},
      lambda v: (v*5/1024, v/1024, v*5/256, 5-v/1024), "V", "U = {v} × 5/1024 = {ans}."),
    N("B", "PWM", "Un signal PWM 0–5 V a un rapport cyclique de {d} %. Quelle est sa tension moyenne ?", {"d": [20, 40, 80]},
      lambda d: (d*0.05, 5-d*0.05, 5, d/10), "V", "5 V × {d} % = {ans}."),
    N("B", "Autonomie", "Un capteur consomme en moyenne {i} mA sur une batterie de 2400 mAh. Quelle est son autonomie théorique ?", {"i": [2, 5, 10]},
      lambda i: (2400/i, 2400*i, 2400/i/24, 1200/i), "h", "2400/{i} = {ans}."),
    T("L", "Langage C", "uint8_t r = 0b00001010;\nr |= (1 << 2);\nQue vaut r ?", "0b00001110", "0b00001000", "0b00001100", "0b00000010", "Le OU binaire met le bit 2 à 1 sans changer les autres bits."),
    T("L", "Langage C", "int t[3] = {10, 20, 30};\nint *p = t;\nQue vaut *(p + 1) ?", "20", "11", "10", "30", "p + 1 avance d'un élément (et non d'un octet) : c'est t[1]."),
    T("L", "Bus de communication", "On doit relier 10 capteurs lents avec seulement deux fils de signal. Quel bus choisir ?", "I2C", "SPI", "UART", "HDMI", "I2C partage SDA et SCL et distingue les capteurs par leur adresse ; SPI demande une ligne de sélection par capteur."),
    T("L", "Interruptions", "Quelle pratique est recommandée dans une routine d'interruption ?", "Lever un indicateur et traiter la donnée dans la boucle principale", "Attendre avec delay() la fin du traitement", "Afficher un long message sur le port série", "Allouer de la mémoire avec malloc()", "Une interruption doit rester très courte pour ne pas bloquer les autres."),
    T("L", "MQTT", "Un capteur publie sur « maison/salon/temp ». Quel abonnement reçoit la température de toutes les pièces, et rien d'autre ?", "maison/+/temp", "maison/#", "maison/*/temp", "+/temp", "« + » remplace exactement un niveau ; « # » recevrait aussi tous les autres sujets."),
    T("L", "Logique", "Quelle est la forme simplifiée de A·B + A·(NON B) ?", "A", "B", "A·B", "A + B", "On factorise : A·(B + NON B) = A."),
    N("L", "Liaison série", "Une liaison UART à {b} bauds utilise 1 bit de start, 8 bits de données et 1 bit de stop. Combien d'octets transmet-elle par seconde ?", {"b": [9600, 19200, 115200]},
      lambda b: (b//10, b//8, b//9, b), "", "10 bits par octet : {b}/10 = {ans}."),
    T("M", "Temps réel", "Une tâche prioritaire attend un mutex détenu par une tâche basse, elle-même préemptée par une tâche moyenne. Quel mécanisme corrige ce problème ?", "L'héritage de priorité", "Une pile plus grande", "Une fréquence d'horloge plus élevée", "Le passage en ordonnancement coopératif de la tâche haute", "C'est une inversion de priorité : la tâche basse hérite temporairement de la priorité haute."),
    N("M", "Ordonnancement", "Trois tâches périodiques (durée/période en ms) : 1/4, 2/8 et {c}/20. Quelle est la charge du processeur ?", {"c": [2, 4, 6]},
      lambda c: (50+c*5, 50, (3+c)/32*100, 25+c*5), "%", "U = 1/4 + 2/8 + {c}/20 = {ans}.", 1),
    T("M", "Sécurité", "Quel élément garantit qu'un microcontrôleur n'exécute qu'un firmware du fabricant après une mise à jour OTA ?", "La vérification de sa signature numérique au démarrage", "Le chiffrement Wi-Fi WPA2", "Un CRC32 calculé sur l'image", "Un numéro de version croissant", "Un CRC détecte une erreur mais peut être recalculé par un attaquant ; une signature non."),
],
"energie": [
    N("B", "Énergie", "Un chauffe-eau de {p} W fonctionne 3 h. Quelle énergie consomme-t-il ?", {"p": [1500, 2000, 2400]},
      lambda p: (p*3/1000, p/3000, p*3, p*3.6*3/1000), "kWh", "{p} W × 3 h = {ans}."),
    N("B", "Photovoltaïque", "Une installation de {p} kWc reçoit l'équivalent de 5 h de plein soleil par jour, avec un rendement global de 80 %. Quelle énergie produit-elle par jour ?", {"p": [3, 5, 6]},
      lambda p: (p*4, p*5, p*5/0.8, p*0.8), "kWh", "{p} × 5 × 0,8 = {ans}."),
    N("B", "Transformateur", "Un transformateur idéal 230 V a 1000 spires au primaire et {n} au secondaire. Quelle est la tension secondaire ?", {"n": [50, 100, 200]},
      lambda n: (0.23*n, 230000/n, 230-n, 2.3*n), "V", "U₂ = 230 × {n}/1000 = {ans}."),
    N("L", "Puissances", "Un moteur monophasé absorbe {i} A sous 230 V avec un facteur de puissance de 0,8. Quelle est sa puissance active ?", {"i": [5, 10, 15]},
      lambda i: (184*i, 230*i, 138*i, 230*i/0.8), "W", "P = U·I·cos φ = 230 × {i} × 0,8 = {ans}.", 1),
    T("L", "Compensation", "Quel composant ajoute-t-on en parallèle d'un atelier de moteurs pour relever son facteur de puissance ?", "Une batterie de condensateurs", "Une bobine", "Une résistance", "Un disjoncteur différentiel", "Les condensateurs fournissent la puissance réactive consommée par les moteurs."),
    N("L", "Machine asynchrone", "Une machine asynchrone à 4 pôles alimentée en 50 Hz tourne à {n} tr/min. Quel est son glissement ?", {"n": [1440, 1455, 1425]},
      lambda n: ((1500-n)/15, (1500-n)/n*100+2, (3000-n)/30, 1500-n), "%", "Synchronisme : 1500 tr/min ; g = (1500 − {n})/1500 = {ans}.", 1),
    N("L", "Triphasé", "Un récepteur triphasé équilibré absorbe {i} A sous 400 V entre phases, cos φ = 1. Quelle est sa puissance ?", {"i": [10, 20, 32]},
      lambda i: (sqrt(3)*0.4*i, 0.4*i, 1.2*i, 0.4*i/sqrt(3)), "kW", "P = √3·U·I = √3 × 400 × {i} = {ans}."),
    N("L", "Pertes en ligne", "À puissance transportée égale, on multiplie la tension d'une ligne par {k}. Par combien les pertes Joule sont-elles divisées ?", {"k": [3, 4, 5]},
      lambda k: (k*k, k, 2*k, k**3), "", "Le courant est divisé par {k} et les pertes RI² par {k}² = {ans}."),
    N("L", "Électronique de puissance", "Un hacheur abaisseur idéal est alimenté en 48 V avec un rapport cyclique de {a}. Quelle est la tension moyenne de sortie ?", {"a": [0.25, 0.4, 0.75]},
      lambda a: (48*a, 48/a, 48*(1-a), 48/(1-a)), "V", "U = α·E = {a} × 48 = {ans}.", 1),
    T("L", "Photovoltaïque", "Quand la température d'un module photovoltaïque augmente, à éclairement constant, que devient sa puissance maximale ?", "Elle diminue, surtout parce que la tension baisse", "Elle augmente, car le courant double", "Elle reste constante", "Elle diminue, car le courant s'annule", "La tension à vide baisse d'environ 0,3 à 0,4 % par °C."),
    T("M", "Stabilité", "Pourquoi une forte part d'onduleurs photovoltaïques rend-elle la fréquence du réseau plus sensible aux perturbations ?", "Elle réduit l'inertie tournante couplée au réseau", "Elle augmente la fréquence nominale", "Elle supprime la puissance réactive", "Elle augmente l'impédance des charges", "Moins de machines synchrones signifie moins d'énergie cinétique pour freiner les variations."),
    T("M", "Commande", "Dans la commande vectorielle d'une machine asynchrone (flux rotorique orienté sur l'axe d), que règle le courant iq ?", "Le couple", "Le flux", "La fréquence du réseau", "La température", "id fixe le flux et iq le couple, comme dans une machine à courant continu."),
    T("M", "Qualité de l'énergie", "Quels harmoniques de courant dominent dans un redresseur triphasé à diodes à 6 impulsions ?", "Les rangs 5 et 7", "Les rangs 2 et 4", "Les rangs 3 et 9", "Le rang 6 seulement", "Rangs 6k ± 1 : 5, 7, 11, 13…"),
],
"mecatronique": [
    N("B", "Transmission", "Un pignon de 20 dents entraîne une roue de {z} dents. Le moteur tourne à 1500 tr/min. Quelle est la vitesse de la roue ?", {"z": [40, 60, 100]},
      lambda z: (30000/z, 75*z, 1500-z, 1500), "tr/min", "N₂ = 1500 × 20/{z} = {ans}.", 0),
    N("B", "Pneumatique", "Un vérin a un piston de 20 cm² sous une pression de {p} bar (1 bar = 10 N/cm²). Quelle force théorique exerce-t-il ?", {"p": [4, 6, 8]},
      lambda p: (200*p, 20*p, 20/p, 2000*p), "N", "F = p·S = {p} × 10 × 20 = {ans}."),
    N("B", "Mécanique", "Un moteur fournit un couple de {c} N·m à 100 rad/s. Quelle est sa puissance ?", {"c": [2, 5, 8]},
      lambda c: (100*c, 100/c, c/100, 100*c*9.55), "W", "P = C·ω = {c} × 100 = {ans}."),
    N("L", "Asservissement", "Une boucle à retour unitaire a un gain statique de boucle ouverte K = {k}. Quelle est l'erreur statique pour un échelon unité ?", {"k": [4, 9, 19]},
      lambda k: (1/(1+k), 1/k, k/(1+k), 0), "", "Système de classe 0 : ε = 1/(1 + K) = 1/(1 + {k}) = {ans}.", 3),
    T("L", "Régulation PID", "Une régulation proportionnelle stable laisse un écart permanent. Quelle action l'annule ?", "L'action intégrale", "L'action dérivée", "Une réduction du gain", "Un filtre passe-bas sur la mesure", "L'intégrale continue d'augmenter la commande tant que l'erreur n'est pas nulle."),
    N("L", "Asservissement", "H(p) = 5/(1 + {t}p). Après combien de temps la réponse à un échelon atteint-elle environ 95 % de sa valeur finale ?", {"t": [2, 3, 4]},
      lambda t: (3*t, t, 5*t, 0.95*t), "s", "Premier ordre : t₉₅ ≈ 3τ = 3 × {t} = {ans}."),
    T("L", "Automatisme", "Dans un GRAFCET, quand une transition est-elle franchie ?", "Quand l'étape précédente est active et la réceptivité vraie", "Dès que la réceptivité est vraie", "Dès que l'étape précédente est active", "Quand toutes les étapes sont inactives", "La transition doit être validée et sa réceptivité vraie."),
    N("L", "Capteurs", "Un codeur incrémental de {n} impulsions par tour est lu en quadrature (×4). Quelle est la résolution angulaire ?", {"n": [100, 250, 500]},
      lambda n: (90/n, 360/n, 1440/n, 180/n), "°", "360°/(4 × {n}) = {ans}.", 3),
    T("L", "Robotique", "Combien d'axes indépendants au minimum faut-il à un robot pour placer ET orienter librement une pièce dans l'espace ?", "6", "3", "4", "5", "Trois translations et trois rotations."),
    T("L", "Capteurs", "Quel capteur détecte sans contact une pièce en plastique opaque ?", "Un capteur capacitif", "Un capteur inductif", "Un interrupteur mécanique", "Un thermocouple", "Un capteur inductif ne détecte que les métaux."),
    T("M", "Stabilité", "On augmente le gain d'une boucle dont la marge de phase est de 10°. Que risque-t-on, sachant que la phase décroît avec la fréquence ?", "L'instabilité, car la marge de phase diminue encore", "Une erreur statique plus grande", "Une réponse plus lente et mieux amortie", "Aucun changement de la réponse", "La pulsation de coupure augmente et la phase s'approche de −180°."),
    T("M", "Estimation", "Dans un filtre de Kalman, le bruit de mesure R devient très grand. Que fait le filtre ?", "Il fait davantage confiance au modèle", "Il fait davantage confiance au capteur", "Il ignore le modèle", "Il augmente le gain de Kalman", "Le gain K diminue quand R augmente."),
    N("M", "Robotique", "Un bras plan a deux segments de 0,5 m et 0,3 m, avec θ₁ = 0° et θ₂ = {t}° (relatif). Quelle est l'abscisse de l'extrémité ?", {"t": [60, 90, 180]},
      lambda t: (0.5+0.3*{60: .5, 90: 0, 180: -1}[t], 0.8, 0.3+0.5*{60: .5, 90: 0, 180: -.6}[t], 0.4), "m", "x = 0,5·cos θ₁ + 0,3·cos(θ₁ + θ₂) = {ans}."),
],
"civil": [
    N("B", "Résistance des matériaux", "Un poteau carré de 20 cm de côté porte {f} kN. Quelle est la contrainte de compression ?", {"f": [200, 400, 600]},
      lambda f: (f/40, f/20, f/400, f*0.04), "MPa", "σ = N/S = {f} 000 N / 40 000 mm² = {ans}."),
    N("B", "Statique", "Une poutre de 6 m sur deux appuis porte une charge uniforme de {q} kN/m. Quelle est la réaction de chaque appui ?", {"q": [10, 15, 20]},
      lambda q: (3*q, 6*q, q, 4.5*q), "kN", "La charge totale {q} × 6 se partage en deux : {ans}."),
    T("B", "Béton", "On ajoute de l'eau à un béton pour le rendre plus fluide, sans changer le ciment. Quel est l'effet principal ?", "Sa résistance diminue", "Sa résistance augmente", "Son poids double", "Sa prise devient instantanée", "Un rapport eau/ciment plus élevé laisse plus de pores dans le béton durci."),
    N("L", "Flexion", "Une poutre de {l} m sur deux appuis simples porte 20 kN/m uniformément. Quel est le moment fléchissant maximal ?", {"l": [4, 6, 8]},
      lambda l: (2.5*l*l, 5*l*l, 20*l*l, 1.25*l*l), "kN·m", "M = qL²/8 = 20 × {l}²/8 = {ans}.", 1),
    N("L", "Béton armé", "Un tirant doit reprendre {n} kN avec un acier dont la contrainte de calcul est 435 MPa. Quelle section d'acier faut-il ?", {"n": [174, 261, 435]},
      lambda n: (n/43.5, n/4.35, n/50, n/40*0.5), "cm²", "A = {n} 000/435 mm² = {ans}.", 1),
    T("L", "Béton armé", "Quel est le rôle principal des cadres (armatures transversales) d'une poutre ?", "Reprendre l'effort tranchant", "Reprendre la flexion à mi-portée", "Alléger la poutre", "Protéger le béton du feu", "Ils cousent les fissures inclinées dues au cisaillement près des appuis."),
    N("L", "Géotechnique", "Un sol sec de poids volumique 18 kN/m³ a un coefficient de poussée Ka = 1/3. Quelle est la poussée horizontale à {h} m de profondeur ?", {"h": [2, 3, 5]},
      lambda h: (6*h, 18*h, 54*h, 3*h), "kPa", "σₕ = Ka·γ·h = 18 × {h}/3 = {ans}."),
    N("L", "Fondations", "Une semelle carrée doit transmettre {n} kN à un sol admettant 200 kPa. Quel est le côté minimal ?", {"n": [450, 1250]},
      lambda n: (sqrt(n/200), n/200, sqrt(200/n), n/400), "m", "Surface = {n}/200 m², côté = racine de la surface = {ans}."),
    N("L", "Hydraulique", "Une conduite de 0,1 m² de section transporte {q} L/s. Quelle est la vitesse moyenne de l'eau ?", {"q": [50, 150, 200]},
      lambda q: (q/100, q/10, 100/q+0.01, q/1000), "m/s", "v = Q/S = ({q}/1000)/0,1 = {ans}."),
    N("L", "Résistance des matériaux", "Une barre d'acier de 2 m (E = 200 GPa) subit une contrainte de {s} MPa. Quel est son allongement ?", {"s": [50, 100, 200]},
      lambda s: (s/100, s/10, s/200, s/1000), "mm", "ΔL = σL/E = {s} × 2000/200 000 = {ans}.", 3),
    T("M", "Stabilité", "On encastre les deux extrémités d'un poteau bi-articulé. Par combien sa charge critique d'Euler est-elle multipliée ?", "4", "2", "8", "16", "La longueur de flambement passe de L à L/2 et la charge varie en 1/L²."),
    T("M", "Précontrainte", "Laquelle de ces pertes de précontrainte est une perte différée ?", "Le fluage du béton", "Le frottement du câble dans la gaine", "Le recul d'ancrage", "Le raccourcissement élastique du béton", "Fluage, retrait et relaxation se développent dans le temps ; les autres sont instantanées."),
    T("M", "Géotechnique", "Une couche d'argile drainée sur ses deux faces ne l'est plus que sur une seule. Que devient la durée de consolidation ?", "Elle est multipliée par 4", "Elle est multipliée par 2", "Elle est divisée par 2", "Elle ne change pas", "t est proportionnel au carré du chemin de drainage, qui double."),
],
"mecanique": [
    N("B", "Résistance des matériaux", "Une barre de 100 mm² de section est tirée par {f} kN. Quelle est la contrainte ?", {"f": [5, 12, 20]},
      lambda f: (10*f, f, f/10, 100*f), "MPa", "σ = F/S = {f} 000/100 = {ans}."),
    N("B", "Mécanique", "Une clé de {l} cm est poussée perpendiculairement avec 100 N. Quel couple exerce-t-elle ?", {"l": [20, 30, 50]},
      lambda l: (l, 100*l, 100/l, l/10), "N·m", "C = F × d = 100 × {l}/100 = {ans}.", 1),
    N("B", "Thermodynamique", "Un moteur reçoit {q} kJ de chaleur et fournit 300 kJ de travail. Quel est son rendement ?", {"q": [750, 1000, 1200]},
      lambda q: (30000/q, 100-30000/q, q/3, 30000/(q-300)), "%", "η = W/Q = 300/{q} = {ans}.", 1),
    N("L", "Dimensionnement", "Un acier a une limite élastique de 300 MPa. La contrainte de service est {s} MPa. Quel est le coefficient de sécurité ?", {"s": [100, 120, 150]},
      lambda s: (300/s, s/300, (300-s)/100, 300/s+1), "", "s = Re/σ = 300/{s} = {ans}."),
    N("L", "Usinage", "On tourne un cylindre de {d} mm de diamètre à une vitesse de coupe de 100 m/min. Quelle est la fréquence de rotation ?", {"d": [20, 40, 50]},
      lambda d: (100000/(pi*d), 100000/d, 200000/(pi*d), 1000/(pi*d)), "tr/min", "N = 1000·Vc/(π·D) = {ans}.", 0),
    T("L", "Tolérances", "Que donne un ajustement Ø30 H7/g6 ?", "Un jeu dans tous les cas", "Un serrage dans tous les cas", "Un jeu ou un serrage selon les pièces", "Un ajustement sans tolérance", "L'alésage H est au-dessus de la cote nominale et l'arbre g au-dessous."),
    T("L", "Matériaux", "Quel traitement augmente la dureté d'un acier à 0,45 % de carbone en formant de la martensite ?", "La trempe", "Le recuit", "La normalisation lente au four", "Le revenu à 600 °C", "Un refroidissement rapide depuis l'austénite empêche la formation de perlite."),
    N("L", "Torsion", "Le diamètre d'un arbre plein est multiplié par {k}, à couple égal. Par combien la contrainte maximale de torsion est-elle divisée ?", {"k": [2, 3]},
      lambda k: (k**3, k**2, k, k**4), "", "τ = 16C/(πd³) : la contrainte varie en 1/d³, soit {k}³ = {ans}."),
    N("L", "Mécanique des fluides", "Le diamètre d'une conduite est divisé par 2. L'eau arrivait à {v} m/s. Quelle est la nouvelle vitesse ?", {"v": [1, 1.5, 3]},
      lambda v: (4*v, 2*v, v/2, v/4), "m/s", "La section est divisée par 4, donc la vitesse est multipliée par 4 : {ans}."),
    N("L", "Transfert thermique", "Une paroi de 1 m² et 10 cm d'épaisseur (λ = {k} W/(m·K)) sépare deux milieux à 40 K d'écart. Quel flux la traverse par conduction ?", {"k": [0.5, 1, 2]},
      lambda k: (400*k, 40*k, 4*k, 4000*k), "W", "Φ = λ·S·ΔT/e = {k} × 40/0,1 = {ans}."),
    T("M", "Fatigue", "Une pièce casse après un million de cycles sous une contrainte inférieure à sa limite élastique. Quelle est la cause la plus probable ?", "La fatigue, amorcée à une concentration de contrainte", "Le fluage à température ambiante", "Un dépassement de la résistance à la traction", "Le flambement", "Une contrainte répétée propage une fissure bien en dessous de Re."),
    N("M", "Critère de von Mises", "Un point subit σ = {s} MPa et τ = 40 MPa. Quelle est la contrainte équivalente de von Mises ?", {"s": [100, 120]},
      lambda s: (sqrt(s*s+4800), s+40, sqrt(s*s+1600), sqrt(s*s+6400)), "MPa", "σeq = √(σ² + 3τ²) = {ans}.", 0),
    T("M", "Éléments finis", "En raffinant le maillage, la contrainte dans un angle vif rentrant augmente sans se stabiliser. Pourquoi ?", "C'est une singularité géométrique ; il faut modéliser le congé réel", "Le matériau est mal choisi", "Les éléments sont trop petits pour le solveur", "Le chargement est trop faible", "La solution élastique théorique est infinie à un angle rentrant sans rayon."),
],
"industriel": [
    N("B", "Productivité", "Une machine produit {n} pièces en 8 h, dont 5 % de rebuts. Combien de pièces bonnes produit-elle par heure ?", {"n": [400, 800, 960]},
      lambda n: (n*0.95/8, n/8, n*0.05/8, n*1.05/8), "", "{n} × 0,95/8 = {ans}.", 1),
    N("B", "Gestion des stocks", "On consomme {d} pièces par jour, le délai de livraison est de 5 jours et le stock de sécurité de 100 pièces. À quel niveau faut-il commander ?", {"d": [40, 60, 80]},
      lambda d: (5*d+100, 5*d, 5*d-100, d+100), "pièces", "{d} × 5 + 100 = {ans}."),
    T("B", "Production", "Trois postes en série traitent une pièce en 2, 5 et 3 minutes. Quelle est la cadence maximale de la ligne ?", "12 pièces/h", "6 pièces/h", "30 pièces/h", "20 pièces/h", "Le poste le plus lent (5 min) est le goulot : 60/5 = 12."),
    N("L", "TRS", "Disponibilité {a} %, performance 90 %, qualité 95 %. Quel est le taux de rendement synthétique ?", {"a": [70, 80, 90]},
      lambda a: (a*0.855, (a+185)/3, a, a*0.9), "%", "TRS = {a} % × 90 % × 95 % = {ans}.", 1),
    N("L", "Gestion des stocks", "Demande annuelle : {d} unités. Coût de commande : 50 DT. Coût de possession : 4 DT par unité et par an. Quelle est la quantité économique ?", {"d": [1600, 2500, 6400]},
      lambda d: (sqrt(25*d), sqrt(12.5*d), 25*d, d/50), "unités", "Q = √(2·D·S/H) = √(2 × {d} × 50/4) = {ans}.", 0),
    N("L", "Lean", "Une équipe dispose de 420 min par jour pour une demande de {d} pièces. Quel est le takt time ?", {"d": [105, 140, 210]},
      lambda d: (420/d, d/420, 480/d, 210/d), "min", "420/{d} = {ans}."),
    T("L", "Gestion de projet", "Tâches : A (3 j), B (5 j) après A, C (2 j) après A, D (4 j) après B et C. Quelle est la durée minimale du projet ?", "12 jours", "9 jours", "14 jours", "10 jours", "Chemin critique A–B–D : 3 + 5 + 4 = 12."),
    N("L", "Qualité", "Tolérance 50 ± 0,3 mm ; procédé centré, écart-type {s} mm. Quelle est la capabilité Cp ?", {"s": [0.05, 0.1, 0.075]},
      lambda s: (0.1/s, 0.3/s, 0.6/s, 0.05/s), "", "Cp = 0,6/(6 × {s}) = {ans}."),
    T("L", "Qualité", "Une carte de contrôle montre 9 points consécutifs du même côté de la moyenne, tous dans les limites. Que conclure ?", "Une cause spéciale a probablement décalé le procédé", "Le procédé est parfaitement stable", "Il faut élargir les limites", "Les pièces sont toutes hors tolérance", "Une telle série a une probabilité d'environ 0,4 % si le procédé est centré."),
    N("L", "MRP", "Besoin brut : {b} pièces. Stock : 40. Livraison attendue : 30. Stock de sécurité : 20. Quel est le besoin net ?", {"b": [100, 150, 200]},
      lambda b: (b-50, b-70, b-90, b), "pièces", "{b} − 40 − 30 + 20 = {ans}."),
    T("M", "Optimisation", "À l'optimum d'un programme linéaire, une contrainte de ressource n'est pas saturée. Que vaut son prix dual ?", "0", "Le coût de la ressource", "L'infini", "1", "Écarts complémentaires : une ressource excédentaire n'a pas de valeur marginale."),
    N("M", "Files d'attente", "File M/M/1 : {l} clients arrivent par heure et le serveur en traite 10. Quel est le nombre moyen de clients dans le système ?", {"l": [6, 8, 9]},
      lambda l: (l/(10-l), l/10, l*l/(10*(10-l)), 1/(10-l)), "", "L = λ/(μ − λ) = {l}/(10 − {l}) = {ans}."),
    T("M", "Ordonnancement", "Deux machines en série (M1 puis M2). Durées : A (3, 6), B (5, 2), C (1, 4). Quel ordre donne la règle de Johnson ?", "C, A, B", "A, B, C", "B, A, C", "C, B, A", "M1 < M2 : C puis A par durée M1 croissante ; ensuite B, dont M2 est la plus courte."),
],
"procedes": [
    N("B", "Bilan de matière", "On mélange 100 kg d'une solution à 10 % de sel et {m} kg d'eau pure. Quelle est la teneur finale en sel ?", {"m": [100, 150, 300]},
      lambda m: (1000/(100+m), 10, 1000/m if m != 100 else 7.5, 5000/(100+m) if m != 100 else 2.5), "%", "10 kg de sel dans {m} + 100 kg de solution : {ans}."),
    N("B", "Chimie", "Quelle quantité de matière contiennent {m} g d'hydroxyde de sodium (M = 40 g/mol) ?", {"m": [10, 20, 60]},
      lambda m: (m/40, 40/m, m*40, m/20), "mol", "n = m/M = {m}/40 = {ans}."),
    T("B", "Équilibre chimique", "N₂ + 3 H₂ ⇌ 2 NH₃ (tous gazeux). Quel effet a une hausse de pression à température constante ?", "Elle favorise la formation de NH₃", "Elle favorise la décomposition de NH₃", "Elle ne change pas l'équilibre", "Elle arrête la réaction", "Le Chatelier : l'équilibre se déplace vers le côté qui a le moins de moles de gaz (2 contre 4)."),
    N("L", "Cinétique", "Une réaction d'ordre 1 a une constante k = {k} min⁻¹. Quel est le temps de demi-réaction ?", {"k": [0.1, 0.05, 0.2]},
      lambda k: (log(2)/k, 1/k, 0.5/k, 2/k), "min", "t½ = ln 2/k = {ans}.", 1),
    N("L", "Mécanique des fluides", "De l'eau (ρ = 1000 kg/m³, μ = 10⁻³ Pa·s) circule à {v} m/s dans un tube de 2 cm. Quel est le nombre de Reynolds ?", {"v": [0.05, 0.5, 1]},
      lambda v: (20000*v, 200*v, 2000000*v, 10000*v), "", "Re = ρvD/μ = 1000 × {v} × 0,02/0,001 = {ans}."),
    N("L", "Transfert thermique", "On chauffe {m} kg/s d'eau de 20 °C à 60 °C (Cp = 4,18 kJ/(kg·K)). Quelle puissance faut-il ?", {"m": [0.5, 1, 2]},
      lambda m: (167.2*m, 250.8*m, 4.18*m, 40*m), "kW", "P = m·Cp·ΔT = {m} × 4,18 × 40 = {ans}.", 1),
    T("L", "Distillation", "Un mélange binaire a une volatilité relative proche de 1. Que conclure pour sa distillation ?", "Elle demande un très grand nombre de plateaux", "Elle se fait en un seul plateau", "Elle ne demande pas de chauffage", "Le produit lourd sort en tête", "Liquide et vapeur ont presque la même composition : la séparation est difficile."),
    N("L", "Réacteurs", "Un réacteur reçoit {f} mol/s de A et en rejette 2 mol/s. Quel est le taux de conversion ?", {"f": [5, 8, 10]},
      lambda f: ((f-2)/f*100, 200/f, 200/(f-2), (f-2)*10+5), "%", "X = ({f} − 2)/{f} = {ans}.", 1),
    N("L", "Pompage", "Une pompe élève 10 L/s d'eau de {h} m (g = 9,81). Quelle est la puissance hydraulique ?", {"h": [10, 20, 30]},
      lambda h: (0.0981*h, 0.981*h, 0.04905*h, 0.1962*h), "kW", "P = ρgQH = 1000 × 9,81 × 0,01 × {h} = {ans}."),
    T("L", "Échangeurs", "Pourquoi préfère-t-on souvent un échangeur à contre-courant à un échangeur à co-courant ?", "L'écart moyen de température est plus grand, donc la surface est plus petite", "Les deux fluides sortent toujours à la même température", "Les pertes de charge sont nulles", "Le débit des fluides est doublé", "À températures d'entrée et de sortie égales, l'écart logarithmique moyen est plus élevé."),
    T("M", "Réacteurs", "Pour une réaction d'ordre 1 et la même conversion, comment se comparent les volumes d'un réacteur piston et d'un réacteur agité continu ?", "Le réacteur piston est plus petit", "Le réacteur agité est plus petit", "Ils sont égaux", "Cela dépend seulement de la température", "Le réacteur agité travaille à la concentration de sortie, donc à la vitesse la plus faible."),
    T("M", "Sécurité des procédés", "Une réaction exothermique s'emballe. Pourquoi l'échauffement s'accélère-t-il ?", "La chaleur produite croît exponentiellement avec T, la chaleur évacuée linéairement", "La chaleur évacuée croît plus vite que la chaleur produite", "La réaction devient endothermique", "La capacité thermique devient infinie", "Loi d'Arrhenius contre échange proportionnel à l'écart de température."),
    T("M", "Distillation", "Dans la méthode de McCabe-Thiele, on travaille à reflux total. Que vaut le nombre de plateaux théoriques ?", "Il est minimal", "Il est maximal", "Il est infini", "Il est nul", "Les droites opératoires se confondent avec la diagonale. Le nombre infini correspond au reflux minimal."),
],
"sante": [
    N("B", "Calcul de débit", "Une perfusion de {v} mL doit passer en 8 h (20 gouttes = 1 mL). Quel est le débit ?", {"v": [500, 1000, 1500]},
      lambda v: (v*20/480, v/8, v*20/8, v/480), "gouttes/min", "{v} × 20/(8 × 60) = {ans}.", 0),
    N("B", "Calcul de dose", "On prescrit 15 mg/kg de paracétamol à un enfant de {p} kg. La solution contient 30 mg/mL. Quel volume faut-il donner ?", {"p": [10, 12, 20]},
      lambda p: (p/2, p*15, p*2, p/4), "mL", "{p} × 15 = dose en mg ; divisée par 30 mg/mL : {ans}."),
    T("B", "Hygiène", "Les mains d'un soignant sont visiblement souillées. Que doit-il faire ?", "Un lavage à l'eau et au savon", "Une friction hydroalcoolique seule", "Mettre des gants par-dessus", "Un essuyage avec une compresse sèche", "La solution hydroalcoolique est efficace seulement sur des mains visuellement propres."),
    T("L", "Urgence", "Un patient diabétique sous insuline est pâle, en sueur et tremblant ; sa glycémie est à 0,45 g/L. Il est conscient et avale bien. Quelle est la première action ?", "Donner environ 15 g de sucre rapide", "Injecter son insuline habituelle", "Le faire marcher", "Attendre le prochain repas", "C'est une hypoglycémie : on resucre, puis on contrôle la glycémie après 15 minutes."),
    T("L", "Surveillance", "Quel groupe de signes évoque une hémorragie interne débutante ?", "Tachycardie, pâleur, baisse de la tension", "Bradycardie, rougeur, hausse de la tension", "Fièvre isolée à 38 °C", "Somnolence et pouls lent bien frappé", "Le cœur accélère pour compenser la baisse du volume sanguin."),
    T("L", "Transfusion", "Dix minutes après le début d'une transfusion, le patient a des frissons et une douleur lombaire. Que faire en premier ?", "Arrêter la transfusion et garder la voie veineuse", "Ralentir la transfusion et surveiller", "Donner un antipyrétique et continuer", "Changer le côté de la perfusion", "On suspecte une incompatibilité ABO : on arrête immédiatement et on alerte le médecin."),
    T("L", "Prévention", "Quel patient a le risque d'escarre le plus élevé ?", "Patient alité, dénutri et incontinent", "Patient jeune opéré d'une main", "Patient valide sous antibiotique", "Patient hypertendu qui marche seul", "Immobilité, dénutrition et macération se cumulent."),
    T("L", "Pharmacologie", "Avant d'administrer de la digoxine, quel paramètre faut-il contrôler ?", "La fréquence cardiaque", "La température", "La diurèse des dernières 5 minutes", "La saturation après effort", "La digoxine ralentit le cœur ; en cas de bradycardie, on suspend et on prévient le médecin."),
    T("L", "Voies d'administration", "Pour une adrénaline dans un choc anaphylactique, hors réanimation, quelle voie est recommandée ?", "Intramusculaire, face externe de la cuisse", "Orale", "Sous-cutanée dans le bras", "Rectale", "L'absorption y est rapide et sûre, sans attendre une voie veineuse."),
    N("L", "Seringue électrique", "Une seringue de 50 mL contient {q} mg de médicament. On prescrit 2 mg/h. Quel débit faut-il régler ?", {"q": [20, 25]},
      lambda q: (100/q, q/25, 2*q, q/100), "mL/h", "Concentration = {q}/50 mg/mL ; débit = 2 divisé par cette concentration = {ans}.", 1),
    T("M", "Gazométrie", "pH = 7,28 ; PaCO₂ = 60 mmHg ; HCO₃⁻ = 27 mmol/L. Quel est ce trouble ?", "Acidose respiratoire", "Acidose métabolique", "Alcalose respiratoire", "Alcalose métabolique", "Le pH est bas et la PaCO₂ élevée explique l'acidose."),
    T("M", "Sepsis", "Un patient en sepsis a une pression artérielle de 80/40 mmHg. Quelle pression artérielle moyenne vise-t-on en première intention ?", "Au moins 65 mmHg", "Au moins 40 mmHg", "Au moins 100 mmHg", "Exactement 53 mmHg", "La cible initiale recommandée est une PAM ≥ 65 mmHg ; ici elle vaut environ 53."),
    N("M", "Lecture critique", "Un traitement fait passer le taux de complications de {a} % à 5 %. Combien de patients faut-il traiter pour éviter une complication ?", {"a": [10, 25, 30]},
      lambda a: (100/(a-5), a-5, 100/a, a/5+1), "", "NST = 1/(réduction absolue du risque) = 100/({a} − 5) = {ans}.", 1),
],
"architecture": [
    N("B", "Escalier", "Un escalier a des marches de {h} cm de haut et {g} cm de giron. Que vaut 2h + g (loi de Blondel, confort entre 60 et 64 cm) ?", {"h": [16, 17], "g": [28, 29]},
      lambda h, g: (2*h+g, h+g, h+2*g, 2*(h+g)), "cm", "2 × {h} + {g} = {ans}."),
    N("B", "Urbanisme", "Un terrain de {t} m² a un coefficient d'utilisation foncière de 1,5. Quelle surface de plancher totale peut-on construire ?", {"t": [300, 400, 600]},
      lambda t: (1.5*t, t/1.5, t, 3*t), "m²", "{t} × 1,5 = {ans}.", 0),
    T("B", "Représentation", "Quel dessin montre la hauteur sous plafond et l'épaisseur des planchers ?", "La coupe verticale", "Le plan de masse", "Le plan de toiture", "Le plan de situation", "La coupe tranche le bâtiment verticalement et révèle ses hauteurs."),
    N("L", "Structure", "Un poteau central reprend une surface de plancher de {s} m² sur 3 niveaux chargés à 8 kN/m². Quelle charge arrive en pied, hors poids propre du poteau ?", {"s": [16, 20, 25]},
      lambda s: (24*s, 8*s, 3*s, 16*s), "kN", "{s} × 8 × 3 = {ans}."),
    T("L", "Thermique", "Une dalle de balcon en béton prolonge le plancher à travers une façade isolée par l'intérieur. Quel problème apparaît ?", "Un pont thermique avec risque de condensation", "Une meilleure inertie sans perte", "Une surchauffe de l'isolant", "Une ventilation naturelle excessive", "Le béton interrompt l'isolation et refroidit la surface intérieure."),
    T("L", "Structure", "À charge et section égales, comment varie la flèche d'une poutre sur deux appuis si sa portée double, sous charge uniforme par mètre ?", "Elle est multipliée par 16", "Elle est multipliée par 2", "Elle est multipliée par 4", "Elle est multipliée par 8", "f = 5qL⁴/(384EI) : la flèche varie en L⁴."),
    T("L", "Ventilation", "Comment obtenir la ventilation naturelle la plus efficace dans une pièce en été ?", "Des ouvertures opposées, dont une exposée au vent dominant", "Une seule grande fenêtre", "Deux fenêtres hautes sur le même mur", "Une porte intérieure fermée et une fenêtre", "La différence de pression entre façades crée un courant traversant."),
    N("L", "Acoustique", "Une salle de {v} m³ a une aire d'absorption équivalente de 40 m². Quel est son temps de réverbération (Sabine) ?", {"v": [200, 300, 500]},
      lambda v: (0.004*v, v/40, 0.16*40/v*10, 0.008*v), "s", "T = 0,16·V/A = 0,16 × {v}/40 = {ans}."),
    T("L", "Thermique", "Dans un climat à fortes variations entre jour et nuit, quel mur limite le mieux la surchauffe de l'après-midi ?", "Un mur lourd isolé par l'extérieur", "Un mur léger isolé par l'intérieur", "Un mur-rideau en simple vitrage", "Une cloison en plaque de plâtre", "L'inertie reste au contact de la pièce et décale le pic de chaleur."),
    T("L", "Accessibilité", "Quelle largeur de porte laisse passer un fauteuil roulant d'environ 70 cm avec une marge correcte ?", "90 cm", "60 cm", "70 cm", "65 cm", "Il faut environ 80 cm de passage utile, ce qu'offre une porte de 90 cm."),
    T("M", "BIM", "Sur la maquette fédérée, une gaine de ventilation traverse une poutre. Comment appelle-t-on et quand traite-t-on ce problème ?", "Un conflit (clash), à résoudre en phase de conception", "Un détail d'exécution, à régler sur le chantier", "Une tolérance normale, à ignorer", "Une erreur d'export, à effacer du modèle", "Déplacer une gaine dans la maquette coûte bien moins que percer une poutre."),
    T("M", "Cycle de vie", "Dans l'analyse du cycle de vie d'un béton courant, quelle étape émet le plus de CO₂ ?", "La fabrication du clinker du ciment", "Le malaxage à la centrale", "Le transport du sable local", "La vibration sur le chantier", "La décarbonatation du calcaire et la cuisson à environ 1450 °C dominent."),
    T("M", "Réhabilitation", "On veut supprimer un mur porteur au rez-de-chaussée d'un immeuble ancien. Quelle est la première étape ?", "Diagnostiquer la descente de charges et étayer avant toute démolition", "Démolir par bandes puis poser une poutre", "Alléger les planchers supérieurs avec des cloisons", "Remplacer le mur par une cloison sèche", "Les charges doivent être reprises en permanence pendant les travaux."),
],
"business": [
    N("B", "Comptabilité", "Une entreprise a {a} DT d'actifs et 60 000 DT de dettes. Quels sont ses capitaux propres ?", {"a": [100000, 150000, 200000]},
      lambda a: (a-60000, a+60000, a, 60000 if a != 120000 else 1), "DT", "Actif = capitaux propres + dettes, donc {a} − 60 000 = {ans}."),
    N("B", "Amortissement", "Une machine de {c} DT est amortie linéairement sur 5 ans, sans valeur résiduelle. Quelle est sa valeur nette après 2 ans ?", {"c": [10000, 20000, 50000]},
      lambda c: (c*0.6, c*0.4, c*0.2, c*0.8), "DT", "On retire 2 annuités de {c}/5 : {ans}."),
    T("B", "Analyse stratégique", "Un nouveau concurrent étranger s'installe sur le marché. Dans quelle case d'une analyse SWOT le placer ?", "Menace", "Faiblesse", "Opportunité", "Force", "C'est un facteur externe et défavorable ; une faiblesse est interne."),
    N("L", "Finance", "Un projet coûte 1000 DT et rapporte {f} DT dans un an, une seule fois. Quelle est sa valeur actuelle nette à 10 % ?", {"f": [1210, 1320, 1430]},
      lambda f: (f/1.1-1000, f-1000, f*1.1-1000, 1000-f/1.1), "DT", "VAN = {f}/1,10 − 1000 = {ans}.", 0),
    N("L", "Gestion financière", "Stocks : 50 000 DT. Créances clients : 30 000 DT. Dettes fournisseurs : {d} DT. Quel est le besoin en fonds de roulement ?", {"d": [20000, 35000, 45000]},
      lambda d: (80000-d, 80000+d, 20000+d, d), "DT", "BFR = 50 000 + 30 000 − {d} = {ans}."),
    N("L", "Analyse financière", "Actif circulant : {a} DT, dont 40 000 DT de stocks. Dettes à court terme : 50 000 DT. Quel est le ratio de liquidité réduite ?", {"a": [90000, 100000, 120000]},
      lambda a: ((a-40000)/50000, a/50000, 50000/a, (a+40000)/50000), "", "(Actif circulant − stocks)/dettes CT = ({a} − 40 000)/50 000 = {ans}."),
    T("L", "Finance", "La rentabilité économique d'une entreprise est de 6 % et sa dette coûte 9 %. Quel est l'effet d'un nouvel emprunt sur la rentabilité des capitaux propres ?", "Il la diminue", "Il l'augmente", "Il ne la change pas", "Il l'annule toujours", "L'effet de levier est négatif quand le coût de la dette dépasse la rentabilité économique."),
    N("L", "Contrôle de gestion", "Prix : 80 DT. Coût variable : 50 DT. Charges fixes : 60 000 DT. Combien d'unités pour un bénéfice de {b} DT ?", {"b": [15000, 30000, 45000]},
      lambda b: ((60000+b)/30, 2000, b/30, (60000+b)/80), "unités", "(60 000 + {b})/30 = {ans}.", 0),
    T("L", "Comptabilité", "Une entreprise vend à crédit une marchandise de 1000 DT HT avec 19 % de TVA. Quel montant débite-t-elle au compte clients ?", "1190 DT", "1000 DT", "190 DT", "810 DT", "Le client doit le montant TTC ; les ventes sont créditées de 1000 et la TVA collectée de 190."),
    T("L", "Stratégie", "Un produit a une forte part de marché sur un marché à croissance faible. Quelle est sa place dans la matrice BCG ?", "Vache à lait", "Étoile", "Dilemme", "Poids mort", "Il dégage des liquidités avec peu d'investissement."),
    N("M", "Finance d'entreprise", "Financement : 60 % fonds propres à 12 %, 40 % dette à {d} %, impôt 25 %. Quel est le coût moyen pondéré du capital ?", {"d": [8, 10]},
      lambda d: (7.2+0.3*d, 7.2+0.4*d, (12+d)/2, 12+d), "%", "0,6 × 12 + 0,4 × {d} × (1 − 0,25) = {ans}."),
    N("M", "Évaluation", "Un flux de {f} DT attendu l'an prochain croît ensuite de 3 % par an indéfiniment. Le taux d'actualisation est de 8 %. Quelle est sa valeur ?", {"f": [1000, 2000, 5000]},
      lambda f: (f*20, f*12.5, f/0.03, f/0.11), "DT", "Gordon-Shapiro : {f}/(0,08 − 0,03) = {ans}.", 0),
    T("M", "Risque de change", "Une entreprise tunisienne paiera 100 000 € dans 3 mois et craint une hausse de l'euro. Quelle opération fixe son coût dès aujourd'hui ?", "Acheter des euros à terme", "Vendre des euros à terme", "Vendre une option d'achat sur l'euro", "Attendre et acheter au comptant", "Le contrat à terme verrouille le cours d'achat."),
],
"marketing": [
    N("B", "Marketing digital", "Une publicité est vue {v} fois et reçoit 300 clics. Quel est son taux de clic ?", {"v": [6000, 10000, 15000]},
      lambda v: (30000/v, v/300, 300/v, 3000/v), "%", "300/{v} = {ans}."),
    T("B", "Ciblage", "Une marque divise le marché selon l'âge et le revenu, puis choisit les 18–25 ans. À quelle étape correspond ce choix ?", "Le ciblage", "La segmentation", "Le positionnement", "La distribution", "On segmente d'abord, on cible ensuite un segment, puis on se positionne."),
    N("L", "Acquisition", "Une campagne de {c} DT apporte 1000 visites, dont 5 % achètent. Quel est le coût d'acquisition d'un client ?", {"c": [1000, 1500, 2500]},
      lambda c: (c/50, c/1000, c/5, c/20), "DT", "{c}/(1000 × 5 %) = {ans}."),
    N("L", "Valeur client", "Un client achète pour 40 DT par mois avec 25 % de marge et reste {m} mois. Quelle est sa valeur vie en marge ?", {"m": [12, 18, 24]},
      lambda m: (10*m, 40*m, 30*m, 10*m+40), "DT", "40 × 25 % × {m} = {ans}."),
    T("L", "Test A/B", "La version B convertit à 5,5 % contre 5,0 % pour A, avec 200 visiteurs par version. Que conclure ?", "Rien de sûr : l'échantillon est trop petit", "B est meilleure et doit remplacer A", "A est meilleure", "Le test est faux car les taux sont proches", "L'écart représente un seul client : il n'est pas significatif."),
    N("L", "Retour sur investissement", "Une campagne de 2000 DT génère {r} DT de marge. Quel est son retour sur investissement ?", {"r": [3000, 5000, 7000]},
      lambda r: ((r-2000)/20, r/20, 200000/r, (r-2000)/r*100), "%", "({r} − 2000)/2000 = {ans}.", 1),
    T("M", "Attribution", "Pourquoi l'attribution « au dernier clic » surestime-t-elle souvent la publicité sur le nom de la marque ?", "Elle ignore les canaux qui ont fait découvrir la marque", "Elle compte chaque visiteur plusieurs fois", "Elle ne mesure pas les ventes", "Elle exclut les moteurs de recherche", "Le client connaissait déjà la marque grâce à d'autres canaux."),
    T("M", "Segmentation RFM", "Client : achats fréquents et élevés, mais le dernier date de 14 mois. Quelle action convient ?", "Une campagne de réactivation personnalisée", "Une offre de bienvenue", "Aucune action", "Une vente du produit d'entrée de gamme", "F et M sont élevés mais R est faible : un bon client est en train de partir."),
],
"droit": [
    T("B", "Contrats", "Un vendeur cache volontairement un défaut grave pour obtenir la signature. Quel vice du consentement est en cause ?", "Le dol", "L'erreur", "La violence", "La lésion", "Le dol suppose une tromperie intentionnelle ; l'erreur est spontanée."),
    T("B", "Hiérarchie des normes", "Un décret contredit une loi. Laquelle des deux normes l'emporte ?", "La loi", "Le décret", "La plus récente", "La plus précise", "Le décret est un acte réglementaire, de rang inférieur à la loi."),
    T("L", "Sociétés", "Une SARL au capital de 10 000 DT a 50 000 DT de dettes impayées. Un associé a apporté 4000 DT, sans faute ni caution. Que risque-t-il ?", "La perte de ses 4000 DT", "Le paiement de 20 000 DT", "Le paiement des 50 000 DT", "Aucune perte", "La responsabilité de l'associé de SARL est limitée à son apport."),
    T("L", "Responsabilité", "Un livreur en retard renverse un piéton qui n'est pas son client. Quelle responsabilité le piéton peut-il invoquer ?", "La responsabilité délictuelle", "La responsabilité contractuelle", "La garantie des vices cachés", "Aucune, faute de contrat", "Aucun contrat ne lie la victime à l'auteur du dommage."),
    T("L", "Droit du travail", "Un « indépendant » a des horaires imposés, un supérieur et des sanctions. Que peut décider le juge ?", "Requalifier la relation en contrat de travail", "Annuler toute rémunération", "La transformer en contrat de société", "Rien, car le titre du contrat s'impose", "Le lien de subordination caractérise le contrat de travail, quel que soit son nom."),
    T("L", "Propriété industrielle", "Quel critère fonde principalement la contrefaçon par imitation d'une marque ?", "Le risque de confusion pour le public", "Le prix plus bas du produit", "La qualité inférieure du produit", "La nationalité du fabricant", "On compare les signes et les produits du point de vue du consommateur moyen."),
    T("M", "Cession de titres", "L'acheteur d'une société craint une dette fiscale née avant la vente et révélée après. Quelle clause le protège ?", "Une garantie de passif", "Une clause de non-concurrence", "Une clause de confidentialité", "Une clause d'agrément", "Le vendeur s'engage à indemniser les passifs antérieurs à la cession."),
    T("M", "Concurrence", "Une entreprise qui détient 80 % du marché vend durablement à perte pour éliminer un petit concurrent. Quelle qualification est la plus probable ?", "Un abus de position dominante", "Une entente illicite", "Une promotion licite", "Un délit d'initié", "Une entente suppose plusieurs entreprises ; ici une seule exploite sa domination (prix prédateurs)."),
],
}
