from app.db.database import execute, fetch_all, fetch_one
from app.errors import AppError
from app.services import notification_service
from app.services.common import (
    build_update,
    get_membership,
    get_project_or_404,
    require_member,
)

TASK_SELECT = """
    SELECT t.id, t.project_id, t.title, t.description, t.status, t.priority, t.deadline,
           t.assigned_to, u.full_name AS assigned_to_name,
           t.created_by, t.created_at, t.updated_at
    FROM tasks t
    LEFT JOIN users u ON u.id = t.assigned_to
"""


# Dy nivele lejesh, të ndara qëllimisht:
#  - ndryshimi i statusit: Owner-i ose përgjegjësi i detyrës (puna e përditshme);
#  - administrimi (titulli, përshkrimi, prioriteti, afati, përgjegjësi, fshirja): vetëm Owner-i.
# Kështu përgjegjësi nuk mund ta fshijë detyrën, as t'ia kalojë dikujt tjetër.
def _can_manage(role):
    return role == "OWNER"


def _can_change_status(task, role, user_id):
    return _can_manage(role) or task["assigned_to"] == user_id


def _set_permission_flags(task, role, user_id):
    """Shton flamujt që frontend-i përdor për të shfaqur ose fshehur kontrollet."""
    task["can_change_status"] = _can_change_status(task, role, user_id)
    task["can_manage"] = _can_manage(role)


def _task_view(db, task_id, user_id):
    task = fetch_one(db, TASK_SELECT + " WHERE t.id = %s", (task_id,))
    membership = get_membership(db, task["project_id"], user_id)
    if membership:
        _set_permission_flags(task, membership["member_role"], user_id)
    else:
        task["can_change_status"] = task["can_manage"] = False
    return task


def _get_task_or_404(db, task_id):
    task = fetch_one(db, "SELECT * FROM tasks WHERE id = %s", (task_id,))
    if task is None:
        raise AppError(404, "TASK_NOT_FOUND", "Task does not exist.")
    return task


def _check_assignee(db, project_id, assignee_id):
    if get_membership(db, project_id, assignee_id) is None:
        raise AppError(
            400, "ASSIGNEE_NOT_MEMBER", "The assigned user is not a member of this project."
        )


def _require_manage_permission(db, task, user_id):
    membership = require_member(db, task["project_id"], user_id)
    if not _can_manage(membership["member_role"]):
        raise AppError(
            403,
            "FORBIDDEN",
            "Only the project owner can edit task details, reassign or delete the task.",
        )


def _require_status_permission(db, task, user_id):
    membership = require_member(db, task["project_id"], user_id)
    if not _can_change_status(task, membership["member_role"], user_id):
        raise AppError(
            403,
            "FORBIDDEN",
            "Only the project owner or the assigned user can change the task status.",
        )


def _check_deadline_within_project(project, deadline):
    """Afati i detyrës nuk mund të jetë pas afatit të projektit (nëse projekti ka afat)."""
    if deadline is not None and project["deadline"] is not None and deadline > project["deadline"]:
        raise AppError(
            400,
            "DEADLINE_AFTER_PROJECT",
            f"The task deadline cannot be later than the project deadline ({project['deadline']}).",
        )


# Renditja: emrat e kolonave vijnë vetëm nga ky fjalor (lista e lejuar), kurrë nga përdoruesi.
# Afatet bosh vendosen gjithmonë në fund; prioriteti dhe statusi renditen sipas rëndësisë, jo alfabetikisht.
_SORT_EXPRESSIONS = {
    "created": "t.id",
    "deadline": "t.deadline",
    "priority": "CASE t.priority WHEN 'LOW' THEN 1 WHEN 'MEDIUM' THEN 2 ELSE 3 END",
    "status": "CASE t.status WHEN 'TODO' THEN 1 WHEN 'IN_PROGRESS' THEN 2 ELSE 3 END",
    "title": "t.title",
}


