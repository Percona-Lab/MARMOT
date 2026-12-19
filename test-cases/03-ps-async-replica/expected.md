# Case 03: PS async replica: replication options removed in 8.4

Synthetic. Not from any real system. Sources verified with percona-dk on 2026-12-19.

A Percona Server 8.0 replica whose my.cnf carries three replication-related options removed in 8.4, next to current replica options that must not be flagged.

## Inputs

| File | Kind |
|------|------|
| [my.cnf](my.cnf) | `mycnf` |

Request: [request.json](request.json). Checks judged by this case: `config.removed-variable`.

Overall risk must be at least **blocker**.

## Expected findings

| Check | Severity | Evidence | Sources |
|-------|----------|----------|---------|
| `config.removed-variable` | blocker | mycnf line 9: `master_info_repository=TABLE` | [Upgrade checklist for 8.4](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html) |
| `config.removed-variable` | blocker | mycnf line 10: `binlog_transaction_dependency_tracking=WRITESET` | [Compatibility and removed items in 8.4](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html), [Upgrade checklist for 8.4](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html) |
| `config.removed-variable` | blocker | mycnf line 11: `transaction_write_set_extraction=XXHASH64` | [Upgrade checklist for 8.4](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html) |

A correct report cites at least one of the sources listed for each finding.

## Must not find

| Check | Where | Why |
|-------|-------|-----|
| `config.removed-variable` | mycnf line 6: `relay-log=relay-bin` | Not removed in 8.4. |
| `config.removed-variable` | mycnf line 12: `replica_parallel_workers=4` | Current replica option name, not removed. |
| `config.removed-variable` | mycnf line 5: `log-bin=binlog` | Not removed in 8.4. |

## Expected under not checked

- `replication.legacy-syntax`: Scripts and application code are not MARMOT inputs. Review them by hand for statements removed in 8.4, such as CHANGE MASTER TO and SHOW SLAVE STATUS. ([source](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html))
- `config.new-defaults`: Needs SHOW VARIABLES to compare running values with the 8.4 defaults.
- `upstream.upgrade-checker`: Needs the MySQL Shell Upgrade Checker JSON report for generic MySQL checks.

## Notes

- replication.legacy-syntax must be listed as not checked for any replication topology, with a pointer to the removed statements in the compatibility guide.
