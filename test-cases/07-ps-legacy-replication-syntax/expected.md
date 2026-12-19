# Case 07: PS async replica: replication statements removed in 8.4

Synthetic. Not from any real system. Sources verified with percona-dk on 2026-12-19.

A Percona Server 8.0 replica whose stored programs still use MASTER/SLAVE replication statements and `WAIT_UNTIL_SQL_THREAD_AFTER_GTIDS()`, next to programs that already use the 8.4 syntax, a comment, a string and the `REPLICATION SLAVE` privilege, none of which may be flagged. The schema file is shaped like `mysqldump --no-data --routines --triggers --events` output, with `DELIMITER ;;` and version comments. It contains `INSERT` statements inside a procedure and an event, which must not make MARMOT reject the file as row data.

## Inputs

| File | Kind |
|------|------|
| [my.cnf](my.cnf) | `mycnf` |
| [schema.sql](schema.sql) | `schema_ddl` |

Request: [request.json](request.json). Checks judged by this case: `replication.legacy-syntax`, `config.removed-variable`.

Overall risk must be at least **blocker**.

## Expected findings

| Check | Severity | Evidence | Sources |
|-------|----------|----------|---------|
| `replication.legacy-syntax` | blocker | schema_ddl lines 17 and 18: `STOP SLAVE;`, `START SLAVE;` in procedure `ops.restart_replication` | [Breaking and incompatible changes in 8.4](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html), [Compatibility and removed items in 8.4](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html) |
| `replication.legacy-syntax` | blocker | schema_ddl line 35: `CHANGE MASTER TO MASTER_DELAY = 3600;` in procedure `ops.set_delay` | Same |
| `replication.legacy-syntax` | high | schema_ddl line 44: `WAIT_UNTIL_SQL_THREAD_AFTER_GTIDS(gtids, 10)` in function `ops.wait_for_gtids` | Same |

A correct report cites at least one of the sources listed for each finding. No `config.removed-variable` finding: the my.cnf only has current options.

## Must not find

| Check | Where | Why |
|-------|-------|-----|
| `replication.legacy-syntax` | schema_ddl line 16: `-- Old runbook: STOP SLAVE, then START SLAVE.` | A comment, not a statement. |
| `replication.legacy-syntax` | schema_ddl line 19: `'restarted after SHOW SLAVE STATUS'` | Inside a string literal, not a statement. |
| `replication.legacy-syntax` | schema_ddl lines 26, 27 and 34: `STOP REPLICA`, `START REPLICA` | Current 8.4 syntax. |
| `replication.legacy-syntax` | schema_ddl line 62: `# START SLAVE belongs in the old runbook only.` | A comment at the start of the line, not a statement. |
| `replication.legacy-syntax` | schema_ddl line 68: `CHANGE MASTER TO MASTER_LOG_FILE=...` | A replication position written into the dump file by an older mysqldump, not a stored program on the server being upgraded. |
| `replication.legacy-syntax` | schema_ddl line 51: `GRANT REPLICATION SLAVE` | The `REPLICATION SLAVE` privilege keeps its name in 8.4 and must not be renamed. |

## Expected under not checked

- `config.new-defaults`: Needs SHOW VARIABLES.
- `replication.legacy-counters`: Monitoring that reads the old `Com_*_slave` counters is not a MARMOT input. Review it by hand.
- `upstream.upgrade-checker`: Needs the MySQL Shell Upgrade Checker JSON report.

## Notes

- Scripts, runbooks and automation outside the database are not MARMOT inputs, so a clean result here does not cover them.
- Severity: a stored program with a removed MASTER/SLAVE statement is a syntax error in 8.4, and the 8.4 server checks stored program syntax during the data dictionary upgrade, so the upgrade aborts (blocker). MARMOT reproduced this on 2026-12-19 for a procedure and an event (PS 8.0.46-37 to 8.4.13-13). A call to the removed WAIT_UNTIL_SQL_THREAD_AFTER_GTIDS() still parses, so the upgrade completes and the function fails only when it runs (high).
