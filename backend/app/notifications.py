"""Alertes in-app : création des notifications candidat ↔ personnel.

Les notifications sont persistées en base puis poussées au frontend par
interrogation régulière (badge + panneau de la cloche). L'appelant est
responsable du ``commit`` : la notification part dans la même transaction
que l'action qui l'a déclenchée.
"""

from datetime import datetime

from sqlalchemy.orm import Session

from .models import Notification, User

STAFF_ROLES = ("admin", "direction", "academic_iit", "academic_isb", "interviewer")


def format_when(value) -> str:
    """Date lisible pour un corps de notification (« 02/01/2031 à 10:00 »)."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, datetime):
        return value.strftime("%d/%m/%Y à %H:%M")
    return str(value)


def notify(
    db: Session,
    user_id: int,
    kind: str,
    title: str,
    body: str = "",
    *,
    link: str | None = None,
    application_id: int | None = None,
    equivalence_id: int | None = None,
    appointment_id: int | None = None,
) -> Notification:
    notification = Notification(
        user_id=user_id,
        kind=kind,
        title=title,
        body=body or "",
        link=link,
        application_id=application_id,
        equivalence_id=equivalence_id,
        appointment_id=appointment_id,
    )
    db.add(notification)
    return notification


def _staff_recipients(db: Session, institution: str | None) -> list[User]:
    """Personnel à alerter, limité à l'établissement si un responsable académique est concerné.

    Un responsable IIT ne reçoit que les alertes des formations IIT, un
    responsable ISB celles des ISB ; les autres rôles (admin, direction,
    interviewer) reçoivent tout.
    """
    staff = db.query(User).filter(User.role.in_(STAFF_ROLES)).all()
    if not institution:
        return staff
    scoped = {"IIT": "academic_iit", "ISB": "academic_isb"}.get(institution)
    if scoped is None:
        return staff
    return [user for user in staff if user.role in (scoped, "admin", "direction", "interviewer")]


def notify_staff(
    db: Session,
    kind: str,
    title: str,
    body: str = "",
    *,
    institution: str | None = None,
    link: str | None = None,
    application_id: int | None = None,
    equivalence_id: int | None = None,
    appointment_id: int | None = None,
) -> list[Notification]:
    created = []
    for user in _staff_recipients(db, institution):
        created.append(
            notify(
                db,
                user.id,
                kind,
                title,
                body,
                link=link,
                application_id=application_id,
                equivalence_id=equivalence_id,
                appointment_id=appointment_id,
            )
        )
    return created


def notification_out(notification: Notification) -> dict:
    return {
        "id": notification.id,
        "kind": notification.kind,
        "title": notification.title,
        "body": notification.body or "",
        "link": notification.link,
        "application_id": notification.application_id,
        "equivalence_id": notification.equivalence_id,
        "appointment_id": notification.appointment_id,
        "is_read": bool(notification.is_read),
        "created_at": notification.created_at.isoformat()
        if notification.created_at
        else None,
    }