def _escape_like(text):
    """Karakteret %, _ dhe ! kërkohen si tekst i zakonshëm, jo si shenja zëvendësuese (shenja ikëse është '!')."""
    return text.replace("!", "!!").replace("%", "!%").replace("_", "!_")


def list_tasks(db, user, project_id, filters=None):
    filters = filters or {}
    get_project_or_404(db, project_id)
    membership = require_member(db, project_id, user["id"])

    where = ["t.project_id = %s"]
    params = [project_id]

    query = (filters.get("q") or "").strip()
    if query:
        pattern = "%" + _escape_like(query) + "%"
        where.append("(t.title LIKE %s ESCAPE '!' OR t.description LIKE %s ESCAPE '!')")
        params += [pattern, pattern]
    if filters.get("status"):
        where.append("t.status = %s")
        params.append(filters["status"])
    if filters.get("priority"):
        where.append("t.priority = %s")
        params.append(filters["priority"])

    assignee = filters.get("assigned_to")
    if assignee == "none":
        where.append("t.assigned_to IS NULL")
    elif assignee:
        if not assignee.isdigit():
            raise AppError(400, "VALIDATION_ERROR", "assigned_to must be a user id or 'none'.")
        where.append("t.assigned_to = %s")
        params.append(int(assignee))

    sort = _SORT_EXPRESSIONS[filters.get("sort", "created")]
    direction = "DESC" if filters.get("order") == "desc" else "ASC"
    order_by = f"{sort} {direction}, t.id ASC"
    if filters.get("sort") == "deadline":
        order_by = f"(t.deadline IS NULL), {order_by}"  # pa afat gjithmonë në fund

    tasks = fetch_all(
        db, TASK_SELECT + " WHERE " + " AND ".join(where) + " ORDER BY " + order_by, tuple(params)
    )
    for task in tasks:
        _set_permission_flags(task, membership["member_role"], user["id"])
    return tasks


def create_task(db, user, data):
    project = get_project_or_404(db, data.project_id)
    require_member(db, data.project_id, user["id"])
    if data.assigned_to is not None:
        _check_assignee(db, data.project_id, data.assigned_to)
    _check_deadline_within_project(project, data.deadline)

    task_id = execute(
        db,
        """INSERT INTO tasks (project_id, assigned_to, created_by, title, description, priority, deadline)
           VALUES (%s, %s, %s, %s, %s, %s, %s)""",
        (
            data.project_id,
            data.assigned_to,
            user["id"],
            data.title,
            data.description,
            data.priority,
            data.deadline,
        ),
    )
    notification_service.notify_assigned(db, task_id, data.assigned_to, user)
    return _task_view(db, task_id, user["id"])


def update_task(db, user, task_id, data):
    task = _get_task_or_404(db, task_id)
    fields = build_update(data, not_nullable=("title", "status", "priority"))

    # Nëse kërkesa prek ndonjë fushë tjetër përveç statusit, kërkohet leje administrimi (Owner)
    if set(fields) - {"status"}:
        _require_manage_permission(db, task, user["id"])
    else:
        _require_status_permission(db, task, user["id"])

    if fields.get("assigned_to") is not None:
        _check_assignee(db, task["project_id"], fields["assigned_to"])

    # Rregulli kontrollohet edhe gjatë editimit, por vetëm kur afati po ndryshon
    if "deadline" in fields:
        _check_deadline_within_project(get_project_or_404(db, task["project_id"]), fields["deadline"])

    sets = ", ".join(f"{column} = %s" for column in fields)
    execute(db, f"UPDATE tasks SET {sets} WHERE id = %s", (*fields.values(), task_id))
    # Njoftim vetëm kur përgjegjësi ndryshon vërtet
    if fields.get("assigned_to") not in (None, task["assigned_to"]):
        notification_service.notify_assigned(db, task_id, fields["assigned_to"], user)
    return _task_view(db, task_id, user["id"])


def delete_task(db, user, task_id):
    task = _get_task_or_404(db, task_id)
    _require_manage_permission(db, task, user["id"])
    execute(db, "DELETE FROM tasks WHERE id = %s", (task_id,))
