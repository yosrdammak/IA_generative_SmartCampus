# IA_g-n-rative

## Orientation personnalisée (SA-64)

Dans l’espace candidat, complétez **Mon profil**, puis ouvrez **Mon orientation**.
Dans **Assistant IA**, le bouton **Quelles formations correspondent à mon profil ?**
consulte le même catalogue. Un seul agent, `agentic_rag.py`, reconnaît s’il s’agit
d’un conseil ou d’une question et cherche dans les documents dans les deux cas.
Pour un conseil, des règles fixes déterminent d’abord les formations autorisées
à partir du profil enregistré et des faits écrits dans la conversation (« bac info,
14 de moyenne, 15 en maths »). L’agent cherche ensuite ces formations dans les PDF,
réfléchit, choisit et rédige. `advice_control.py` contrôle les notes et les
formations citées : après deux réponses incorrectes, ou si le modèle ne répond pas,
le candidat reçoit le texte des règles.

### Règles d’orientation

| Formation | Recommandé | Possible | Non recommandé |
|---|---|---|---|
| Licence informatique | Informatique ≥ 13 | 10 à 13 | < 10 |
| Cycle préparatoire | Mathématiques et physique ≥ 13 | 10 à 13 | une note < 10 |
| Licences technologiques | Moyenne des matières scientifiques ≥ 13 | 10 à 13 | < 10 |
| 2I2S (sciences infirmières) | SVT ≥ 13 | 10 à 13 | < 10 |
| ISB | Moyenne du bac de 10 à 15 | ≥ 15 | < 10 |
| Architecture | Moyenne du bac ≥ 13 | 10 à 13 | < 10 |
| Cycle d’ingénieur | Après une prépa, un bac+2 ou une licence | — | Après le bac |
| Mastère / MBA | Après une licence | — | Après le bac |

Une moyenne du bac inférieure à 10 exclut tout le premier cycle. Les sections du
bac admises viennent des documents officiels. Les seuils et les formations se
modifient dans `backend/app/orientation_rules.py` (formations) et `backend/app/studies.py`
(prépa, licence, rangs).

Les questions factuelles conservent leur recherche habituelle. Pour résoudre
une référence dans une question de suivi, l’assistant utilise jusqu’aux six
derniers échanges de la conversation ouverte.

Le champ facultatif `rag_dept` de la formation se règle via
`POST /api/admin/programs` ou `PUT /api/admin/programs/{program_id}`.
La liste des clés est disponible dans `GET /api/rag/departments` (par exemple
`tic` pour Informatique / TIC et `civil` pour Génie Civil). La migration
renseigne les deux correspondances IIT de démonstration. Pour une autre
formation qui dispose de documents, transmettre la clé de son département avec
les champs de la formation. Sans correspondance, la formation peut être
recommandée par le catalogue sans bonus documentaire.

L’outil `consult_published_programs` consulte uniquement les formations publiées
dans la table `programs`. Il applique les critères connus du profil, classe les
formations et indique les raisons d’exclusion sur la page d’orientation.
Le classement est indicatif et la décision d’admission revient à l’établissement.

## QCM personnalisé

Dans **Ma candidature**, le candidat peut générer un QCM personnalisé avec
l’agent IA, choisir une orientation et, facultativement, une filière. Depuis
**Assistant IA**, l’action de création amène directement à cette section.
Un agent dédié pose le nombre de questions défini par `QUIZ_QUESTIONS_COUNT`
(10 par défaut et au maximum). `quiz_topics.py` reconnaît la formation choisie et le
niveau du profil : bac, prépa, licence ou master. `quiz_bank.py` contient les questions
techniques ; les valeurs numériques changent à chaque QCM et les réponses sont
calculées par le code. Le modèle Ollama n’écrit pas ces questions : lors des essais,
il donnait des corrigés faux. Un bachelier reçoit surtout des questions du programme
du bac et quelques questions d’initiation à la formation choisie. Sans filière choisie,
la formation est déduite de l’orientation, puis des derniers messages et du profil.
Pour ajouter une question, compléter `quiz_bank.py` (`N` pour un calcul, `T` pour un
texte ; la première réponse est la bonne), puis lancer les tests.
L’entretien peut démarrer depuis une recommandation du chat et
affiche les questions une par une. Chaque bonne réponse vaut un point; après
soumission, le candidat reçoit un rapport avec le score, le détail des réponses,
les résultats par compétence et une recommandation de révision. Le résultat est
enregistré dans la table existante `quizzes`. La fiche d’une
candidature (administration) affiche le dernier QCM soumis par le candidat pour le
même établissement, ou à défaut sans établissement : score, orientation, date et rapport.
Le QCM reste indicatif et ne remplace pas une décision officielle.

