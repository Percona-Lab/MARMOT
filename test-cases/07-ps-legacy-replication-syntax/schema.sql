-- Synthetic example for MARMOT. Not from any real system.
-- Shaped like mysqldump --no-data --routines --triggers --events output.
CREATE DATABASE /*!32312 IF NOT EXISTS*/ `ops`;
USE `ops`;

CREATE TABLE `replica_checks` (
  `id` int NOT NULL AUTO_INCREMENT,
  `checked_at` datetime NOT NULL,
  `note` varchar(255) DEFAULT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB;

DELIMITER ;;
CREATE DEFINER=`ops`@`localhost` PROCEDURE `restart_replication`()
BEGIN
  -- Old runbook: STOP SLAVE, then START SLAVE.
  STOP SLAVE;
  START SLAVE;
  INSERT INTO ops.replica_checks (checked_at, note) VALUES (NOW(), 'restarted after SHOW SLAVE STATUS');
END ;;
DELIMITER ;

DELIMITER ;;
CREATE DEFINER=`ops`@`localhost` PROCEDURE `restart_replication_v2`()
BEGIN
  STOP REPLICA;
  START REPLICA;
END ;;
DELIMITER ;

DELIMITER ;;
CREATE DEFINER=`ops`@`localhost` PROCEDURE `set_delay`(IN seconds INT)
BEGIN
  STOP REPLICA SQL_THREAD;
  CHANGE MASTER TO MASTER_DELAY = 3600;
  START REPLICA SQL_THREAD;
END ;;
DELIMITER ;

DELIMITER ;;
CREATE DEFINER=`ops`@`localhost` FUNCTION `wait_for_gtids`(gtids TEXT) RETURNS int
    READS SQL DATA
BEGIN
  RETURN WAIT_UNTIL_SQL_THREAD_AFTER_GTIDS(gtids, 10);
END ;;
DELIMITER ;

DELIMITER ;;
CREATE DEFINER=`ops`@`localhost` PROCEDURE `grant_replica_user`()
BEGIN
  GRANT REPLICATION SLAVE ON *.* TO 'repl'@'%';
END ;;
DELIMITER ;

DELIMITER ;;
/*!50106 CREATE*/ /*!50117 DEFINER=`ops`@`localhost`*/ /*!50106 EVENT `hourly_check` ON SCHEDULE EVERY 1 HOUR DO INSERT INTO ops.replica_checks (checked_at, note) VALUES (NOW(), 'hourly') */ ;;
DELIMITER ;

DELIMITER ;;
CREATE DEFINER=`ops`@`localhost` PROCEDURE `show_status`()
BEGIN
# START SLAVE belongs in the old runbook only.
  SHOW REPLICA STATUS;
END ;;
DELIMITER ;

-- Written by an older mysqldump with --master-data. Part of the dump, not a stored program.
CHANGE MASTER TO MASTER_LOG_FILE='binlog.000042', MASTER_LOG_POS=157;
