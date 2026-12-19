-- Synthetic example for MARMOT. Not from any real system.
CREATE DATABASE crm;

CREATE TABLE crm.accounts (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  name VARCHAR(100) NOT NULL,
  PRIMARY KEY (id)
) ENGINE=InnoDB;

CREATE TABLE crm.contacts (
  account_id INT UNSIGNED NOT NULL,
  email VARCHAR(255) NOT NULL,
  UNIQUE KEY uk_email (email)
) ENGINE=InnoDB;

CREATE TABLE crm.notes (
  account_id INT UNSIGNED NOT NULL,
  body TEXT
) ENGINE=InnoDB;
