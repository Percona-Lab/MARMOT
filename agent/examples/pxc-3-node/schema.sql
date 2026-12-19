-- Synthetic example for MARMOT. Not from any real system.
CREATE DATABASE shop;

CREATE TABLE shop.orders (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  customer_ref VARCHAR(64) NOT NULL,
  created_at DATETIME NOT NULL,
  PRIMARY KEY (id)
) ENGINE=InnoDB;

CREATE TABLE shop.order_audit (
  order_id BIGINT UNSIGNED NOT NULL,
  event VARCHAR(32) NOT NULL,
  logged_at DATETIME NOT NULL
) ENGINE=InnoDB;
