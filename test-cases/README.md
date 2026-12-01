# test-cases/

**Purpose:** Synthetic configs and summary outputs (`my.cnf`, schema DDL, `SHOW VARIABLES`, `SHOW GLOBAL STATUS`, `pt-summary`, `pt-mysql-summary`) that MARMOT is tested against, each paired with the risks it should find.

**Owner:** Unassigned. Until an owner is confirmed, changes are reviewed by the default owner in CODEOWNERS.

## Rules

- **Synthetic or fully anonymized samples only.** No customer data, customer names, ticket contents, hostnames, IP addresses or Percona confidential data.
- Use placeholder values such as `db1.example.com`, `192.0.2.10` (documentation range) and `app_user`.
- If a sample started from a real system, it must be rewritten until nothing traces back to it. When in doubt, write it from scratch.

## Planned layout

One folder per case, for example `test-cases/01-removed-variables/`, holding the input files and an `expected.md` listing the risks MARMOT should report, each with its source URL.
