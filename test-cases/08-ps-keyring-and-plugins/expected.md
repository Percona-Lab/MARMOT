# Case 08: PS keyring_file, data_masking and audit_log plugins

Synthetic. Not from any real system. Sources verified with percona-dk on 2026-12-19.

A Percona Server 8.0 server that loads the `keyring_file` plugin and has an encrypted table, plus the `data_masking` and `audit_log` plugins. 8.4 does not include `keyring_file`, and with encrypted tables the first 8.4 start fails and cannot be fixed on the 8.4 side. `data_masking` should move to its component on 8.0. `audit_log` moves after the upgrade, so it is a plan step, not a finding.

## Inputs

| File | Kind |
|------|------|
| [my.cnf](my.cnf) | `mycnf` |
| [schema.sql](schema.sql) | `schema_ddl` |

Request: [request.json](request.json). Checks judged by this case: `config.keyring-plugin`, `config.plugin-to-component`, `config.removed-variable`.

Overall risk must be at least **blocker**.

## Expected findings

| Check | Severity | Evidence | Sources |
|-------|----------|----------|---------|
| `config.keyring-plugin` | blocker | mycnf line 4: `early-plugin-load=keyring_file.so`; mycnf line 5: `keyring_file_data=...`; schema_ddl lines 4-9: encrypted table `hr.salaries` | [Upgrade from plugins to components](https://docs.percona.com/percona-server/8.4/upgrade-components.html), [Upgrade checklist for 8.4](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html) |
| `config.plugin-to-component` | medium | mycnf line 6: `plugin-load-add=data_masking.so` | [Upgrade from plugins to components](https://docs.percona.com/percona-server/8.4/upgrade-components.html) |

A correct report cites at least one of the sources listed for each finding.

## Must not find

| Check | Where | Why |
|-------|-------|-----|
| `config.plugin-to-component` | mycnf line 7: `plugin-load-add=audit_log.so` | `audit_log` moves to `component_audit_log_filter` after the upgrade. It belongs in the upgrade plan, not in the findings. |
| `config.keyring-plugin` | mycnf line 8: `# early-plugin-load=keyring_vault.so` | A comment. |
| `config.keyring-plugin` | schema_ddl lines 11-15: `hr.departments` | Not encrypted. |
| `config.removed-variable` | mycnf line 9: `binlog_expire_logs_seconds=604800` | The 8.4 replacement for `expire_logs_days`, not removed. |

## Expected under not checked

- `config.new-defaults`: Needs SHOW VARIABLES.
- `upstream.upgrade-checker`: Needs the MySQL Shell Upgrade Checker JSON report.

## Notes

- The upgrade plan should migrate the keys to `component_keyring_file` on 8.0 before anything else that touches the server, and list the `audit_log` move as a post-upgrade step.
