-- Skema e databazës (MySQL 8, InnoDB). Ekzekutoje një herë:
--   mysql -u root -p < migrations/schema.sql

CREATE DATABASE IF NOT EXISTS task_manager CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE task_manager;

CREATE TABLE users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  full_name VARCHAR(100) NOT NULL,
  email VARCHAR(150) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  role VARCHAR(20) NOT NULL DEFAULT 'USER',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT chk_users_role CHECK (role IN ('USER', 'ADMIN'))
);

CREATE TABLE projects (
  id INT AUTO_INCREMENT PRIMARY KEY,
  owner_id INT NOT NULL,
  name VARCHAR(120) NOT NULL,
  description TEXT,
  deadline DATE,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (owner_id) REFERENCES users(id)
);

CREATE TABLE project_members (
  project_id INT NOT NULL,
  user_id INT NOT NULL,
  member_role VARCHAR(20) NOT NULL DEFAULT 'MEMBER',
  joined_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (project_id, user_id),
  FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT chk_member_role CHECK (member_role IN ('OWNER', 'MEMBER'))
);

CREATE TABLE tasks (
  id INT AUTO_INCREMENT PRIMARY KEY,
  project_id INT NOT NULL,
  assigned_to INT NULL,
  created_by INT NOT NULL,
  title VARCHAR(150) NOT NULL,
  description TEXT,
  status VARCHAR(20) NOT NULL DEFAULT 'TODO',
  priority VARCHAR(10) NOT NULL DEFAULT 'MEDIUM',
  deadline DATE,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
  FOREIGN KEY (assigned_to) REFERENCES users(id) ON DELETE SET NULL,
  FOREIGN KEY (created_by) REFERENCES users(id),
  -- Integriteti: përgjegjësi i detyrës duhet të jetë ANËTAR i po atij projekti (jo vetëm përdorues i regjistruar).
  -- Kur assigned_to është NULL (detyrë e pacaktuar) kufizimi nuk zbatohet. Heqja e një anëtari që ka detyra
  -- refuzohet nga databaza; aplikacioni i bën më parë detyrat e tij të pacaktuara (shih remove_member).
  CONSTRAINT fk_tasks_assignee_member FOREIGN KEY (project_id, assigned_to)
    REFERENCES project_members (project_id, user_id),
  CONSTRAINT chk_task_status CHECK (status IN ('TODO', 'IN_PROGRESS', 'DONE')),
  CONSTRAINT chk_task_priority CHECK (priority IN ('LOW', 'MEDIUM', 'HIGH'))
);

CREATE TABLE comments (
  id INT AUTO_INCREMENT PRIMARY KEY,
  task_id INT NOT NULL,
  author_id INT NOT NULL,
  content TEXT NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE,
  FOREIGN KEY (author_id) REFERENCES users(id),
  CONSTRAINT chk_comment_content CHECK (CHAR_LENGTH(TRIM(content)) > 0)
);

CREATE INDEX idx_tasks_deadline ON tasks(deadline);

-- Përpjekjet e dështuara të kyçjes (mbrojtje nga brute-force). Rreshtat fshihen automatikisht
-- pas kyçjes së suksesshme ose kur dalin nga dritarja kohore.
CREATE TABLE login_attempts (
  id INT AUTO_INCREMENT PRIMARY KEY,
  email VARCHAR(150) NOT NULL,
  attempted_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_login_attempts_email_time (email, attempted_at)
);

-- Token-at e revokuara pas çkyçjes (logout). Rreshtat që kanë skaduar fshihen automatikisht.
CREATE TABLE revoked_tokens (
  jti VARCHAR(64) PRIMARY KEY,
  expires_at DATETIME NOT NULL,
  INDEX idx_revoked_tokens_expires (expires_at)
);

-- Njoftimet e përdoruesve: caktim detyre, afat që po afrohet, koment i ri.
CREATE TABLE notifications (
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
