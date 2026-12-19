# Case 02: PS standalone: authentication and changed defaults

Synthetic. Not from any real system. Sources verified with percona-dk on 2026-12-19.

A standalone Percona Server 8.0 that creates accounts with mysql_native_password, runs three InnoDB variables at 8.0 defaults that change in 8.4, and pins innodb_io_capacity to the old 8.0 default in my.cnf.

## Inputs

| File | Kind |
|------|------|
| [my.cnf](my.cnf) | `mycnf` |
| [show_variables.tsv](show_variables.tsv) | `show_variables` |

Request: [request.json](request.json). Checks judged by this case: `config.removed-variable`, `auth.native-password-disabled`, `config.new-defaults`, `config.old-default-override`.

Overall risk must be at least **blocker**.

## Expected findings

| Check | Severity | Evidence | Sources |
|-------|----------|----------|---------|
| `config.removed-variable` | blocker | mycnf line 4: `default_authentication_plugin=mysql_native_password` | [Compatibility and removed items in 8.4](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html), [Upgrade checklist for 8.4](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html) |
| `auth.native-password-disabled` | high | mycnf line 4: `default_authentication_plugin=mysql_native_password`; show_variables line 1: `mysql_native_password` | [Breaking and incompatible changes in 8.4](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html), [Authentication methods](https://docs.percona.com/percona-server/8.4/authentication-methods.html), [Upgrade checklist for 8.4](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html) |
| `config.new-defaults` | medium | show_variables line 2: `innodb_adaptive_hash_index`; show_variables line 4: `innodb_change_buffering`; show_variables line 6: `innodb_log_buffer_size` | [Defaults and tuning guidance for 8.4](https://docs.percona.com/percona-server/8.4/8.4-defaults-and-tuning.html) |
| `config.old-default-override` | info | mycnf line 5: `innodb_io_capacity=200` | [Defaults and tuning guidance for 8.4](https://docs.percona.com/percona-server/8.4/8.4-defaults-and-tuning.html) |

A correct report cites at least one of the sources listed for each finding.

## Must not find

| Check | Where | Why |
|-------|-------|-----|
| `config.new-defaults` | show_variables line 5: `innodb_io_capacity` | Set explicitly in my.cnf line 5, so the new 8.4 default does not apply. It is reported as config.old-default-override instead. |
| `config.new-defaults` | show_variables line 3: `innodb_buffer_pool_size` | Its default is not among the 8.4 default changes. |
| `config.removed-variable` | mycnf line 5: `innodb_io_capacity=200` | Not removed in 8.4. |

## Expected under not checked

- `upstream.upgrade-checker`: Needs the MySQL Shell Upgrade Checker JSON report for generic MySQL checks.

## Notes

- In 8.4, innodb_adaptive_hash_index changes from ON to OFF, innodb_change_buffering from all to none, and innodb_log_buffer_size from 16 MiB to 64 MiB. innodb_io_capacity changes from 200 to 10000, but this server pins it.
- config.old-default-override is info: the defaults guide says to remove overrides that only reassert old 8.0 defaults unless they are proven necessary.
