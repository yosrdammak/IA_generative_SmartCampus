from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    Boolean,
    Float,
    DateTime,
    ForeignKey,
    JSON,
    LargeBinary,
    UniqueConstraint,
)
from .database import Base


def now():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(150), nullable=False)
    role = Column(String(35), default="candidate", nullable=False)
    created_at = Column(DateTime(timezone=True), default=now)


class Program(Base):
    __tablename__ = "programs"
    id = Column(Integer, primary_key=True)
    # Lien vers la filière gérée par l'administration (dropdowns candidature/équivalence).
    filiere_id = Column(
        Integer,
        ForeignKey("filieres.id", ondelete="SET NULL"),
        nullable=True,
        unique=True,
        index=True,
    )
    name = Column(String(200), nullable=False)
    institution = Column(String(10), nullable=False)
    category = Column(String(80), nullable=False)
    rag_dept = Column(String(32), nullable=True)
    description = Column(Text, default="")
    prerequisites = Column(Text, default="")
    outcomes = Column(Text, default="")
    published = Column(Boolean, default=False)
    # Selection criteria (empty/None = no constraint), see services.compatibility.
    accepted_bac_sections = Column(JSON, default=list)
    min_average = Column(Float, nullable=True)
    key_subjects = Column(JSON, default=list)
    # Constraints & characteristics (US-2.4)
    annual_tuition = Column(Float, nullable=True)  # Frais de scolarité annuels (DT)
    duration_years = Column(Integer, nullable=True)  # Durée d'études (années)
    city = Column(String(80), default="Sfax")  # Ville / campus
    learning_style = Column(String(40), default="mixte")  # "pratique", "theorique", "mixte"


class Profile(Base):
    __tablename__ = "profiles"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    academic_level = Column(String(120), default="")
    interests = Column(Text, default="")
    goals = Column(Text, default="")
    preferred_language = Column(String(30), default="fr")
    bac_section = Column(String(40), nullable=True)
    bac_year = Column(Integer, nullable=True)
    bac_average = Column(Float, nullable=True)
    # {"mathematiques": 15.5, ...} — keys from services.SUBJECTS, grades out of 20.
    subject_grades = Column(JSON, default=dict)
    # Constraints & candidate preferences
    max_budget = Column(Float, nullable=True)  # Budget annuel maximum (DT)
    study_duration = Column(Integer, nullable=True)  # Durée d'études souhaitée (années)
    city = Column(String(80), nullable=True)  # Campus / Ville de prédilection
    learning_style = Column(String(40), nullable=True)  # "pratique", "theorique", "mixte"
    optional_subject_name = Column(String(80), nullable=True)  # Nom de la langue / matière optionnelle
    # Licence / Master : diplôme obtenu, établissement et moyenne et rang de chaque année.
    degree_name = Column(String(160), nullable=True)  # Ex. « Licence en informatique »
    institution = Column(String(160), nullable=True)  # Faculté / université / école
    degree_year = Column(Integer, nullable=True)  # Année d'obtention du diplôme
    degree_average = Column(Float, nullable=True)  # Moyenne des années renseignées (/20), calculée
    degree_average_1 = Column(Float, nullable=True)
    degree_rank_1 = Column(Integer, nullable=True)
    degree_average_2 = Column(Float, nullable=True)
    degree_rank_2 = Column(Integer, nullable=True)
    degree_average_3 = Column(Float, nullable=True)
    degree_rank_3 = Column(Integer, nullable=True)
    # Ancienne saisie par matière : n'est plus utilisée, conservée pour ne rien effacer.
    core_subject_grades = Column(JSON, default=dict)
    # Master : informations spécifiques au master (en plus de la licence ci-dessus).
    master_name = Column(String(160), nullable=True)        # Ex. « Mastère en IA »
    master_institution = Column(String(160), nullable=True) # Faculté / université / école
    master_year = Column(Integer, nullable=True)            # Année d'obtention (ou en cours)
    master_average = Column(Float, nullable=True)           # Moyenne générale du master (/20)
    master_subject_grades = Column(JSON, default=dict)      # {"Machine Learning": 16, ...}
    # Cycle préparatoire : concours d'entrée.
    prepa_track = Column(String(80), nullable=True)  # Ex. MP, PC, PSI, TSI…
    concours_year = Column(Integer, nullable=True)  # Année du concours / d'entrée en prépa
    concours_average = Column(Float, nullable=True)  # Moyenne au concours (/20)
    concours_rank = Column(Integer, nullable=True)  # Rang au concours


class Conversation(Base):
    __tablename__ = "conversations"
    id = Column(Integer, primary_key=True)
    # nullable=True : les visiteurs sans compte peuvent avoir une conversation (SA-25)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    # Jeton UUID identifiant la session anonyme du visiteur (SA-25)
    session_token = Column(String(64), nullable=True, index=True)
    # Expiration automatique des sessions visiteurs après 24 h (SA-26)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=now)


