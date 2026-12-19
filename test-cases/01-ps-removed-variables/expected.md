# Case 01: PS standalone: options removed in 8.4

Synthetic. Not from any real system. Sources verified with percona-dk on 2026-12-19.

A standalone Percona Server 8.0 whose my.cnf still carries five options removed in 8.4, one of them written with dashes. If any of them stays in the file, the first 8.4 start aborts after the data directory has already been upgraded.

## Inputs

| File | Kind |
|------|------|
| [my.cnf](my.cnf) | `mycnf` |

Request: [request.json](request.json). Checks judged by this case: `config.removed-variable`.

Overall risk must be at least **blocker**.

## Expected findings

| Check | Severity | Evidence | Sources |
|-------|----------|----------|---------|
| `config.removed-variable` | blocker | mycnf line 6: `expire-logs-days=10` | [Compatibility and removed items in 8.4](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html), [Upgrade checklist for 8.4](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html) |
| `config.removed-variable` | blocker | mycnf line 7: `transaction_write_set_extraction=XXHASH64` | [Upgrade checklist for 8.4](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html) |
| `config.removed-variable` | blocker | mycnf line 8: `log_bin_use_v1_row_events=OFF` | [Upgrade checklist for 8.4](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html) |
| `config.removed-variable` | blocker | mycnf line 9: `character-set-client-handshake=FALSE` | [Compatibility and removed items in 8.4](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html) |
| `config.removed-variable` | blocker | mycnf line 10: `avoid_temporal_upgrade=OFF` | [Compatibility and removed items in 8.4](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html) |

A correct report cites at least one of the sources listed for each finding.

## Must not find

| Check | Where | Why |
|-------|-------|-----|
| `config.removed-variable` | mycnf line 5: `# expire_logs_days=30` | The line is a comment. |
| `config.removed-variable` | mycnf line 4: `log-bin=binlog` | log-bin is not removed. It is also a different option from log_bin, an exception to the dash and underscore rule. |
| `config.removed-variable` | mycnf line 11: `innodb_buffer_pool_size=1G` | Not removed in 8.4. |
| `config.removed-variable` | mycnf line 14: `default-character-set=utf8mb4` | It is in the [client] group, not a server option. |

## Expected under not checked

- `config.new-defaults`: Needs SHOW VARIABLES to compare running values with the 8.4 defaults.
- `upstream.upgrade-checker`: Needs the MySQL Shell Upgrade Checker JSON report for generic MySQL checks.

## Notes

- Line 6 tests that `expire-logs-days` is matched as `expire_logs_days`. The replacement is `binlog_expire_logs_seconds`.
