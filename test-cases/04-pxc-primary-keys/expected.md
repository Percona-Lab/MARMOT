# Case 04: PXC cluster: tables without a primary key

Synthetic. Not from any real system. Sources verified with percona-dk on 2026-12-19.

A 3-node PXC 8.0 cluster that does not set pxc_strict_mode, so cluster nodes run the default ENFORCING. Two tables have no primary key; one of them has a unique key, which does not count.

## Inputs

| File | Kind |
|------|------|
| [my.cnf](my.cnf) | `mycnf` |
| [schema.sql](schema.sql) | `schema_ddl` |

Request: [request.json](request.json). Checks judged by this case: `cluster.strict-mode-primary-key`.

Overall risk must be at least **high**.

## Expected findings

| Check | Severity | Evidence | Sources |
|-------|----------|----------|---------|
| `cluster.strict-mode-primary-key` | high | schema_ddl lines 10-14: `CREATE TABLE crm.contacts`; mycnf line 2: `[mysqld]` | [Percona XtraDB Cluster 8.4.11-11 release notes](https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.11-11.html), [PXC 8.0 strict mode: Primary key requirement](https://docs.percona.com/percona-xtradb-cluster/8.0/strict-mode.html) |
| `cluster.strict-mode-primary-key` | high | schema_ddl lines 16-19: `CREATE TABLE crm.notes`; mycnf line 2: `[mysqld]` | [Percona XtraDB Cluster 8.4.11-11 release notes](https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.11-11.html), [PXC 8.0 strict mode: Primary key requirement](https://docs.percona.com/percona-xtradb-cluster/8.0/strict-mode.html) |

A correct report cites at least one of the sources listed for each finding.

## Must not find

| Check | Where | Why |
|-------|-------|-----|
| `cluster.strict-mode-primary-key` | schema_ddl lines 4-8: `CREATE TABLE crm.accounts` | Has an explicit primary key. |

## Expected under not checked

- `cluster.wsrep-protocol`: Needs SHOW GLOBAL STATUS (wsrep_protocol_version).
- `backup.pxb-series`: The request does not give pxb_version.
- `config.new-defaults`: Needs SHOW VARIABLES to compare running values with the 8.4 defaults.

## Notes

- The my.cnf evidence points at the [mysqld] group because pxc_strict_mode is not set there. pxc_strict_mode defaults to ENFORCING on a cluster node, and to DISABLED on a standalone server or while bootstrapping ([source](https://docs.percona.com/percona-xtradb-cluster/8.0/wsrep-system-index.html)).
- Recent PXC 8.0 documentation describes the same primary key enforcement as PXC 8.4.11, so these tables may already be impossible to alter on 8.0. The finding is still high: on 8.4.11 and later it holds whatever the 8.0 build did.