class Message(Base):
    __tablename__ = "messages"
    id = Column(Integer, primary_key=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id"), nullable=False)
    sender = Column(String(15), nullable=False)
    text = Column(Text, nullable=False)
    generation_seconds = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), default=now)


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (
        UniqueConstraint("user_id", "program_id", name="uq_application_user_program"),
    )
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    program_id = Column(Integer, ForeignKey("programs.id"), nullable=False)
    phone = Column(String(30), nullable=False)
    consent = Column(Boolean, nullable=False)
    status = Column(String(45), default="submitted")
    created_at = Column(DateTime(timezone=True), default=now)


class Quiz(Base):
    __tablename__ = "quizzes"
    id = Column(Integer, primary_key=True)
    application_id = Column(
        Integer, ForeignKey("applications.id"), unique=True, nullable=True
    )
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    institution = Column(String(10), nullable=True)
    orientation = Column(String(150), nullable=True)
    profile_snapshot = Column(JSON, nullable=True)
    questions = Column(JSON, nullable=False)
    answers = Column(JSON, nullable=True)
    score = Column(Integer, nullable=True)
    report = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=now)
    submitted_at = Column(DateTime(timezone=True), nullable=True)


class Appointment(Base):
    __tablename__ = "appointments"
    id = Column(Integer, primary_key=True)
    application_id = Column(
        Integer, ForeignKey("applications.id"), unique=True, nullable=False
    )
    scheduled_at = Column(DateTime(timezone=True), nullable=False)
    status = Column(String(35), default="requested")
    # Proposition de changement de créneau faite par l'administration (SA-73+)
    proposed_at = Column(DateTime(timezone=True), nullable=True)
    reschedule_note = Column(Text, nullable=True)


class Notification(Base):
    """Alerte in-app d'un utilisateur (candidat ↔ personnel)."""

    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    kind = Column(String(60), nullable=False, index=True)  # ex. application.created
    title = Column(String(200), nullable=False)
    body = Column(Text, default="")
    # Vue frontend vers laquelle naviguer au clic (ex. "equivalences", "application").
    link = Column(String(120), nullable=True)
    application_id = Column(Integer, ForeignKey("applications.id"), nullable=True)
    equivalence_id = Column(Integer, ForeignKey("equivalence_requests.id"), nullable=True)
    appointment_id = Column(Integer, ForeignKey("appointments.id"), nullable=True)
    is_read = Column(Boolean, default=False, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=now)


# ---------------------------------------------------------------------------
# Filières, options et documents RAG (SA-39 → SA-46)
# ---------------------------------------------------------------------------

class Filiere(Base):
    __tablename__ = "filieres"
    id = Column(Integer, primary_key=True)
    slug = Column(String(80), unique=True, nullable=False, index=True)
    label = Column(String(200), nullable=False)
    etablissement = Column(String(10), nullable=False, default="IIT")  # IIT | ISB
    description = Column(Text, default="")
    niveau = Column(String(80), default="")       # Ingénierie, Prépa, Licence…
    created_at = Column(DateTime(timezone=True), default=now)


class FiliereOption(Base):
    __tablename__ = "filiere_options"
    id = Column(Integer, primary_key=True)
    filiere_id = Column(Integer, ForeignKey("filieres.id"), nullable=False)
    parent_id = Column(
        Integer,
        ForeignKey("filiere_options.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    kind = Column(String(20), nullable=False, default="option", server_default="option")
    slug = Column(String(80), nullable=False)
    label = Column(String(200), nullable=False)
    description = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=now)
    __table_args__ = (
        UniqueConstraint("filiere_id", "slug", name="uq_option_filiere_slug"),
    )


class RagDocument(Base):
    __tablename__ = "rag_documents"
    id = Column(Integer, primary_key=True)
    filiere_id = Column(Integer, ForeignKey("filieres.id"), nullable=True)
    option_id = Column(Integer, ForeignKey("filiere_options.id"), nullable=True)
    titre = Column(String(300), nullable=False)
    categorie = Column(String(80), default="")
    source_url = Column(String(500), default="")
    # "fichier" | "texte"
    doc_type = Column(String(20), default="fichier")
    # chemin relatif vers le fichier dans data/filieres/ (si doc_type=fichier)
    file_path = Column(String(500), nullable=True)
    # copie binaire du PDF (conservée aussi sous data/filieres/)
    file_content = Column(LargeBinary, nullable=True)
    # contenu texte brut (si doc_type=texte)
    contenu = Column(Text, nullable=True)
    # statut d'indexation : "pending" | "indexé" | "en cours" | "erreur"
    statut = Column(String(20), default="pending")
    extrait = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=now)
    updated_at = Column(DateTime(timezone=True), default=now, onupdate=now)




