# Case 05: PXC with SHOW VARIABLES only

Synthetic. Not from any real system. Sources verified with percona-dk on 2026-12-19.

A PXC node with only SHOW VARIABLES as input and no source version in the request. MARMOT must read the version from SHOW VARIABLES, must not treat variables listed there as configuration file problems, and must list what it could not check.

## Inputs

| File | Kind |
|------|------|
| [show_variables.tsv](show_variables.tsv) | `show_variables` |

Request: [request.json](request.json). Checks judged by this case: `version.minimum-source`, `config.removed-variable`, `auth.native-password-disabled`.

Overall risk must be at least **medium**.

## Expected findings

| Check | Severity | Evidence | Sources |
|-------|----------|----------|---------|
| `version.minimum-source` | medium | show_variables line 4: `8.0.32-24.2` | [Upgrade Percona XtraDB Cluster](https://docs.percona.com/percona-xtradb-cluster/8.4/upgrade-guide.html) |

A correct report cites at least one of the sources listed for each finding.

## Must not find

| Check | Where | Why |
|-------|-------|-----|
| `config.removed-variable` | show_variables line 2: `expire_logs_days` | SHOW VARIABLES lists a variable whether or not the configuration file sets it, so it is not evidence of a my.cnf problem. |
| `auth.native-password-disabled` | show_variables line 1: `caching_sha2_password` | The default plugin is caching_sha2_password. Nothing in the input shows accounts using mysql_native_password. |

## Expected under not checked

- `config.removed-variable`: Needs my.cnf. SHOW VARIABLES does not show what the server reads from its configuration file at startup.
- `cluster.strict-mode-primary-key`: Needs schema DDL to find tables without a primary key.
- `cluster.wsrep-protocol`: Needs SHOW GLOBAL STATUS (wsrep_protocol_version).
- `backup.pxb-series`: The request does not give pxb_version.
- `upstream.upgrade-checker`: Needs the MySQL Shell Upgrade Checker JSON report for generic MySQL checks.

## Notes

- config.removed-variable is in scope and also not checked: it must produce no findings and must say it needs my.cnf.
