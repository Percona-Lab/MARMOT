# Breaking changes, 8.0 to 8.4

Generated from [breaking-changes.json](breaking-changes.json) by `python3 knowledge/render.py`. Do not edit by hand.

Every source was checked with percona-dk on 2026-12-23. Sources marked upstream are the MySQL manual, used where Percona docs defer to it.

`use` says how MARMOT uses an entry: `finding` entries become report findings when the inputs show the problem; `plan` entries shape the upgrade plan or the not-checked list.

## Checks

| Check | Entries | Severity | Use | Products |
|-------|---------|----------|-----|----------|
| [`auth.native-password-disabled`](#authnative-password-disabled) | 1 | high | finding | PS, PXC |
| [`backup.pxb-minimum`](#backuppxb-minimum) | 1 | low | plan | PXB |
| [`backup.pxb-series`](#backuppxb-series) | 1 | high | finding | PS, PXC, PXB |
| [`backup.rollback-restore`](#backuprollback-restore) | 1 | info | plan | PS, PXC |
| [`cluster.mixed-versions`](#clustermixed-versions) | 1 | info | plan | PXC |
| [`cluster.pk-ddl-blocked`](#clusterpk-ddl-blocked) | 1 | high | finding | PXC |
| [`cluster.strict-mode-primary-key`](#clusterstrict-mode-primary-key) | 1 | low | finding | PXC |
| [`cluster.wsrep-protocol`](#clusterwsrep-protocol) | 1 | info | plan | PXC |
| [`config.keyring-plugin`](#configkeyring-plugin) | 2 | blocker, high | finding | PS, PXC |
| [`config.new-defaults`](#confignew-defaults) | 11 | medium | finding | PS, PXC |
| [`config.numa-populate`](#confignuma-populate) | 1 | low | finding | PS, PXC |
| [`config.old-default-override`](#configold-default-override) | 1 | info | finding | PS, PXC |
| [`config.plugin-to-component`](#configplugin-to-component) | 1 | medium | finding | PS, PXC |
| [`config.removed-variable`](#configremoved-variable) | 32 | blocker, low | finding | PS, PXC |
| [`replication.legacy-counters`](#replicationlegacy-counters) | 1 | info | plan | PS, PXC |
| [`replication.legacy-syntax`](#replicationlegacy-syntax) | 2 | blocker, high | finding | PS, PXC |
| [`schema.autoinc-float`](#schemaautoinc-float) | 1 | high | finding | PS, PXC |
| [`schema.fk-non-standard-key`](#schemafk-non-standard-key) | 1 | medium | finding | PS, PXC |
| [`schema.reserved-keywords`](#schemareserved-keywords) | 1 | medium | finding | PS, PXC |
| [`schema.spatial-index`](#schemaspatial-index) | 1 | high | finding | PS, PXC |
| [`tooling.percona-toolkit`](#toolingpercona-toolkit) | 1 | medium | plan | PS, PXC |
| [`tooling.proxysql`](#toolingproxysql) | 1 | medium | plan | PXC |
| [`upgrade.slow-shutdown`](#upgradeslow-shutdown) | 1 | info | plan | PS, PXC |
| [`upstream.upgrade-checker`](#upstreamupgrade-checker) | 1 | info | plan | PS, PXC |
| [`version.minimum-source`](#versionminimum-source) | 1 | medium | finding | PXC |

## auth.native-password-disabled

### mysql_native_password is disabled by default in 8.4

- **Severity:** high | **Use:** finding | **Products:** PS, PXC | **Inputs:** `mycnf`, `show_variables`
- **Replacement:** caching_sha2_password
- **Action:** Inventory accounts and applications that use mysql_native_password, check that drivers support caching_sha2_password, and plan the migration. --mysql-native-password=ON is a temporary fallback only: the plugin is removed in the 9.x series.
- **Sources:** [PS 8.4: Breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html), [PS 8.4: Authentication methods](https://docs.percona.com/percona-server/8.4/authentication-methods.html)

## backup.pxb-minimum

### Use PXB 8.4.0-8 or later for backups after the upgrade (PXB-3800)

- **Severity:** low | **Use:** plan | **Products:** PXB | **Inputs:** `request`
- **Replacement:** PXB 8.4.0-8
- **Action:** PXB 8.4.0-8 fixes an assertion failure in fil_tablespace_redo_extend() when the redo log has an MLOG_FILE_EXTEND record for the system tablespace. Use it or later for the post-upgrade backup.
- **Sources:** [PXB 8.4.0-8 release notes](https://docs.percona.com/percona-xtrabackup/8.4/release-notes/8.4.0-8.html)

## backup.pxb-series

### PXB 8.4 backs up 8.4 servers only, and PXB 8.0 is needed for the backup before the upgrade

- **Severity:** high | **Use:** finding | **Products:** PS, PXC, PXB | **Inputs:** `request`
- **Action:** Take the pre-upgrade backup with PXB 8.0 (percona-xtrabackup-80). After the upgrade, switch to PXB 8.4 (percona-xtrabackup-84) and take a new full backup.
- **Sources:** [PS 8.4: Compatibility and removed items](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html), [PXB 8.4.0-1 release notes](https://docs.percona.com/percona-xtrabackup/8.4/release-notes/8.4.0-1.html)

## backup.rollback-restore

### After the first 8.4 start, going back to 8.0 means restoring the backup

- **Severity:** info | **Use:** plan | **Products:** PS, PXC | **Inputs:** none (manual review)
- **Action:** The data dictionary is upgraded before the configuration is validated, and 8.0 cannot start the upgraded data directory. Validate the configuration with mysqld --validate-config before the first start, and rehearse the restore.
- **Sources:** [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)

## cluster.mixed-versions

### Keep writes on 8.0 nodes while the cluster mixes 8.0 and 8.4

- **Severity:** info | **Use:** plan | **Products:** PXC | **Inputs:** none (manual review)
- **Action:** Send application writes only to lower-version nodes during the rolling upgrade, and check that DDL behaves the same on 8.0 and 8.4. Example: 8.0 accepts a new foreign key that references a non-unique or partial key, and 8.4 rejects it by default (restrict_fk_on_non_standard_key=ON). The PXC upgrade guide states this example the other way round. MARMOT's test on Percona Server 8.4.13-13 rejected the statement, as the MySQL manual says. How a mixed cluster handles it is untested, so avoid such DDL during the rolling upgrade.
- **Sources:** [PXC 8.4: Upgrade guide](https://docs.percona.com/percona-xtradb-cluster/8.4/upgrade-guide.html), [MySQL 8.4: Server system variables (restrict_fk_on_non_standard_key)](https://dev.mysql.com/doc/refman/8.4/en/server-system-variables.html) (upstream)

## cluster.pk-ddl-blocked

### PXC 8.4.11 up to 8.4.13 also blocks CREATE and ALTER of tables without a primary key

- **Severity:** high | **Use:** finding | **Products:** PXC | **Target:** from 8.4.11 and before 8.4.13 | **Inputs:** `schema_ddl`
- **Action:** Target PXC 8.4.13-13 or later, which reverts this. On 8.4.11 and later releases before 8.4.13, ENFORCING or MASTER turns on sql_require_primary_key globally and rejects setting it to OFF, so any ALTER of these tables fails.
- **Sources:** [PXC 8.4.11-11 release notes](https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.11-11.html), [PXC 8.4.13-13 release notes](https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.13-13.html)

## cluster.strict-mode-primary-key

### Table without a primary key: strict mode denies DML on it

- **Severity:** low | **Use:** finding | **Products:** PXC | **Inputs:** `schema_ddl`, `mycnf`, `show_variables`
- **Action:** Add a primary key. This is not new in 8.4: under ENFORCING or MASTER, DML on such tables is denied in 8.0 and 8.4. It matters for the upgrade because of the next rule.
- **Sources:** [PXC 8.4.13-13 release notes](https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.13-13.html), [PXC 8.4.11-11 release notes](https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.11-11.html), [PXC 8.0: wsrep system variables, pxc_strict_mode](https://docs.percona.com/percona-xtradb-cluster/8.0/wsrep-system-index.html)

## cluster.wsrep-protocol

### A node with a newer GCS protocol version cannot join a cluster on an older one

- **Severity:** info | **Use:** plan | **Products:** PXC | **Inputs:** `show_global_status`
- **Action:** Compare SHOW GLOBAL STATUS LIKE 'wsrep_protocol_version' on a cluster member and on the joining node.
- **Sources:** [PXC 8.4: Upgrade guide](https://docs.percona.com/percona-xtradb-cluster/8.4/upgrade-guide.html)

## config.keyring-plugin

### The keyring_file plugin is not in 8.4

- **Severity:** blocker | **Use:** finding | **Products:** PS, PXC | **Inputs:** `mycnf`
- **Replacement:** component_keyring_file
- **Action:** Migrate the keys to component_keyring_file while the server still runs 8.0. With encrypted tables, the first 8.4 start aborts and cannot be fixed on the 8.4 side.
- **Sources:** [PS 8.4: Upgrade from plugins to components](https://docs.percona.com/percona-server/8.4/upgrade-components.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html), [PXC 8.4: Upgrade guide](https://docs.percona.com/percona-xtradb-cluster/8.4/upgrade-guide.html)

### The keyring_vault plugin is replaced by component_keyring_vault

- **Severity:** high | **Use:** finding | **Products:** PS, PXC | **Inputs:** `mycnf`
- **Replacement:** component_keyring_vault
- **Action:** Convert the keyring_vault_config file to the component's JSON format and replace the plugin settings with the component manifest and configuration. Test in staging first.
- **Sources:** [PS 8.4: Upgrade from plugins to components](https://docs.percona.com/percona-server/8.4/upgrade-components.html), [PXC 8.4: Upgrade guide](https://docs.percona.com/percona-xtradb-cluster/8.4/upgrade-guide.html)

## config.new-defaults

### innodb_adaptive_hash_index default changes from ON to OFF

- **Severity:** medium | **Use:** finding | **Products:** PS, PXC | **Inputs:** `show_variables`, `mycnf`
- **Action:** Report as one grouped finding for all running values that sit at the 8.0 default and are not set in my.cnf. Benchmark on 8.4 before overriding.
- **Sources:** [PS 8.4: Defaults and tuning guidance](https://docs.percona.com/percona-server/8.4/8.4-defaults-and-tuning.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)

### innodb_change_buffering default changes from all to none

- **Severity:** medium | **Use:** finding | **Products:** PS, PXC | **Inputs:** `show_variables`, `mycnf`
- **Action:** Report as one grouped finding for all running values that sit at the 8.0 default and are not set in my.cnf. Benchmark on 8.4 before overriding.
- **Sources:** [PS 8.4: Defaults and tuning guidance](https://docs.percona.com/percona-server/8.4/8.4-defaults-and-tuning.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)

### innodb_doublewrite_files default changes from innodb_buffer_pool_instances * 2 to 2

- **Severity:** medium | **Use:** finding | **Products:** PS, PXC | **Inputs:** `show_variables`, `mycnf`
- **Action:** Report as one grouped finding for all running values that sit at the 8.0 default and are not set in my.cnf. Benchmark on 8.4 before overriding.
- **Sources:** [PS 8.4: Defaults and tuning guidance](https://docs.percona.com/percona-server/8.4/8.4-defaults-and-tuning.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)

### innodb_doublewrite_pages default changes from 4 to 128

- **Severity:** medium | **Use:** finding | **Products:** PS, PXC | **Inputs:** `show_variables`, `mycnf`
- **Action:** Report as one grouped finding for all running values that sit at the 8.0 default and are not set in my.cnf. Benchmark on 8.4 before overriding.
- **Sources:** [PS 8.4: Defaults and tuning guidance](https://docs.percona.com/percona-server/8.4/8.4-defaults-and-tuning.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)

### innodb_flush_method default changes from fsync to O_DIRECT if supported, otherwise fsync (Linux)

- **Severity:** medium | **Use:** finding | **Products:** PS, PXC | **Inputs:** `show_variables`, `mycnf`
- **Action:** Report as one grouped finding for all running values that sit at the 8.0 default and are not set in my.cnf. Benchmark on 8.4 before overriding.
- **Sources:** [PS 8.4: Defaults and tuning guidance](https://docs.percona.com/percona-server/8.4/8.4-defaults-and-tuning.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)

### innodb_io_capacity default changes from 200 to 10000

- **Severity:** medium | **Use:** finding | **Products:** PS, PXC | **Inputs:** `show_variables`, `mycnf`
- **Action:** Report as one grouped finding for all running values that sit at the 8.0 default and are not set in my.cnf. Benchmark on 8.4 before overriding.
- **Sources:** [PS 8.4: Defaults and tuning guidance](https://docs.percona.com/percona-server/8.4/8.4-defaults-and-tuning.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)

### innodb_log_buffer_size default changes from 16777216 to 67108864

- **Severity:** medium | **Use:** finding | **Products:** PS, PXC | **Inputs:** `show_variables`, `mycnf`
- **Action:** Report as one grouped finding for all running values that sit at the 8.0 default and are not set in my.cnf. Benchmark on 8.4 before overriding.
- **Sources:** [PS 8.4: Defaults and tuning guidance](https://docs.percona.com/percona-server/8.4/8.4-defaults-and-tuning.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)

### innodb_buffer_pool_populate default changes from not in 8.0 to ON

- **Severity:** medium | **Use:** finding | **Products:** PS, PXC | **Inputs:** `show_variables`, `mycnf`
- **Action:** Report as one grouped finding for all running values that sit at the 8.0 default and are not set in my.cnf. Benchmark on 8.4 before overriding.
- **Sources:** [PS 8.4: Defaults and tuning guidance](https://docs.percona.com/percona-server/8.4/8.4-defaults-and-tuning.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)

### innodb_numa_interleave default changes from OFF to ON

- **Severity:** medium | **Use:** finding | **Products:** PS, PXC | **Inputs:** `show_variables`, `mycnf`
- **Action:** Report as one grouped finding for all running values that sit at the 8.0 default and are not set in my.cnf. Benchmark on 8.4 before overriding.
- **Sources:** [PS 8.4: Defaults and tuning guidance](https://docs.percona.com/percona-server/8.4/8.4-defaults-and-tuning.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)

### temptable_max_ram default changes from 1073741824 to 3% of total memory, 1 to 4 GiB

- **Severity:** medium | **Use:** finding | **Products:** PS, PXC | **Inputs:** `show_variables`, `mycnf`
- **Action:** Report as one grouped finding for all running values that sit at the 8.0 default and are not set in my.cnf. Benchmark on 8.4 before overriding.
- **Sources:** [PS 8.4: Defaults and tuning guidance](https://docs.percona.com/percona-server/8.4/8.4-defaults-and-tuning.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)

### innodb_parallel_read_threads default changes from 4 to logical processors / 8, minimum 4

- **Severity:** medium | **Use:** finding | **Products:** PS, PXC | **Inputs:** `show_variables`, `mycnf`
- **Action:** Report as one grouped finding for all running values that sit at the 8.0 default and are not set in my.cnf. Benchmark on 8.4 before overriding.
- **Sources:** [PS 8.4: Defaults and tuning guidance](https://docs.percona.com/percona-server/8.4/8.4-defaults-and-tuning.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)

## config.numa-populate

### innodb_numa_interleave=OFF no longer skips buffer pool pre-faulting from 8.4.11

- **Severity:** low | **Use:** finding | **Products:** PS, PXC | **Target:** from 8.4.11 | **Inputs:** `mycnf`
- **Replacement:** innodb_buffer_pool_populate=OFF
- **Action:** Also set innodb_buffer_pool_populate=OFF to keep the startup behavior of 8.4.10 and earlier.
- **Sources:** [PS 8.4: Defaults and tuning guidance](https://docs.percona.com/percona-server/8.4/8.4-defaults-and-tuning.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)

## config.old-default-override

### my.cnf pins a variable to its old 8.0 default

- **Severity:** info | **Use:** finding | **Products:** PS, PXC | **Inputs:** `mycnf`
- **Action:** Remove overrides that only reassert old 8.0 defaults unless they are proven necessary.
- **Sources:** [PS 8.4: Defaults and tuning guidance](https://docs.percona.com/percona-server/8.4/8.4-defaults-and-tuning.html)

## config.plugin-to-component

### Move from the data_masking plugin to component_masking_functions in 8.0

- **Severity:** medium | **Use:** finding | **Products:** PS, PXC | **Inputs:** `mycnf`
- **Replacement:** component_masking_functions
- **Action:** Switch to the component while still on 8.0, before the upgrade.
- **Sources:** [PS 8.4: Upgrade from plugins to components](https://docs.percona.com/percona-server/8.4/upgrade-components.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)

## config.removed-variable

Inputs: `mycnf`. Action for every row: Remove the option from every server option group before the first 8.4 start, and use the replacement if there is one.

| Option | Replacement | Severity | Sources |
|--------|-------------|----------|---------|
| `avoid_temporal_upgrade` | None listed | blocker | [PS 8.4: Compatibility and removed items](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html) |
| `binlog_transaction_dependency_tracking` | None. WRITESET is now internal and the only mode. | blocker | [PS 8.4: Compatibility and removed items](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html) |
| `character-set-client-handshake` | None listed | blocker | [PS 8.4: Compatibility and removed items](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html) |
| `default_authentication_plugin` | authentication_policy | blocker | [PS 8.4: Compatibility and removed items](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html), [PS 8.4: Breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html) |
| `expire_logs_days` | binlog_expire_logs_seconds | blocker | [PS 8.4: Compatibility and removed items](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html), [PS 8.4: Breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html) |
| `group_replication_ip_whitelist` | None listed | blocker | [PS 8.4: Compatibility and removed items](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html) |
| `group_replication_primary_member` | None listed | blocker | [PS 8.4: Compatibility and removed items](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html) |
| `group_replication_recovery_complete_at` | None listed | blocker | [PS 8.4: Compatibility and removed items](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html) |
| `have_openssl` | None listed | blocker | [PS 8.4: Compatibility and removed items](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html) |
| `have_ssl` | None listed | blocker | [PS 8.4: Compatibility and removed items](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html) |
| `admin-ssl` | --tls-version and --admin-tls-version | blocker | [PS 8.4: Compatibility and removed items](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html) |
| `authentication_fido_rp_id` | None listed | blocker | [PS 8.4: Compatibility and removed items](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html) |
| `language` | None listed | blocker | [PS 8.4: Compatibility and removed items](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html) |
| `old` | None listed | blocker | [PS 8.4: Compatibility and removed items](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html) |
| `new` | None listed | blocker | [PS 8.4: Compatibility and removed items](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html) |
| `transaction_write_set_extraction` | None listed | blocker | [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html) |
| `master_info_repository` | None listed | blocker | [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html) |
| `relay_log_info_repository` | None listed | blocker | [MySQL 8.4: What is new since 8.0](https://dev.mysql.com/doc/refman/8.4/en/mysql-nutshell.html), [PS 8.4: Breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html) |
| `relay_log_info_file` | None listed | blocker | [MySQL 8.4: What is new since 8.0](https://dev.mysql.com/doc/refman/8.4/en/mysql-nutshell.html), [PS 8.4: Breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html) |
| `master_info_file` | None listed | blocker | [MySQL 8.4: What is new since 8.0](https://dev.mysql.com/doc/refman/8.4/en/mysql-nutshell.html), [PS 8.4: Breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html) |
| `slave_rows_search_algorithms` | None listed | blocker | [MySQL 8.4: What is new since 8.0](https://dev.mysql.com/doc/refman/8.4/en/mysql-nutshell.html), [PS 8.4: Breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html) |
| `show_old_temporals` | None listed | blocker | [MySQL 8.4: What is new since 8.0](https://dev.mysql.com/doc/refman/8.4/en/mysql-nutshell.html), [PS 8.4: Breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html) |
| `log_bin_use_v1_row_events` | None listed | blocker | [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html) |
| `ssl` | --tls-version | blocker | [MySQL 8.4: What is new since 8.0](https://dev.mysql.com/doc/refman/8.4/en/mysql-nutshell.html), [PS 8.4: Breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html) |
| `skip-host-cache` | host_cache_size=0 | blocker | [MySQL 8.4: What is new since 8.0](https://dev.mysql.com/doc/refman/8.4/en/mysql-nutshell.html), [PS 8.4: Breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html) |
| `innodb` | None listed | blocker | [MySQL 8.4: What is new since 8.0](https://dev.mysql.com/doc/refman/8.4/en/mysql-nutshell.html), [PS 8.4: Breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html) |
| `no-dd-upgrade` | --upgrade=NONE | blocker | [MySQL 8.4: What is new since 8.0](https://dev.mysql.com/doc/refman/8.4/en/mysql-nutshell.html), [PS 8.4: Breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html) |
| `old-style-user-limits` | None listed | blocker | [MySQL 8.4: What is new since 8.0](https://dev.mysql.com/doc/refman/8.4/en/mysql-nutshell.html), [PS 8.4: Breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html) |
| `abort-slave-event-count` | None listed | blocker | [MySQL 8.4: Options and variables added, deprecated or removed since 8.0](https://dev.mysql.com/doc/refman/8.4/en/added-deprecated-removed.html), [PS 8.4: Breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html) |
| `disconnect-slave-event-count` | None listed | blocker | [MySQL 8.4: Options and variables added, deprecated or removed since 8.0](https://dev.mysql.com/doc/refman/8.4/en/added-deprecated-removed.html), [PS 8.4: Breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html) |
| `daemon_memcached*` | None listed | blocker | [PS 8.4: Compatibility and removed items](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html), [PS 8.4: Breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html) |
| `innodb_api_*` | None listed | low | [PS 8.4: Compatibility and removed items](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html), [PS 8.4: Breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html) |

## replication.legacy-counters

### Com_*_master and Com_*_slave status counters are removed in 8.4

- **Severity:** info | **Use:** plan | **Products:** PS, PXC | **Inputs:** none (manual review)
- **Replacement:** The Com_*_replica and Com_*_replication_source counters
- **Action:** Update monitoring that reads the old counter names.
- **Sources:** [PS 8.4: Compatibility and removed items](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html), [PS 8.4: Breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html)

## replication.legacy-syntax

### MASTER/SLAVE statements and FLUSH HOSTS are removed in 8.4, and a stored program that uses one stops the upgrade

- **Severity:** blocker | **Use:** finding | **Products:** PS, PXC | **Inputs:** `schema_ddl`
- **Replacement:** SOURCE/REPLICA statements
- **Action:** Replace the statements in stored procedures, functions and events on 8.0, before the upgrade. Run the MySQL Shell upgrade checker as well: its syntax check covers every stored program on the server, including any missing from the schema dump. Scripts, runbooks and automation are not MARMOT inputs: review them by hand. Do not rename the REPLICATION SLAVE privilege or slave_* system tables.
- **Sources:** [PS 8.4: Compatibility and removed items](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html), [PS 8.4: Breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html), [MySQL 8.4: What is new since 8.0](https://dev.mysql.com/doc/refman/8.4/en/mysql-nutshell.html) (upstream), [MySQL Shell 8.4: Upgrade Checker Utility (syntax check)](https://dev.mysql.com/doc/mysql-shell/8.4/en/mysql-shell-utilities-upgrade.html) (upstream)

### WAIT_UNTIL_SQL_THREAD_AFTER_GTIDS() is removed in 8.4

- **Severity:** high | **Use:** finding | **Products:** PS, PXC | **Inputs:** `schema_ddl`
- **Replacement:** WAIT_FOR_EXECUTED_GTID_SET()
- **Action:** Replace the call with WAIT_FOR_EXECUTED_GTID_SET() in stored programs. Scripts and automation are not MARMOT inputs: review them by hand.
- **Sources:** [PS 8.4: Compatibility and removed items](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html), [PS 8.4: Breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)

## schema.autoinc-float

### AUTO_INCREMENT is not permitted on FLOAT or DOUBLE in 8.4

- **Severity:** high | **Use:** finding | **Products:** PS, PXC | **Inputs:** `schema_ddl`
- **Replacement:** An integer column type
- **Action:** Convert these columns to an integer type before the upgrade.
- **Sources:** [PS 8.4: Breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)

## schema.fk-non-standard-key

### 8.4 rejects new foreign keys that reference non-unique or partial keys

- **Severity:** medium | **Use:** finding | **Products:** PS, PXC | **Inputs:** `schema_ddl`
- **Action:** Where the parent data is unique, add a UNIQUE key on the referenced columns, or point the foreign key at the parent's primary key. Choose with the application team. Otherwise set restrict_fk_on_non_standard_key=OFF on 8.4 for the sessions or the server that must recreate the foreign key. The variable is deprecated, and the statement still raises a deprecation warning.
- **Sources:** [MySQL 8.4: What is new since 8.0](https://dev.mysql.com/doc/refman/8.4/en/mysql-nutshell.html) (upstream), [MySQL 8.4: Server system variables (restrict_fk_on_non_standard_key)](https://dev.mysql.com/doc/refman/8.4/en/server-system-variables.html) (upstream), [PS 8.4: Breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html)

## schema.reserved-keywords

### New reserved words can break unquoted identifiers

- **Severity:** medium | **Use:** finding | **Products:** PS, PXC | **Inputs:** `schema_ddl`
- **Action:** Quote or rename the objects. mysqldump quotes names, so the risk is in application queries that use them unquoted. The four words listed are the examples Percona gives; the upstream manual has the full list.
- **Sources:** [PS 8.4: Breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html), [MySQL 8.4: Keywords and reserved words](https://dev.mysql.com/doc/refman/8.4/en/keywords.html) (upstream)

## schema.spatial-index

### Spatial indexes can be corrupted on 8.4.0 to 8.4.3

- **Severity:** high | **Use:** finding | **Products:** PS, PXC | **Target:** before 8.4.4 | **Inputs:** `schema_ddl`
- **Action:** Target 8.4.4 or later, where this is fixed. If the target must be 8.4.0 to 8.4.3, drop spatial indexes before the upgrade and re-create them after, then run CHECK TABLE ... EXTENDED.
- **Sources:** [PS 8.4: Breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)

## tooling.percona-toolkit

### Percona Toolkit slave tools are renamed, and pt-slave-delay does not support 8.4

- **Severity:** medium | **Use:** plan | **Products:** PS, PXC | **Inputs:** none (manual review)
- **Replacement:** pt-replica-find, pt-replica-restart, built-in delayed replication
- **Action:** Replace pt-slave-find and pt-slave-restart in scripts (old-name aliases remain for a transition period). Remove pt-slave-delay and use built-in delayed replication.
- **Sources:** [PS 8.4: Percona Toolkit updates](https://docs.percona.com/percona-server/8.4/percona-toolkit-8.4-updates.html), [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)

## tooling.proxysql

### ProxySQL before 2.6.2: --syncusers fails for caching_sha2_password users

- **Severity:** medium | **Use:** plan | **Products:** PXC | **Inputs:** none (manual review)
- **Replacement:** ProxySQL 2.6.2 or later
- **Action:** Use ProxySQL 2.6.2 or later with caching_sha2_password, or load mysql_native_password for the affected users.
- **Sources:** [PXC 8.4: Upgrade guide](https://docs.percona.com/percona-xtradb-cluster/8.4/upgrade-guide.html), [PS 8.4: Compatibility and removed items](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html)

## upgrade.slow-shutdown

### Stop 8.0 with a slow shutdown before the upgrade

- **Severity:** info | **Use:** plan | **Products:** PS, PXC | **Inputs:** none (manual review)
- **Action:** Set innodb_fast_shutdown=0 before stopping the 8.0 server, so InnoDB does a full purge and change buffer merge. To shorten that shutdown, flush dirty pages first while the server still serves traffic, by lowering innodb_max_dirty_pages_pct in steps.
- **Sources:** [PS 8.4: Upgrade strategies (in-place upgrade prerequisites)](https://docs.percona.com/percona-server/8.4/upgrade-strategies.html), [MySQL 8.4: InnoDB startup options and system variables](https://dev.mysql.com/doc/refman/8.4/en/innodb-parameters.html) (upstream)

## upstream.upgrade-checker

### Run the MySQL Shell upgrade checker with --config-path

- **Severity:** info | **Use:** plan | **Products:** PS, PXC | **Inputs:** `upgrade_checker_json`
- **Action:** Install percona-mysql-shell 8.4 and run util check-for-server-upgrade with --config-path. Without it, the checker does not check the configuration file.
- **Sources:** [PS 8.4: Upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html), [MySQL Shell 8.4: Upgrade Checker utility](https://dev.mysql.com/doc/mysql-shell/8.4/en/mysql-shell-utilities-upgrade.html) (upstream)

## version.minimum-source

### Upgrade to the latest PXC 8.0 release before upgrading to 8.4

- **Severity:** medium | **Use:** finding | **Products:** PXC | **Inputs:** `request`, `show_variables`
- **Action:** Upgrade every node to the latest 8.0 release first.
- **Sources:** [PXC 8.4: Upgrade guide](https://docs.percona.com/percona-xtradb-cluster/8.4/upgrade-guide.html)

## Watch list

Items that MARMOT does not check yet, or where the docs disagree. `unverified` means not confirmed in Percona docs or release notes.

### PXC strict mode pages describe the 8.4.11 behavior

- **Status:** verified 2026-12-19
- **Note:** As of 2026-12-19 the PXC 8.4 and 8.0 strict mode pages and the pxc_strict_mode variable pages still say ENFORCING turns on sql_require_primary_key. The PXC 8.4.13-13 release notes (2026-12-15) say this is reverted. MARMOT follows the release notes. No PXC 8.0 release notes mention the change, so whether any 8.0 release behaved this way is unverified.
- **Sources:** [PXC 8.4.13-13 release notes](https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.13-13.html), [PXC 8.4.11-11 release notes](https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.11-11.html), [PXC 8.0: wsrep system variables, pxc_strict_mode](https://docs.percona.com/percona-xtradb-cluster/8.0/wsrep-system-index.html)

### PXC-5390: relax the primary key check without lowering pxc_strict_mode

- **Status:** unverified
- **Note:** Not in any release notes as of 2026-12-19. The 8.4.13-13 revert removes the need for most users.
- **Sources:** [PXC 8.4.13-13 release notes](https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.13-13.html)

### PXB-3800 in the PXB 8.0 series

- **Status:** unverified
- **Note:** Fixed in PXB 8.4.0-8. No PXB 8.0 release notes mention a fix as of 2026-12-19. Percona docs do not say which 8.0 server versions write the redo record, so MARMOT does not warn about the pre-upgrade backup on this basis.
- **Sources:** [PXB 8.4.0-8 release notes](https://docs.percona.com/percona-xtrabackup/8.4/release-notes/8.4.0-8.html)

### SET_USER_ID not converted to SET_ANY_DEFINER and ALLOW_NONEXISTENT_DEFINER on PXC 8.0 to 8.4

- **Status:** unverified
- **Note:** Reported on the Percona forum with a workaround (grant both privileges). Not in Percona docs or release notes as of 2026-12-19, so MARMOT has no check for it yet.
- **Sources:** [Percona forum: PXC operator 1.20.0 custom user reconcile loops](https://forums.percona.com/t/pxc-operator-1-20-0-custom-user-reconcile-loops-forever-view-definer-error-4006-and-repeated-create-database-aborts-app-transactions/41363/5)

### Minimum PS 8.0 source version

- **Status:** unverified
- **Note:** The PS upgrade paths page gives an example from 8.0.37 but no stated minimum. Downgrade within an LTS is supported from 8.0.34. MARMOT has no PS minimum-source check until the docs state one (issue #2).
- **Sources:** [PS 8.4: MySQL upgrade paths](https://docs.percona.com/percona-server/8.4/mysql-upgrade-paths.html), [PXC 8.4: Upgrade guide](https://docs.percona.com/percona-xtradb-cluster/8.4/upgrade-guide.html)

### innodb_api_ variables are listed as removed, but 8.4.13-13 accepts them

- **Status:** unverified
- **Note:** Percona's compatibility page and the MySQL manual list the innodb_api_ variables as removed. On 2026-12-23, Percona Server 8.4.13-13 still listed them in SHOW GLOBAL VARIABLES, and mysqld --validate-config accepted them. MARMOT reports them as low instead of blocker. PXC was not tested.
- **Sources:** [PS 8.4: Compatibility and removed items](https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html), [MySQL 8.4: Options and variables added, deprecated or removed since 8.0](https://dev.mysql.com/doc/refman/8.4/en/added-deprecated-removed.html)