# ---------------------------------------------------------------------------
# Équivalences académiques (SA-68 → SA-72)
# ---------------------------------------------------------------------------

class CurriculumSubject(Base):
    """Matière du référentiel officiel d'une formation (base de comparaison SA-71)."""

    __tablename__ = "curriculum_subjects"
    id = Column(Integer, primary_key=True)
    program_id = Column(
        Integer, ForeignKey("programs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code = Column(String(30), default="")
    name = Column(String(200), nullable=False)
    semester = Column(Integer, nullable=False, default=1)  # 1 = S1, 2 = S2, ...
    credits = Column(Float, nullable=True)  # Crédits ECTS
    hours = Column(Float, nullable=True)  # Volume horaire total
    # Mots-clés du contenu (ex. ["algorithmique", "complexite", "tri"])
    keywords = Column(JSON, default=list)
    description = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=now)


class EquivalenceRequest(Base):
    """Dossier de demande d'équivalence déposé par un candidat (SA-70)."""

    __tablename__ = "equivalence_requests"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    program_id = Column(Integer, ForeignKey("programs.id"), nullable=False)
    origin_institution = Column(String(200), nullable=False)
    origin_program = Column(String(200), nullable=False)
    origin_country = Column(String(80), default="Tunisie")
    origin_level = Column(String(80), default="")  # Niveau validé (ex. "L2 validée")
    requested_level = Column(String(80), default="")  # Niveau visé (ex. "2e année")
    motivation = Column(Text, default="")
    consent = Column(Boolean, default=False, nullable=False)
    # brouillon → soumis → en_revue → decide
    status = Column(String(20), default="brouillon", nullable=False)
    # Résumé de la dernière pré-analyse automatique (SA-71), indicatif uniquement
    analysis_summary = Column(JSON, nullable=True)
    analyzed_at = Column(DateTime(timezone=True), nullable=True)
    # Relevé de notes justificatif (PDF)
    transcript_filename = Column(String(255), nullable=True)
    transcript_content = Column(LargeBinary, nullable=True)
    # Décision humaine (SA-72) : favorable | favorable_partiel | defavorable
    decision = Column(String(20), nullable=True)
    decision_comment = Column(Text, default="")
    admitted_level = Column(String(80), default="")
    decided_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    decided_at = Column(DateTime(timezone=True), nullable=True)
    submitted_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=now)
    updated_at = Column(DateTime(timezone=True), default=now, onupdate=now)


class EquivalenceSubject(Base):
    """Matière suivie par le candidat dans son établissement d'origine."""

    __tablename__ = "equivalence_subjects"
    id = Column(Integer, primary_key=True)
    request_id = Column(
        Integer,
        ForeignKey("equivalence_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    position = Column(Integer, default=0, nullable=False)
    code = Column(String(30), default="")
    name = Column(String(200), nullable=False)
    year_label = Column(String(40), default="")  # ex. "L1 - S2"
    credits = Column(Float, nullable=True)
    hours = Column(Float, nullable=True)
    grade = Column(Float, nullable=True)  # Note sur 20
    description = Column(Text, default="")  # Contenu / programme de la matière


class EquivalenceMatch(Base):
    """Résultat de comparaison pour une matière du référentiel (SA-71) + revue humaine (SA-72)."""

    __tablename__ = "equivalence_matches"
    id = Column(Integer, primary_key=True)
    request_id = Column(
        Integer,
        ForeignKey("equivalence_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    curriculum_subject_id = Column(
        Integer, ForeignKey("curriculum_subjects.id", ondelete="SET NULL"), nullable=True
    )
    # Copie figée de la matière cible, pour que le rapport reste lisible
    # même si le référentiel est modifié ensuite.
    target_name = Column(String(200), nullable=False)
    target_code = Column(String(30), default="")
    target_semester = Column(Integer, default=1)
    target_credits = Column(Float, nullable=True)
    target_hours = Column(Float, nullable=True)
    source_subject_ids = Column(JSON, default=list)
    similarity = Column(Float, default=0.0)  # Similarité du contenu (0..1)
    coverage = Column(Float, nullable=True)  # Couverture du volume (0..1), None si inconnue
    grade = Column(Float, nullable=True)  # Note retenue (moyenne pondérée)
    score = Column(Float, default=0.0)  # Score global (0..1)
    # equivalent | partiel | non_equivalent
    auto_status = Column(String(20), nullable=False)
    reasons = Column(JSON, default=list)
    # Décision de l'évaluateur (None = reprend auto_status)
    final_status = Column(String(20), nullable=True)
    reviewer_comment = Column(Text, default="")
