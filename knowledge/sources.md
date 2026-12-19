# Sources

Seed sources for the PS, PXC and PXB 8.0 to 8.4 upgrade. Each URL and note below was checked with percona-dk (`search_percona_docs` and `get_percona_doc`) on 2026-12-01.

## Seed sources

| Source | Note | Status |
|--------|------|--------|
| [PS 8.4 breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html) | The most significant breaking behavioral changes, removed features and removed variables to review before upgrading from 8.0 to 8.4, each with impact, replacement and recommended action. | Verified 2026-12-01 |
| [PS upgrade overview, 8.0 to 8.4](https://docs.percona.com/percona-server/8.4/upgrade.html) | The step-by-step upgrade workflow from 8.0 to 8.4 LTS, from pre-upgrade preparation through post-upgrade validation, with links to the checklist, procedures and strategies. | Verified 2026-12-01 |
| [PS 8.4 upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html) | Pre-upgrade checks and post-upgrade validation to run in staging first. Key point for MARMOT: a removed option left in the configuration file aborts the first 8.4 start after the data directory is already upgraded, so validate with `mysqld --validate-config` before starting 8.4. | Verified 2026-12-01 |
| [PXC 8.4 upgrade guide](https://docs.percona.com/percona-xtradb-cluster/8.4/upgrade-guide.html) | Rolling upgrade to PXC 8.4, one node at a time. Requires 8.0 or later, upgrade to the latest 8.0 release first, and a node with a newer GCS protocol version cannot join a cluster on an older one. | Verified 2026-12-01 |

## Known gotchas: resolved 2026-12-19

Both gotchas from the seed list are now entries in [breaking-changes.md](breaking-changes.md), checked with percona-dk on 2026-12-19.

- **PXC 8.4.11 strict mode and primary keys.** The PXC 8.4.11-11 release notes (PXC-5106) are still correct for 8.4.11, but the [PXC 8.4.13-13 release notes](https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.13-13.html) (PXC-5341) revert the change. On 8.4.13 and later, tables without a primary key can be created and altered again, and DML on them is still denied under `ENFORCING` or `MASTER`, as it was before 8.4.11. See `cluster.pk-ddl-blocked` and `cluster.strict-mode-primary-key`. The follow-up PXC-5390 is not in any release notes and stays on the watch list.
- **PXB-3800.** The fix is verified in the [PXB 8.4.0-8 release notes](https://docs.percona.com/percona-xtrabackup/8.4/release-notes/8.4.0-8.html) and is now `backup.pxb-minimum`. No PXB 8.0 release notes mention a fix, and Percona docs do not say which 8.0 server versions are affected, so both points stay `unverified` on the watch list. MARMOT does not use PXB-3800 to set a minimum source version.
