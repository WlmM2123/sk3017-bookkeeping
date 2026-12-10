-- MySQL 8.0+ schema for the SK3017 personal bookkeeping project.
CREATE DATABASE IF NOT EXISTS sk3017_bookkeeping
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;

USE sk3017_bookkeeping;

CREATE TABLE IF NOT EXISTS categories (
  id INT NOT NULL AUTO_INCREMENT,
  name VARCHAR(40) NOT NULL,
  entry_type VARCHAR(10) NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  CONSTRAINT uq_category_name_type UNIQUE (name, entry_type),
  CONSTRAINT chk_category_entry_type CHECK (entry_type IN ('income', 'expense'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS entries (
  id INT NOT NULL AUTO_INCREMENT,
  amount DECIMAL(12, 2) NOT NULL,
  category_id INT NOT NULL,
  occurred_on DATE NOT NULL,
  note VARCHAR(200) NOT NULL DEFAULT '',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_entries_occurred_on (occurred_on),
  KEY ix_entries_category_date (category_id, occurred_on),
  CONSTRAINT fk_entries_category
    FOREIGN KEY (category_id) REFERENCES categories (id)
    ON DELETE RESTRICT,
  CONSTRAINT chk_entries_amount CHECK (amount >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS monthly_budgets (
  id INT NOT NULL AUTO_INCREMENT,
  month CHAR(7) NOT NULL,
  amount DECIMAL(12, 2) NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  CONSTRAINT uq_monthly_budgets_month UNIQUE (month),
  CONSTRAINT chk_monthly_budgets_amount CHECK (amount > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

INSERT IGNORE INTO categories (name, entry_type) VALUES
  ('餐饮', 'expense'), ('交通', 'expense'), ('学习', 'expense'),
  ('娱乐', 'expense'), ('居住', 'expense'), ('医疗', 'expense'),
  ('其他支出', 'expense'), ('工资', 'income'), ('兼职', 'income'),
  ('奖金', 'income'), ('其他收入', 'income');
