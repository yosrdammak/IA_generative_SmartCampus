# IA_g-n-rative

## Orientation personnalisée (SA-64)

Dans l’espace candidat, complétez **Mon profil**, puis ouvrez **Mon orientation**.
Dans **Assistant IA**, le bouton **Quelles formations correspondent à mon profil ?**
consulte le même catalogue. Les conseils personnalisés fonctionnent avec le
catalogue publié et le dernier profil enregistré. Avec un profil scolaire
complet (section, moyenne et notes par matière), le RAG enrichit les requêtes
d’orientation avec les trois premières formations compatibles et augmente de
30 % le score de fusion RRF des passages de leurs départements. Les conseils
du catalogue restent disponibles si le profil est incomplet ou si les
documents et le modèle sont indisponibles.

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
Un agent dédié demande au modèle Ollama configuré par `RAG_LLM_MODEL` de créer
le nombre de questions défini par `QUIZ_QUESTIONS_COUNT` (7 par défaut), selon
l’orientation et les éléments académiques du profil. Lorsqu’il est lancé depuis
l’assistant, le QCM reçoit aussi jusqu’aux dix derniers messages du candidat de
la conversation affichée; les réponses de l’assistant ne sont pas transmises.
Le backend valide le format et les réponses avant de les enregistrer; si le
modèle est indisponible ou sa réponse invalide, la création échoue explicitement,
sans questionnaire de remplacement. Le délai maximal de génération est réglé par
`QUIZ_AGENT_TIMEOUT_SECONDS` dans `backend/.env` (600 secondes par défaut).
Redémarrer le backend après avoir modifié ces réglages.
L’entretien peut démarrer depuis une recommandation du chat et
affiche les questions une par une. Chaque bonne réponse vaut un point; après
soumission, le candidat reçoit un rapport avec le score, le détail des réponses,
les résultats par compétence et une recommandation de révision. Le résultat est
enregistré dans la table existante `quizzes`. La vue admin **QCM reçus** affiche
le rapport, le profil figé au démarrage et les demandes d’équivalence du
candidat. Le QCM reste indicatif et ne remplace pas une décision officielle.

Les routes utilisées sont `POST /api/quizzes`, `POST /api/quizzes/{id}/submit`,
`GET /api/quizzes/mine` et `GET /api/admin/quizzes`. Les QCM historiques liés à
une candidature continuent d’utiliser leurs routes existantes.

Le réglage `ORIENTATION_MAX_RECOMMENDATIONS` dans `backend/.env` fixe le nombre
maximal de formations proposées par appel (3 par défaut, de 1 à 10).
Après un changement de cette valeur, redémarrez le backend.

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
$env:RAG_LLM_MODEL = "llama3.2:3b"
$env:RAG_EMBED_MODEL = "bge-m3"
ollama pull bge-m3
ollama pull llama3.2:3b
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8001
```

Ollama doit être démarré avant de tester le RAG. Si vous utilisez un autre
modèle, indiquez son nom complet dans `RAG_LLM_MODEL` et téléchargez le même
modèle. La réponse de `GET /api/rag/status` sur le port 8001 indique le modèle
configuré et l’erreur si celui-ci manque. Avec Docker Compose, le modèle de
génération configuré dans le fichier fourni est `qwen2.5:7b`.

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
