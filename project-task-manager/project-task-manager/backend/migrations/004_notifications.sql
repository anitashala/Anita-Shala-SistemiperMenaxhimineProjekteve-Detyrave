-- Migrim 004: tabela e njoftimeve (kërkesa 11).
-- Për databazat ekzistuese (p.sh. ajo në cloud). Ekzekutoje një herë:
--   python migrations/run_migration.py migrations/004_notifications.sql
-- Databazat e reja e marrin tabelën nga schema.sql.

CREATE TABLE IF NOT EXISTS notifications (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  task_id INT NOT NULL,
  type VARCHAR(20) NOT NULL,
  message VARCHAR(400) NOT NULL,
  is_read BOOLEAN NOT NULL DEFAULT FALSE,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  dedupe_key VARCHAR(100) NULL,
  UNIQUE KEY uq_notifications_dedupe (dedupe_key),
  INDEX idx_notifications_user (user_id, is_read),
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE,
  CONSTRAINT chk_notification_type CHECK (type IN ('ASSIGNED', 'DEADLINE', 'COMMENT'))
);
