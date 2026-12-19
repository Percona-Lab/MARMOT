# MARMOT upgrade report

> Worked example built by hand from synthetic inputs ([my.cnf](my.cnf), [schema.sql](schema.sql)) to show the report format. Not output from a real system.

## Summary

| | |
|---|---|
| Product | Percona XtraDB Cluster, 3 nodes |
| Upgrade | 8.0.36 to 8.4 |
| XtraBackup installed | 8.0.35-30 |
| Overall risk | **Blocker** |
| Findings | 3 blocker, 2 high, 1 medium, 1 low |
| Inputs received | my.cnf, schema DDL |
| Not checked | 4 checks (see below) |

## Findings

### F1. Blocker: default_authentication_plugin is removed in 8.4

- **Evidence:** my.cnf line 6: `default_authentication_plugin=mysql_native_password`
- **Impact:** If a removed option is still in the configuration file, the first 8.4 start aborts with an unknown variable error after the data directory has already been upgraded. The 8.0 server can no longer start that data directory, so going back means restoring a backup.
- **Action:** Remove this line from every node before the first 8.4 start. The replacement is `authentication_policy`. See F4 for the authentication change this line implies.
- **Sources:** [Compatibility and removed items in 8.4](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html), [Upgrade checklist for 8.4](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)

### F2. Blocker: expire_logs_days is removed in 8.4

- **Evidence:** my.cnf line 7: `expire_logs_days=7`
- **Impact:** Same as F1: the first 8.4 start aborts after the data directory has already been upgraded.
- **Action:** Replace this line with `binlog_expire_logs_seconds=604800` (7 days) on every node before the first 8.4 start.
- **Sources:** [Compatibility and removed items in 8.4](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html), [Upgrade checklist for 8.4](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)

### F3. Blocker: binlog_transaction_dependency_tracking is removed in 8.4

- **Evidence:** my.cnf line 8: `binlog_transaction_dependency_tracking=WRITESET`
- **Impact:** Same as F1: the first 8.4 start aborts after the data directory has already been upgraded.
- **Action:** Remove this line on every node before the first 8.4 start. No replacement is needed: the functionality is now internal, and WRITESET is the default and only mode.
- **Sources:** [Compatibility and removed items in 8.4](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html), [Upgrade checklist for 8.4](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)

### F4. High: Accounts likely use mysql_native_password, which 8.4 disables by default

