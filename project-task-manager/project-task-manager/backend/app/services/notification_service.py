"""Njoftimet: caktim detyre, afat që po afrohet dhe koment i ri.

Njoftimet për afatin krijohen kur përdoruesi i kërkon njoftimet (nuk ka nevojë për një proces
në sfond, që në hosting falas fiket). "dedupe_key" siguron që i njëjti afat të njoftohet vetëm një herë.
"""
import logging

import mysql.connector

from app import config
from app.db.database import execute, fetch_all, fetch_one
from app.errors import AppError

logger = logging.getLogger(__name__)

# Përdoruesi sheh vetëm njoftimet për projektet ku është ende anëtar
_VISIBLE = """FROM notifications n
    JOIN tasks t ON t.id = n.task_id
    JOIN project_members pm ON pm.project_id = t.project_id AND pm.user_id = n.user_id
    WHERE n.user_id = %s"""


def _insert(db, user_id, task_id, kind, message):
    execute(
        db,
        "INSERT INTO notifications (user_id, task_id, type, message) VALUES (%s, %s, %s, %s)",
        (user_id, task_id, kind, message[:400]),
    )


def notify_assigned(db, task_id, assignee_id, actor):
    """Njofton përgjegjësin e ri (jo kur dikush ia cakton detyrën vetes)."""
    if assignee_id is None or assignee_id == actor["id"]:
        return
    try:
        task = fetch_one(
            db,
            """SELECT t.title, p.name AS project_name
               FROM tasks t JOIN projects p ON p.id = t.project_id WHERE t.id = %s""",
            (task_id,),
        )
        _insert(
            db, assignee_id, task_id, "ASSIGNED",
            f"{actor['full_name']} ju caktoi detyrën “{task['title']}” në projektin “{task['project_name']}”.",
        )
    except mysql.connector.Error:
        # Njoftimi nuk duhet ta prishë veprimin kryesor, i cili tashmë është ruajtur
        logger.exception("Njoftimi i caktimit nuk u ruajt (detyra %s)", task_id)


def notify_comment(db, task_id, actor):
    """Njofton përgjegjësin dhe krijuesin e detyrës për një koment të ri (jo autorin e komentit)."""
    try:
        task = fetch_one(
            db, "SELECT title, project_id, assigned_to, created_by FROM tasks WHERE id = %s", (task_id,)
        )
        recipients = {task["assigned_to"], task["created_by"]} - {None, actor["id"]}
        for user_id in recipients:
            member = fetch_one(
                db,
                "SELECT user_id FROM project_members WHERE project_id = %s AND user_id = %s",
                (task["project_id"], user_id),
            )
            if member:
                _insert(
                    db, user_id, task_id, "COMMENT",
                    f"{actor['full_name']} komentoi te detyra “{task['title']}”.",
                )
    except mysql.connector.Error:
        logger.exception("Njoftimi i komentit nuk u ruajt (detyra %s)", task_id)


def _create_deadline_reminders(db, user_id):
    tasks = fetch_all(
        db,
        """SELECT t.id, t.title, t.deadline, DATEDIFF(t.deadline, CURDATE()) AS days_left
           FROM tasks t
           JOIN project_members pm ON pm.project_id = t.project_id AND pm.user_id = t.assigned_to
           WHERE t.assigned_to = %s AND t.status <> 'DONE'
             AND t.deadline BETWEEN CURDATE() AND CURDATE() + INTERVAL %s DAY""",
        (user_id, config.DEADLINE_REMINDER_DAYS),
    )
    for task in tasks:
        days = task["days_left"]
        when = "sot" if days == 0 else "nesër" if days == 1 else f"pas {days} ditësh"
        date = task["deadline"].strftime("%d.%m.%Y")
        execute(
            db,
            """INSERT IGNORE INTO notifications (user_id, task_id, type, message, dedupe_key)
               VALUES (%s, %s, 'DEADLINE', %s, %s)""",
            (
                user_id,
                task["id"],
                f"Afati i detyrës “{task['title']}” skadon {when} ({date}).",
                f"deadline:{user_id}:{task['id']}:{task['deadline'].isoformat()}",
            ),
        )


def list_notifications(db, user):
    _create_deadline_reminders(db, user["id"])
    items = fetch_all(
        db,
        "SELECT n.id, n.type, n.message, n.is_read, n.created_at, n.task_id, t.project_id "
        + _VISIBLE
        + " ORDER BY n.created_at DESC, n.id DESC LIMIT 30",
        (user["id"],),
    )
    for item in items:
        item["is_read"] = bool(item["is_read"])
    unread = fetch_one(db, "SELECT COUNT(*) AS total " + _VISIBLE + " AND n.is_read = FALSE", (user["id"],))
    return {"items": items, "unread_count": unread["total"]}


def mark_read(db, user, notification_id):
    # Njoftimi i dikujt tjetër trajtohet si i paqenë (404), që të mos zbulohet ekzistenca e tij
    row = fetch_one(
        db, "SELECT id FROM notifications WHERE id = %s AND user_id = %s", (notification_id, user["id"])
    )
    if row is None:
        raise AppError(404, "NOTIFICATION_NOT_FOUND", "Notification does not exist.")
    execute(db, "UPDATE notifications SET is_read = TRUE WHERE id = %s", (notification_id,))


def mark_all_read(db, user):
    execute(db, "UPDATE notifications SET is_read = TRUE WHERE user_id = %s", (user["id"],))
