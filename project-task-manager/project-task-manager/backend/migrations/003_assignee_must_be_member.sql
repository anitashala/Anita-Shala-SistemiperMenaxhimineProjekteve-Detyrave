-- Migrim 003: përgjegjësi i detyrës duhet të jetë anëtar i projektit të detyrës (kërkesa 9).
-- Për databazat ekzistuese (p.sh. ajo në cloud). Ekzekutoje një herë:
--   python migrations/run_migration.py migrations/003_assignee_must_be_member.sql
-- Databazat e reja e marrin kufizimin nga schema.sql.

-- 1) Të dhënat e vjetra: çdo detyrë e caktuar te dikush që nuk është anëtar i projektit bëhet e pacaktuar
UPDATE tasks t
LEFT JOIN project_members pm ON pm.project_id = t.project_id AND pm.user_id = t.assigned_to
SET t.assigned_to = NULL
WHERE t.assigned_to IS NOT NULL AND pm.user_id IS NULL;

-- 2) Kufizimi i ri në nivel databaze
ALTER TABLE tasks
  ADD CONSTRAINT fk_tasks_assignee_member FOREIGN KEY (project_id, assigned_to)
  REFERENCES project_members (project_id, user_id);