- **Evidence:** my.cnf line 6: `default_authentication_plugin=mysql_native_password`
- **Impact:** This server creates new accounts with `mysql_native_password` by default, so application accounts probably use it. In 8.4, `mysql_native_password` is disabled by default and new accounts default to `caching_sha2_password`. Accounts that still use `mysql_native_password` cannot log in after the upgrade unless the plugin is re-enabled.
- **Action:** Inventory accounts that use `mysql_native_password`, check that drivers and clients support `caching_sha2_password` and TLS, and plan the account migration. For temporary compatibility only, add `mysql_native_password=ON` to the `[mysqld]` section. The plugin is removed entirely in the 9.x series.
- **Sources:** [Breaking and incompatible changes in 8.4](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html), [Authentication methods](https://docs.percona.com/percona-server/8.4/authentication-methods.html)

### F6. High: XtraBackup 8.0 cannot back up the cluster after the upgrade

- **Evidence:** request: XtraBackup 8.0.35-30
- **Impact:** The XtraBackup 8.0 series backs up 8.0 servers. XtraBackup 8.4 backs up 8.4 servers only and does not support 8.0. Once nodes run 8.4, backups taken with the installed 8.0 series stop working until XtraBackup 8.4 is installed.
- **Action:** Take the pre-upgrade backup with the installed XtraBackup 8.0. Install XtraBackup 8.4 before or during the database upgrade, and take a new full backup once the cluster runs 8.4.
- **Sources:** [Compatibility and removed items in 8.4](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html), [Percona XtraBackup 8.4.0-1 release notes](https://docs.percona.com/percona-xtrabackup/8.4/release-notes/8.4.0-1.html)

### F7. Medium: Upgrade to the latest PXC 8.0 release before upgrading to 8.4

- **Evidence:** request: source version 8.0.36
- **Impact:** The PXC upgrade guide says to upgrade to the latest 8.0 release before upgrading to 8.4. Working offline, MARMOT cannot tell whether 8.0.36 is the latest 8.0 release.
- **Action:** Check the latest PXC 8.0 release, and upgrade every node to it first if this cluster is behind.
- **Sources:** [Upgrade Percona XtraDB Cluster](https://docs.percona.com/percona-xtradb-cluster/8.4/upgrade-guide.html)

### F5. Low: shop.order_audit has no primary key, so strict mode denies DML on it

- **Evidence:** schema.sql lines 11-15, table `shop.order_audit`; my.cnf line 9: `pxc_strict_mode=ENFORCING`
- **Impact:** Under `pxc_strict_mode` ENFORCING or MASTER, PXC denies DML on tables without a primary key, in 8.0 and in 8.4, so the upgrade itself does not change this. PXC 8.4.11 also blocked CREATE and ALTER of such tables. PXC 8.4.13-13 reverts that, so the target of 8.4 (latest) is not affected.
- **Action:** Add a primary key to `shop.order_audit`. Choose the key with the application team: MARMOT does not pick one. Do not target a PXC release from 8.4.11 up to 8.4.13 while tables without a primary key remain.
- **Sources:** [Percona XtraDB Cluster 8.4.13-13 release notes](https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.13-13.html), [Percona XtraDB Cluster 8.4.11-11 release notes](https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.11-11.html)

## Not checked

| Check | Why | Would need |
|-------|-----|------------|
| config.new-defaults | Changed defaults can only be compared against running values. | SHOW VARIABLES |
| cluster.wsrep-protocol | A node with a newer Galera protocol version cannot join a cluster running an older one ([source](https://docs.percona.com/percona-xtradb-cluster/8.4/upgrade-guide.html)). | SHOW GLOBAL STATUS |
| replication.legacy-syntax | Scripts and application code are not MARMOT inputs. Review them by hand for statements removed in 8.4, such as `CHANGE MASTER TO`, `SHOW SLAVE STATUS` and `RESET MASTER` ([source](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html)). | Manual review |
| upstream.upgrade-checker | The MySQL Shell Upgrade Checker covers generic MySQL checks, such as reserved keywords and invalid objects, that MARMOT does not repeat. | Upgrade Checker JSON |

## Upgrade plan

1. **Upgrade every node to the latest PXC 8.0 release.** Do this first if the cluster is behind. (F7) [Source](https://docs.percona.com/percona-xtradb-cluster/8.4/upgrade-guide.html)
2. **Take and prepare a full backup with XtraBackup 8.0.** See Backup below. Do not continue until the backup is prepared and tested. (F6) [Source](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)
3. **Fix the configuration file on every node.** Remove `default_authentication_plugin` and `binlog_transaction_dependency_tracking`. Replace `expire_logs_days=7` with `binlog_expire_logs_seconds=604800`. Decide on authentication first (step 4), because it decides whether `mysql_native_password=ON` is added for now. (F1, F2, F3) [Source](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html), [source](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)
4. **Inventory accounts that use mysql_native_password.** Migrate them to `caching_sha2_password` after checking client and driver support, or plan to add `mysql_native_password=ON` to `[mysqld]` as a temporary measure. (F4) [Source](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)
   ```sql
   SELECT user, host FROM mysql.user WHERE plugin = 'mysql_native_password';
   ```
5. **Add a primary key to shop.order_audit.** Agree on the key with the application team and apply it in a normal change window. The upgrade to 8.4.13 or later does not require it, but it lifts the DML restriction and removes the risk if a release from 8.4.11 up to 8.4.13 is ever used. (F5) [Source](https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.13-13.html)
6. **Compare the Galera protocol version.** Run this on a cluster member and on the first upgraded node, and compare the results. A node with a newer protocol version cannot join a cluster running an older one. [Source](https://docs.percona.com/percona-xtradb-cluster/8.4/upgrade-guide.html)
   ```sql
   SHOW GLOBAL STATUS LIKE 'wsrep_protocol_version';
   ```
7. **Upgrade one node at a time (in-place rolling upgrade).** Check the application can run on a smaller cluster first. For each node: stop it, uninstall the PXC 8.0 packages without deleting the data directory, install the PXC 8.4 packages, validate the configuration, then start `mysqld` and wait for the node to sync. During the upgrade, send application writes only to nodes still on 8.0. On RPM systems, run the validation after installing the 8.4 packages and before starting the server. DEB packages start the server during install, so validate on a staging host first. Package names and repository setup are tracked in `packaging/` (issue #2). [Source](https://docs.percona.com/percona-xtradb-cluster/8.4/upgrade-guide.html), [source](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)
   ```shell
   sudo mysqld --validate-config --user=mysql
   ```
8. **Validate the upgrade.** Check connectivity and authentication, replication health, performance baselines, logs and metrics, and backup and recovery, following the checklist's post-upgrade validation section. [Source](https://docs.percona.com/percona-server/8.4/upgrade.html)
9. **Switch to XtraBackup 8.4 and take a new full backup.** Backups of the 8.4 cluster need XtraBackup 8.4. (F6) [Source](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html)

## Backup

XtraBackup series needed: **8.0 before the upgrade, 8.4 after it** ([source](https://docs.percona.com/percona-xtrabackup/8.4/release-notes/8.4.0-1.html)).

1. **Take a full backup with XtraBackup 8.0, as the mysql user.** Run xtrabackup as `mysql` so the mysql user can read the backup files. The target directory must not already contain files. [Source](https://docs.percona.com/percona-xtrabackup/8.0/xtrabackup-option-reference.html), [source](https://docs.percona.com/percona-xtrabackup/8.0/backup-os-user.html)
   ```shell
   sudo -u mysql xtrabackup --backup --target-dir=/backups/pre-8.4
   ```
2. **Prepare the backup.** Preparing runs recovery on the backup so it is ready to restore. [Source](https://docs.percona.com/percona-xtrabackup/8.0/xtrabackup-option-reference.html)
   ```shell
   sudo -u mysql xtrabackup --prepare --target-dir=/backups/pre-8.4
   ```

## Rollback

1. **Before a node's first 8.4 start: revert packages and configuration.** The server upgrades the data directory on its first 8.4 start. Until then, reinstall the PXC 8.0 packages and restore the old configuration file. [Source](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)
2. **After a node has started on 8.4: restore the XtraBackup 8.0 backup.** An upgraded data directory cannot go back to 8.0 in place. Moving from 8.4 to 8.0 is only possible through a logical dump and load, or through replication, and only if no new 8.4 functionality has been applied to the data. Restoring the pre-upgrade backup is the dependable route. Note that an 8.0 node cannot join a PXC 8.4 cluster. [Source](https://docs.percona.com/percona-server/8.4/downgrade.html), [source](https://docs.percona.com/percona-xtradb-cluster/8.4/upgrade-guide.html), [source](https://docs.percona.com/percona-xtrabackup/8.0/backup-os-user.html)
   ```shell
   sudo -u mysql xtrabackup --copy-back --target-dir=/backups/pre-8.4
   ```

## Sources

All verified with percona-dk on 2026-12-19.

- [Compatibility and removed items in 8.4](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html)
- [Upgrade checklist for 8.4](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)
- [Breaking and incompatible changes in 8.4](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html)
- [Authentication methods](https://docs.percona.com/percona-server/8.4/authentication-methods.html)
- [Upgrade from 8.0 to 8.4 overview](https://docs.percona.com/percona-server/8.4/upgrade.html)
- [Downgrade Percona Server for MySQL](https://docs.percona.com/percona-server/8.4/downgrade.html)
- [Upgrade Percona XtraDB Cluster](https://docs.percona.com/percona-xtradb-cluster/8.4/upgrade-guide.html)
- [Percona XtraDB Cluster 8.4.11-11 release notes](https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.11-11.html)
- [Percona XtraDB Cluster 8.4.13-13 release notes](https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.13-13.html)
- [Percona XtraBackup 8.4.0-1 release notes](https://docs.percona.com/percona-xtrabackup/8.4/release-notes/8.4.0-1.html)
- [The xtrabackup command-line options](https://docs.percona.com/percona-xtrabackup/8.0/xtrabackup-option-reference.html)
- [Operating system user for xtrabackup](https://docs.percona.com/percona-xtrabackup/8.0/backup-os-user.html)
