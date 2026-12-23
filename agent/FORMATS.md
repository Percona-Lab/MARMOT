# MARMOT input and output formats

Version 0.1. Status: draft for review (issue #3).

This file defines what MARMOT accepts and what it returns. Every AI tool adapter (Claude, Codex, Copilot, Grok) passes the same request to the same MCP tools and gets the same report back, so this is the contract between the MCP server and everything else.

- Request schema: [schema/request.schema.json](schema/request.schema.json)
- Report schema: [schema/report.schema.json](schema/report.schema.json)
- Worked example: [examples/pxc-3-node/](examples/pxc-3-node/)

The request and report shape borrow ideas (facts plus constraints, rules as data) from [mysql-upgrade-advisor](https://github.com/mfrankmysql/mysql-upgrade-advisor). No code was copied.

## 1. Request

A request names the product and versions, and lists the input files.

| Field | Required | Notes |
|-------|----------|-------|
| `marmot_request_version` | Yes | `"0.1"` |
| `product` | Yes | `ps` (Percona Server for MySQL) or `pxc` (Percona XtraDB Cluster). PXB is not a server product: it is covered through `pxb_version` and the backup section of the report. |
| `source_version` | No | For example `8.0.36`. If missing, MARMOT reads it from `SHOW VARIABLES` (`version`) or `pt-mysql-summary`. If it still cannot tell, version checks go to `not_checked`. |
| `target_version` | No | `8.4` (the default, meaning the latest 8.4 release) or an exact `8.4.x`. Anything else is out of scope. |
| `pxb_version` | No | The installed XtraBackup version, for example `8.0.35-30`. |
| `topology` | No | `standalone`, `async_replication` or `pxc_cluster`, with an optional node count. |
| `inputs` | Yes | One or more input files. At least one must be `mycnf` or `show_variables`. |

### Input kinds

| Kind | What it is | How to collect it |
|------|-----------|-------------------|
| `mycnf` | The server configuration file, including every file it `!include`s. | Copy the file. On Debian and Ubuntu, the server configuration is in `/etc/mysql/mysql.conf.d/mysqld.cnf` ([PS 8.4 upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)). |
| `schema_ddl` | Table, routine, trigger and event definitions, no data. | `mysqldump --no-data --routines --triggers --events --databases <app databases>` |
| `show_variables` | Running global variables. | `mysql -NBe "SHOW GLOBAL VARIABLES"` (tab separated). The boxed table format is also accepted. |
| `show_global_status` | Global status counters. | `mysql -NBe "SHOW GLOBAL STATUS"` |
| `pt_summary` | Percona Toolkit host summary. | `pt-summary` output, as is. |
| `pt_mysql_summary` | Percona Toolkit MySQL summary. | `pt-mysql-summary` output, as is. |
| `upgrade_checker_json` | MySQL Shell Upgrade Checker report. MARMOT reads it; it never bundles or copies the checker. | `mysqlsh -- util check-for-server-upgrade <uri> --target-version=8.4.x --config-path=<my.cnf> --output-format=JSON` ([upstream MySQL](https://dev.mysql.com/doc/mysql-shell/8.4/en/mysql-shell-utilities-upgrade.html)) |

Each input entry gives `kind` and either `path` (a local file) or `content` (inline text).

### Partial input

MARMOT works with whatever it gets and never guesses. Every check declares which input kinds it needs. If a check's inputs are missing, the check does not run, and the report lists it under `not_checked` with the inputs that would enable it. A report with an empty `findings` list and a long `not_checked` list means "not enough input", not "safe to upgrade".

### Redaction

Inputs can hold secrets and identifying details. Before any input leaves the user's machine or appears in a report:

- Values of options with a name segment (split on `_` and `-`) equal to `password`, `passwd`, `passphrase`, `pwd`, `secret`, `credential`, `credentials`, `auth`, `token` or `key` are replaced with `<redacted>`. So `wsrep_sst_auth` and `ssl-key` are redacted, while `default_authentication_plugin` is not, because its value is the evidence for a finding.
- Values of options that name hosts (a segment equal to `host`, `hostname`, `address`, `whitelist` or `allowlist`) are replaced with `<redacted>` too.
- In SQL excerpts, every quoted string is replaced with `'<redacted>'`, because it can hold a password or a host. Comments are left out, and so is the `DEFINER` account.
- Comments are left out of my.cnf excerpts.
- IPv4 and IPv6 addresses, and hostnames with three or more labels, are replaced with placeholders such as `<ip-1>` and `<host-1>` anywhere in an excerpt.
- Reports never contain row data. `schema_ddl` must not contain top-level `INSERT` or `REPLACE` statements (row data); if it does, MARMOT rejects the input. `INSERT` inside procedures, functions, triggers and events is code, not data, and is accepted.

## 2. Report

The report is JSON. MARMOT also renders it as Markdown for people (see [section 3](#3-markdown-rendering)).

### Top level

| Field | Notes |
|-------|-------|
| `marmot_report_version` | `"0.1"` |
| `generated_at` | ISO 8601 timestamp. |
| `request` | Echo of product, versions and the input kinds received (not their content). |
| `overall_risk` | The highest severity among `findings`, or `none_found`. |
| `findings` | The risks found. See below. |
| `not_checked` | Checks that did not run, and why. |
| `upgrade_plan` | Ordered steps. |
| `rollback` | Ordered steps. |
| `backup` | Required PXB series and the backup steps. |

### Findings

Each finding is one problem in the user's input.

| Field | Notes |
|-------|-------|
| `id` | `F1`, `F2` and so on, in report order. |
| `check_id` | Stable check name, for example `config.removed-variable`. |
| `category` | `config`, `auth`, `replication`, `cluster`, `schema`, `backup`, `version` or `tooling`. |
| `severity` | See the table below. |
| `title` | One line. |
| `evidence` | Where in the input the problem is: input kind, location (line or object name) and a redacted excerpt. |
| `impact` | What happens if nothing changes. |
| `action` | What to do. |
| `citations` | **At least one.** Each has `url`, `title`, `source` (`percona` or `upstream`), `verified_on` and an optional `section`. |

**No citation, no finding.** A check that cannot cite a source for its claim does not emit a finding. Items marked `unverified` in `knowledge/` never appear in a report.

### Severity

| Severity | Meaning |
|----------|---------|
| `blocker` | The upgrade fails, or the server cannot start on 8.4, or going back needs a restore. |
| `high` | The server starts, but applications, replication, the cluster or backups break. |
| `medium` | Behavior changes, or a step is required that needs review before the upgrade. |
| `low` | Deprecations to plan for, with no effect on this upgrade. |
| `info` | Context only. No action needed. |

### Not checked

Each entry has `check_id`, `reason`, `needs` (the input kinds that would let it run, possibly empty) and optional `citations` when the reason states a fact.

### Plan, rollback and backup steps

`upgrade_plan`, `rollback` and `backup.steps` share one step shape:

| Field | Notes |
|-------|-------|
| `order` | 1, 2, 3 and so on. |
| `phase` | `pre`, `upgrade`, `post` or `rollback`. |
| `title` | One line. |
| `detail` | What to do and why. |
| `commands` | Optional. Each has `type` (`shell` or `sql`) and `text`. |
| `citations` | **At least one.** Commands carry the same citation rule as findings. |
| `related_findings` | Optional finding IDs this step resolves. |

## 3. Markdown rendering

The Markdown report has these sections, in order:

1. Summary: product, source and target versions, overall risk, counts per severity, and the inputs received.
2. Findings, sorted by severity, then by `id`. Each shows severity, title, evidence, impact, action and its sources as links.
3. Not checked, with the inputs that would enable each check.
4. Upgrade plan.
5. Backup.
6. Rollback.
7. Sources: every cited URL, once.

Upstream sources are labeled "(upstream MySQL)" next to the link.

## 4. Versioning

Both schemas carry a version field. Additive changes (new optional fields, new check IDs) keep the major version. Removing or renaming a field bumps it, and the change is recorded in [DECISIONS.md](../DECISIONS.md).
