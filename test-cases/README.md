# test-cases/

**Purpose:** Synthetic configs and summary outputs (`my.cnf`, schema DDL, `SHOW VARIABLES`, `SHOW GLOBAL STATUS`, `pt-summary`, `pt-mysql-summary`) that MARMOT is tested against, each paired with the risks it should find.

**Owner:** Unassigned. Until an owner is confirmed, changes are reviewed by the default owner in CODEOWNERS.

## Rules

- **Synthetic or fully anonymized samples only.** No customer data, customer names, ticket contents, hostnames, IP addresses or Percona confidential data.
- Use placeholder values such as `db1.example.com`, `192.0.2.10` (documentation range) and `app_user`.
- If a sample started from a real system, it must be rewritten until nothing traces back to it. When in doubt, write it from scratch.
- Every expected finding names at least one source URL, verified with percona-dk. Unverified items in `knowledge/` are never expected findings.

## Cases

| Case | Product | Inputs | What it tests |
|------|---------|--------|---------------|
| [01-ps-removed-variables](01-ps-removed-variables/) | PS | my.cnf | Five removed options, including a dashed spelling. A commented-out option, `log-bin` and a `[client]` group must not be flagged. |
| [02-ps-auth-and-defaults](02-ps-auth-and-defaults/) | PS | my.cnf, SHOW VARIABLES | `mysql_native_password` accounts, InnoDB defaults that change in 8.4, and an override that pins an old default. A variable set in my.cnf must not be reported as a default change. |
| [03-ps-async-replica](03-ps-async-replica/) | PS | my.cnf | Replication options removed in 8.4 on a replica. Current replica option names must not be flagged. Legacy replication statements in scripts are listed as not checked. |
| [04-pxc-primary-keys](04-pxc-primary-keys/) | PXC | my.cnf, schema DDL | Tables without a primary key under the default strict mode, target 8.4 (latest): low findings, and the 8.4.11 DDL block must not fire. A table with only a unique key still counts as having no primary key. |
| [05-pxc-partial-input](05-pxc-partial-input/) | PXC | SHOW VARIABLES only | No source version in the request, so MARMOT reads it from SHOW VARIABLES. Removed variables listed by SHOW VARIABLES must not be reported as config problems. Most checks are listed as not checked. |
| [06-pxc-target-8411](06-pxc-target-8411/) | PXC | my.cnf, schema DDL | Case 04 with the target pinned to 8.4.11, where strict mode also blocks CREATE and ALTER of those tables: high findings. |
| [07-ps-legacy-replication-syntax](07-ps-legacy-replication-syntax/) | PS | my.cnf, schema DDL | Stored programs that still use MASTER/SLAVE statements (blocker) and WAIT_UNTIL_SQL_THREAD_AFTER_GTIDS() (high), in mysqldump format. Comments, strings, current syntax and the REPLICATION SLAVE privilege must not be flagged, and INSERT statements inside programs must not get the file rejected. |
| [08-ps-keyring-and-plugins](08-ps-keyring-and-plugins/) | PS | my.cnf, schema DDL | keyring_file with an encrypted table (blocker), data_masking (medium), and audit_log, which must not be mentioned (no advice for now). A commented-out keyring_vault line and an unencrypted table must not be flagged. |

The worked example in [agent/examples/pxc-3-node/](../agent/examples/pxc-3-node/) is a full report and can serve as one more case.

## Case layout

```
NN-short-name/
  request.json    request, matching agent/schema/request.schema.json
  <input files>   my.cnf, schema.sql, show_variables.tsv, ...
  expected.json   machine-checkable expectations, matching expected.schema.json
  expected.md     the same expectations for people, with sources
```

`show_variables.tsv` uses the output of `mysql -NBe "SHOW GLOBAL VARIABLES"`: one variable per line, name and value separated by a tab. Real output lists hundreds of variables; these samples keep only the ones each case needs.

## How expected.json is checked

A MARMOT report passes a case when all of the following hold:

1. **Findings.** For every entry in `findings`, the report has a finding with the same `check_id` and `severity`, whose evidence includes each listed `input` and `location`, and which cites at least one URL from `cite_one_of`.
2. **Nothing extra.** For every check in `checks_in_scope`, the report has no findings beyond those listed. Checks outside `checks_in_scope` are not judged, so a case keeps working as new checks are added.
3. **Negatives.** No finding with a `check_id` from `must_not_find` points at that entry's `input` and `location`.
4. **Not checked.** Every check in `not_checked` appears in the report's `not_checked` list.
5. **Overall risk.** If `overall_risk_at_least` is given, the report's `overall_risk` is that severity or higher.

`contains` in evidence and negatives is the text found at that location. It keeps the expectations honest when an input file changes: a test harness should fail the case if the text is no longer there.

## Parsing rules the cases rely on

- **Dashes and underscores** in option names are interchangeable in most cases, so `expire-logs-days` and `expire_logs_days` are the same option. The exception the manual gives is `log-bin` and `log_bin`, which are different options. ([upstream MySQL: command-line options](https://dev.mysql.com/doc/refman/8.0/en/command-line-options.html), [upstream MySQL: option files](https://dev.mysql.com/doc/refman/8.4/en/option-files.html))
- Lines starting with `#` or `;` in an option file are comments.
- Options under `[client]` and other client groups are not server options.
