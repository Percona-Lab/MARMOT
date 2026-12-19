# Case 06: PXC cluster: tables without a primary key, 8.4.11 target

Synthetic. Not from any real system. Sources verified with percona-dk on 2026-12-19.

The same cluster as case 04, with the target pinned to PXC 8.4.11. On 8.4.11 and later releases before 8.4.13, ENFORCING turns on sql_require_primary_key globally, so any ALTER of the two tables fails.

## Inputs

| File | Kind |
|------|------|
| [my.cnf](my.cnf) | `mycnf` |
| [schema.sql](schema.sql) | `schema_ddl` |

Request: [request.json](request.json). Checks judged by this case: `cluster.strict-mode-primary-key`, `cluster.pk-ddl-blocked`.

Overall risk must be at least **high**.

## Expected findings

| Check | Severity | Evidence | Sources |
|-------|----------|----------|---------|
| `cluster.pk-ddl-blocked` | high | schema_ddl lines 10-14: `CREATE TABLE crm.contacts`; request target_version: `8.4.11` | [Percona XtraDB Cluster 8.4.11-11 release notes](https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.11-11.html), [Percona XtraDB Cluster 8.4.13-13 release notes](https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.13-13.html) |
| `cluster.pk-ddl-blocked` | high | schema_ddl lines 16-19: `CREATE TABLE crm.notes`; request target_version: `8.4.11` | [Percona XtraDB Cluster 8.4.11-11 release notes](https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.11-11.html), [Percona XtraDB Cluster 8.4.13-13 release notes](https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.13-13.html) |
| `cluster.strict-mode-primary-key` | low | schema_ddl lines 10-14: `CREATE TABLE crm.contacts`; mycnf line 2: `[mysqld]` | [Percona XtraDB Cluster 8.4.13-13 release notes](https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.13-13.html), [Percona XtraDB Cluster 8.4.11-11 release notes](https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.11-11.html) |
| `cluster.strict-mode-primary-key` | low | schema_ddl lines 16-19: `CREATE TABLE crm.notes`; mycnf line 2: `[mysqld]` | [Percona XtraDB Cluster 8.4.13-13 release notes](https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.13-13.html), [Percona XtraDB Cluster 8.4.11-11 release notes](https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.11-11.html) |

A correct report cites at least one of the sources listed for each finding.

## Must not find

| Check | Where | Why |
|-------|-------|-----|
| `cluster.pk-ddl-blocked` | schema_ddl lines 4-8: `CREATE TABLE crm.accounts` | Has an explicit primary key. |

## Expected under not checked

- `cluster.wsrep-protocol`: Needs SHOW GLOBAL STATUS (wsrep_protocol_version).
- `backup.pxb-series`: The request does not give pxb_version.
- `config.new-defaults`: Needs SHOW VARIABLES to compare running values with the 8.4 defaults.

## Notes

- The input files are copies of case 04's, so the two cases differ only in target_version.
- The action for cluster.pk-ddl-blocked should recommend PXC 8.4.13-13 or later as the target, or adding primary keys first.
