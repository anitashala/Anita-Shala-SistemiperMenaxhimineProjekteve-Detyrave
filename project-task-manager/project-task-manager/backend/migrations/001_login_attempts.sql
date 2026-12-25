-- Migrim 001: tabela për kufizimin e përpjekjeve të kyçjes (kërkesa 1).
-- Për databazat ekzistuese (p.sh. ajo në cloud). Ekzekutoje një herë, të lidhur me databazën e aplikacionit.
-- Databazat e reja e marrin tabelën nga schema.sql.

CREATE TABLE IF NOT EXISTS login_attempts (
  id INT AUTO_INCREMENT PRIMARY KEY,
  email VARCHAR(150) NOT NULL,
  attempted_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_login_attempts_email_time (email, attempted_at)
);
