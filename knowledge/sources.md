# Sources

Seed sources for the PS, PXC and PXB 8.0 to 8.4 upgrade. Each URL and note below was checked with percona-dk (`search_percona_docs` and `get_percona_doc`) on 2026-12-01.

## Seed sources

| Source | Note | Status |
|--------|------|--------|
| [PS 8.4 breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html) | The most significant breaking behavioral changes, removed features and removed variables to review before upgrading from 8.0 to 8.4, each with impact, replacement and recommended action. | Verified 2026-12-01 |
| [PS upgrade overview, 8.0 to 8.4](https://docs.percona.com/percona-server/8.4/upgrade.html) | The step-by-step upgrade workflow from 8.0 to 8.4 LTS, from pre-upgrade preparation through post-upgrade validation, with links to the checklist, procedures and strategies. | Verified 2026-12-01 |
| [PS 8.4 upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html) | Pre-upgrade checks and post-upgrade validation to run in staging first. Key point for MARMOT: a removed option left in the configuration file aborts the first 8.4 start after the data directory is already upgraded, so validate with `mysqld --validate-config` before starting 8.4. | Verified 2026-12-01 |
| [PXC 8.4 upgrade guide](https://docs.percona.com/percona-xtradb-cluster/8.4/upgrade-guide.html) | Rolling upgrade to PXC 8.4, one node at a time. Requires 8.0 or later, upgrade to the latest 8.0 release first, and a node with a newer GCS protocol version cannot join a cluster on an older one. | Verified 2026-12-01 |

## Known gotchas to verify

Status stays `unverified` for any part not confirmed in Percona docs or Jira.

### PXC 8.4.11: pxc_strict_mode now enforces sql_require_primary_key

- **Claim:** In PXC 8.4.11, `pxc_strict_mode` set to `ENFORCING` or `MASTER` now enforces `sql_require_primary_key`. Follow-up work: PXC-5390.
- **Status:**
  - Behavior change: verified 2026-12-01 against the [PXC 8.4.11-11 release notes](https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.11-11.html). The release notes list it as PXC-5106: with `pxc_strict_mode` at `ENFORCING` or `MASTER`, PXC enables `sql_require_primary_key` globally, tables without a primary key can no longer be created or altered, and setting `sql_require_primary_key` to `OFF` returns an error.
  - Follow-up PXC-5390: **unverified**. Not found in percona-dk; Jira not yet checked.
- **Why it matters:** Schemas with tables lacking a primary key will hit DDL errors on PXC 8.4.11 and later under the default strict mode. MARMOT should flag these from schema DDL.

### PXB-3800: xtrabackup crash on system tablespace MLOG_FILE_EXTEND

- **Claim:** PXB-3800 is an xtrabackup crash on a system tablespace `MLOG_FILE_EXTEND` redo record, affecting PS 8.0.38 and later, and is relevant to the minimum safe source version.
- **Status:**
  - Bug and fix: verified 2026-12-01 against the [PXB 8.4.0-8 release notes](https://docs.percona.com/percona-xtrabackup/8.4/release-notes/8.4.0-8.html). The fix stops `xtrabackup` from terminating with an assertion failure in `fil_tablespace_redo_extend()` when the redo log contains an `MLOG_FILE_EXTEND` record for the system tablespace.
  - "Affects PS 8.0.38 and later": **unverified**. Not stated in the release notes found.
  - Fix in a PXB 8.0 release: **unverified**. Not found in a percona-dk search of PXB 8.0 docs.
  - Relevance to minimum safe source version: **unverified**.
- **Why it matters:** If the backup taken before the upgrade fails, the rollback plan has no safety net. MARMOT's PXB backup commands may need a minimum PXB version.
