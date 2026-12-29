from app.db.database import fetch_all


def get_dashboard(db, user):
    user_id = user["id"]

    by_status = {"TODO": 0, "IN_PROGRESS": 0, "DONE": 0}
    rows = fetch_all(
        db,
        """SELECT t.status, COUNT(*) AS total
           FROM tasks t
           JOIN project_members pm ON pm.project_id = t.project_id
           WHERE pm.user_id = %s
           GROUP BY t.status""",
        (user_id,),
    )
    for row in rows:
        by_status[row["status"]] = row["total"]

    my_tasks = fetch_all(
        db,
        """SELECT t.id, t.project_id, t.title, t.status, t.deadline
           FROM tasks t
           WHERE t.assigned_to = %s
           ORDER BY t.deadline IS NULL, t.deadline, t.id""",
        (user_id,),
    )

    due_soon = fetch_all(
        db,
        """SELECT t.id, t.project_id, t.title, t.deadline
           FROM tasks t
           JOIN project_members pm ON pm.project_id = t.project_id
           WHERE pm.user_id = %s AND t.status <> 'DONE'
             AND t.deadline BETWEEN CURDATE() AND CURDATE() + INTERVAL 7 DAY
           ORDER BY t.deadline""",
        (user_id,),
    )

    # Detyrat e vonuara: afati ka kaluar dhe nuk janë të përfunduara, në projektet ku përdoruesi është anëtar.
    # Më e vonuara del e para; days_overdue tregon sa ditë është vonesa.
    overdue = fetch_all(
        db,
        """SELECT t.id, t.project_id, p.name AS project_name, t.title, t.status, t.priority, t.deadline,
                  DATEDIFF(CURDATE(), t.deadline) AS days_overdue,
                  u.full_name AS assigned_to_name, (t.assigned_to = %s) AS is_mine
           FROM tasks t
           JOIN projects p ON p.id = t.project_id
           JOIN project_members pm ON pm.project_id = t.project_id AND pm.user_id = %s
           LEFT JOIN users u ON u.id = t.assigned_to
           WHERE t.status <> 'DONE' AND t.deadline IS NOT NULL AND t.deadline < CURDATE()
           ORDER BY t.deadline, t.id""",
        (user_id, user_id),
    )
    for task in overdue:
        task["is_mine"] = bool(task["is_mine"])

    return {"by_status": by_status, "my_tasks": my_tasks, "due_soon": due_soon, "overdue": overdue}