Les routes utilisées sont `POST /api/quizzes`, `POST /api/quizzes/{id}/submit`
et `GET /api/quizzes/mine`. Les QCM historiques liés à
une candidature continuent d’utiliser leurs routes existantes.

Le réglage `ORIENTATION_MAX_RECOMMENDATIONS` dans `backend/.env` fixe le nombre
maximal de formations proposées par appel (3 par défaut, de 1 à 10).
Après un changement de cette valeur, redémarrez le backend.

## Dictée vocale en derja

Le bouton micro de l’assistant enregistre jusqu’à 60 secondes, puis place le texte
transcrit dans le champ de saisie. Le candidat le relit et l’envoie lui-même.
Le texte est écrit en français si le candidat parle français, sinon en arabizi (`backend/app/arabizi.py`,
où l’on peut ajouter des mots) ; jamais en lettres arabes.

La transcription est locale (`backend/app/speech.py`, `POST /api/speech/transcribe`) :
le modèle `TheBiggyBang/whisper-small-tunisian-derja-ct2` (licence Apache 2.0) est
exécuté par faster-whisper / CTranslate2 en INT8 sur le processeur. L’audio n’est pas
conservé. Le modèle (245 Mo) n’est pas dans Git. Avec Docker, `docker compose up -d --build`
le télécharge tout seul au premier démarrage, dans `backend/models` ; le reste de l’application
fonctionne pendant ce temps (suivi : `docker logs smartcampus_BACK`). Sans Docker, une fois :

```powershell
cd backend
python -m app.speech
```

Réglages : variables `STT_*` de
`backend/.env.example`. Le navigateur n’autorise le micro que sur `localhost` ou en HTTPS.

## Choisir son modèle Ollama

Chaque développeur utilise son propre modèle. Il se déclare une seule fois, dans un
fichier `backend/.env` qui n’est pas envoyé dans Git (avec ou sans Docker) :

```
OLLAMA_MODEL=nom_du_modele
```

`ollama list` affiche les modèles installés. Après un changement, relancez
`docker restart smartcampus_BACK`.

Les réglages communs à l’équipe sont dans `backend/.env.example`. Une ligne du même
nom dans `backend/.env` remplace la valeur commune sur votre PC seulement.

## Démarrage local sous Windows PowerShell

Depuis le dossier extrait, ouvrez un terminal pour le backend. Si vous avez
déjà une base, utilisez son `DATABASE_URL` habituel avant de lancer la
migration. Pour un essai isolé, SQLite fonctionne sans serveur de base.

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:DATABASE_URL = "sqlite:///./smartcampus.db"
$env:SEED_DEMO = "true"
$env:OLLAMA_URL = "http://127.0.0.1:11434"
$env:OLLAMA_MODEL = "nom_du_modele"
ollama pull bge-m3
ollama pull $env:OLLAMA_MODEL
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8001
```

Ollama doit être démarré avant de tester le RAG. La réponse de `GET /api/rag/status`
sur le port 8001 indique le modèle configuré et l’erreur si celui-ci manque.

Dans un deuxième terminal, depuis le dossier extrait, lancez le frontend
avec Node.js 22.12 ou une version compatible plus récente.

```powershell
cd frontend
npm ci
npm run dev
```

Ouvrez l’adresse affichée par Vite (par défaut, `http://localhost:5173`).
En mode démo local, utilisez `candidat@demo.tn` et le mot de passe défini par
`DEMO_PASSWORD` (`DemoCampus2026!` par défaut à la création du compte).
Complétez **Mon profil**, puis envoyez « Quelle formation correspond à mon
profil ? » et une question de suivi dans **Assistant IA**.

Pour rejouer les tests depuis `backend` :

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```
