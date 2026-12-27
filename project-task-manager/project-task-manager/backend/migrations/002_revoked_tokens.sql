-- Migrim 002: tabela për revokimin e token-ave pas çkyçjes (kërkesa 2).
-- Për databazat ekzistuese (p.sh. ajo në cloud). Ekzekutoje një herë:
--   python migrations/run_migration.py migrations/002_revoked_tokens.sql
-- Databazat e reja e marrin tabelën nga schema.sql.

CREATE TABLE IF NOT EXISTS revoked_tokens (
  jti VARCHAR(64) PRIMARY KEY,
  expires_at DATETIME NOT NULL,
  INDEX idx_revoked_tokens_expires (expires_at)
);
