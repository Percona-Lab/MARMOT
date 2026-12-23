# Decisions

Append-only log. Add new entries at the bottom. Never edit or delete a past entry; if a decision changes, add a new entry that supersedes it and link back.

Format: `## YYYY-MM-DD: short title`, then the decision and the reason.

## 2026-12-01: Name is MARMOT

MARMOT stands for MySQL Alerts for Risks, Migration Obstacles & Traps.

## 2026-12-01: Scope is 8.0 to 8.4 only

MARMOT covers Percona Server for MySQL, Percona XtraDB Cluster and Percona XtraBackup upgrades from 8.0 to 8.4. 9.x is out of scope for now.

## 2026-12-01: Public repository under Percona-Lab

The project lives at Percona-Lab/MARMOT as a public repository, licensed Apache-2.0. Because it is public, the data rules in AGENTS.md apply to every commit.

## 2026-12-01: percona-dk is the grounding source

Every claim MARMOT makes is grounded in Percona documentation through the percona-dk MCP server (`search_percona_docs`) and cites its source. No uncited facts.

## 2026-12-01: The repository is the shared context space

AGENTS.md and this file are the shared memory for people and AI tools. There is no separate memory tool. Anything one session learns that others need is written here or in AGENTS.md, not left in chat.

## 2026-12-01: Upstream MySQL docs may be cited where Percona docs defer to them

Refines "percona-dk is the grounding source". Percona docs, retrieved through percona-dk, stay the primary source. Where a Percona doc defers to the upstream MySQL documentation (for example, the [PS 8.4 breaking changes page](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html) points readers to the MySQL 8.4 Reference Manual), MARMOT may cite the MySQL doc instead, labeled as upstream. Every claim still needs a citation.

Reason: this lets MARMOT reuse generic MySQL checks from the MySQL Shell Upgrade Checker (run as an external tool, not copied, because it is GPLv2), mysql-upgrade-advisor (UPL-1.0) and aws-samples/sample-rds-mysql-upgrade-assistant (Apache-2.0), all of which cite upstream docs. Any reused code keeps its license header and is credited in a NOTICE file. Check with Percona's open source licensing contact before third-party code is merged.

## 2026-12-01: Repository is private until team review

Supersedes the visibility part of "Public repository under Percona-Lab". The repository was made private so others can review it before it goes public. The plan is still to make it public after review, so the data rules in AGENTS.md apply to every commit as if it were public.

## 2026-12-01: Tool-agnostic: MCP server first, one adapter per AI tool

Replaces the original plan of a Claude plugin backed by an MCP server. MARMOT must work with Claude, OpenAI Codex, GitHub Copilot and xAI Grok. The MCP server is the product, and each tool gets a thin setup adapter in `agent/adapters/`. Design rules are in "Supported AI tools" in AGENTS.md.

Reason: all four tools can connect to MCP servers, and Codex and Copilot already read AGENTS.md, so the shared context works across tools without extra files.

Open items:

- Confirm each vendor (Anthropic, OpenAI, GitHub, xAI) is company-approved for this use.
- Confirm percona-dk can be reached over HTTP, which Grok's remote MCP tools in the xAI API need.
- Confirm whether the Grok CLI reads AGENTS.md.

## 2026-12-19: Input and report formats, version 0.1

Defined in agent/FORMATS.md, with JSON schemas in agent/schema/ (issue #3). Key choices:

- Requests cover `ps` or `pxc`. PXB is handled through `pxb_version` and a backup section, not as a product of its own.
- A request needs at least a `my.cnf` or `SHOW VARIABLES`. Everything else is optional.
- Missing input never leads to a guess. Checks that cannot run are listed under `not_checked` with the inputs they need.
- No citation, no finding: every finding and every plan, rollback and backup step carries at least one citation. Items marked unverified in knowledge/ never appear in a report.
- Five severities: blocker, high, medium, low, info.
- Secrets, hostnames and IP addresses are redacted before inputs leave the user's machine or appear in a report.
- The MySQL Shell Upgrade Checker's JSON report is an optional input, so MARMOT does not repeat generic MySQL checks.

## 2026-12-19: Test case expectations are machine-checkable

Each case in test-cases/ has an `expected.json` (schema in test-cases/expected.schema.json) next to a human `expected.md`. Key choices (issue #5):

- A case lists expected findings, findings that must not appear, and checks that must be reported as not checked.
- A case only judges the checks in its `checks_in_scope`, so cases keep passing as new checks are added to the engine.
- A finding passes if it cites any one of the listed sources, so the engine can choose the most specific page.
- Evidence carries the expected text at each line, so a case fails loudly if an input file changes under it.

## 2026-12-19: Check engine MVP: standard library only, citations from knowledge/

The first engine and MCP server are in agent/marmot/ (issue #4). Key choices:

- **No dependencies.** The engine and the MCP server (JSON-RPC 2.0 over stdio) use the Python standard library only, including a small validator for MARMOT's own JSON schemas. Nothing to download or get approved, and every AI tool starts it the same way: `python3 agent/run_mcp.py`. The official MCP Python SDK can replace the hand-written transport later if HTTP or other MCP features need it.
- **Citations come from knowledge/breaking-changes.json**, whose sources are verified with percona-dk and dated. The engine does not call percona-dk at run time. The AI tool connects percona-dk next to MARMOT for follow-up questions.
- **Checks are added one at a time.** A check that is not implemented is listed under `not_checked` with the inputs it would need. Only `config.removed-variable` runs today. `python3 -m marmot cases` judges implemented checks only.
- **Redaction matches whole name segments.** Matching any name that contains `auth` would have hidden `default_authentication_plugin`, the evidence for two checks. agent/FORMATS.md is updated to match.

## 2026-12-19: MCP server follows the CAIRN starter pattern

Supersedes the "No dependencies" point of the check engine entry above, for the server layer only.

- agent/mcp_server.py uses FastMCP from the official MCP Python SDK and runs with `uv run --directory agent mcp_server.py`, the pattern [CAIRN](https://github.com/Percona-Lab/CAIRN) scaffolds for Percona MCP servers. It replaces the hand-written stdio server.
- Why: it is the house pattern, it gives Streamable HTTP (needed for Grok), and it leads to `.mcpb` packaging for Claude Desktop (issue #2).
- `mcp` is pinned to `>=1.2,<2`. In mcp 2.x, FastMCP was renamed MCPServer and the old import fails on purpose; CAIRN's templates target 1.x. Moving to 2.x is a separate change.
- The engine in agent/marmot/ stays standard library only, so it runs and is tested without the SDK.
- CAIRN's credential rules (DOTENV_PATH, `.env` with mode 0600) do not apply: MARMOT has no credentials. If a check ever needs one, those rules apply.

## 2026-12-19: HTTPS mode for remote MCP clients

- `mcp_server.py --https` serves Streamable HTTP over TLS (uvicorn), for clients that only connect to remote servers, such as Grok. Plain `--http` stays localhost only.
- Off localhost the server needs a bearer token, TLS and `--public-name` (Host header allowlist against DNS rebinding), or it does not start.
- The token follows CAIRN's credential rules: it lives only in a mode 600 `.env` file found through `DOTENV_PATH` (default `agent/.env`), is created by `--new-token` without being printed, and is never taken from the command line. The file is read with a few lines of standard library code, not python-dotenv, to avoid another dependency.
- Remote callers may send inputs only as `content`; `path` inputs are refused, so the network cannot read server files.
- Not decided: where a shared instance runs, its DNS name and certificate, and who may reach it. Customer-derived inputs sent to a shared instance must stay inside Percona systems.

## 2026-12-19: Checks for auth, changed defaults, replication syntax and PXC primary keys

- Seven checks now run. The new ones cover `auth.native-password-disabled`, `config.new-defaults`, `config.old-default-override`, `replication.legacy-syntax`, `cluster.strict-mode-primary-key` and `cluster.pk-ddl-blocked`. Impact and action wording that is not in the knowledge file follows the cited Percona pages (8.4 breaking changes, defaults and tuning, PXC 8.4.11-11 and 8.4.13-13 release notes), read with percona-dk on 2026-12-19.
- `config.new-defaults` is one grouped finding, as the knowledge file asks, so a report does not list eleven medium findings for one decision.
- `pxc_strict_mode` comes from my.cnf first, because the upgrade restarts the server and my.cnf decides the mode afterwards. SHOW VARIABLES is used only without my.cnf. With neither, MARMOT assumes the documented default ENFORCING and says so in the finding.
- `replication.legacy-syntax` reads stored programs only. A top-level `CHANGE MASTER TO` written by an older mysqldump is part of the dump, not of the server being upgraded.
- Fix from PR #10: `schema_ddl` was rejected when any `insert into` appeared, which refused normal dumps with routines, triggers or events. Only top-level `INSERT` and `REPLACE` statements are rejected now.
- New test case 07 covers replication syntax in mysqldump format. Every new rule was checked by mutation: breaking it on purpose fails a case or a unit test.

## 2026-12-19: Keyring, plugin and version checks; CI

- `config.keyring-plugin`, `config.plugin-to-component` and `version.minimum-source` now run, for ten checks in all. Impact text follows the Percona page "Upgrade from plugins to components" (read with percona-dk on 2026-12-19): without the keyring_file plugin, an 8.4 server with encrypted tables fails its first start, and this cannot be fixed on the 8.4 side.
- Entries marked `use: plan` in the knowledge file become upgrade plan steps, not findings. (The audit_log entry was removed later the same day; see below.)
- Plugin options are matched with the `loose-` prefix too. Unlike removed options, where `loose-` makes the server ignore an unknown name, a loose keyring option still shows the plugin is in use.
- Citations to PXC-only pages are left out of Percona Server reports when another source remains.
- `python3 -m marmot cases` now fails when an expected `contains` text is no longer at its stated line, as test-cases/README.md asks.
- CI: GitHub Actions on every pull request, any base branch, so stacked PRs are tested. It uses only GitHub's own actions (`actions/checkout`, `actions/setup-python`) and installs uv from PyPI at the version that made `uv.lock`.

## 2026-12-19: First test on a real server, and two fixes

A throwaway VM ran Percona Server 8.0.46-37 with synthetic planted problems, then upgraded to 8.4.13-13. MySQL Shell 26.10's upgrade checker ran as a second opinion.

- Confirmed: removed options abort the first 8.4 start after the data dictionary and system tables are upgraded, and 8.0 then refuses the data directory ("Cannot downgrade from 80413 to 80046"). Restoring a cold copy worked. Accounts using mysql_native_password fail with "Plugin 'mysql_native_password' is not loaded". The data_masking plugin fails to load without stopping the server. The changed defaults matched.
- Fixed: a stored procedure or event with a removed MASTER/SLAVE statement makes the data dictionary upgrade abort ("Error in parsing Routine/Event ... during upgrade"). The failed upgrade was rolled back and 8.0 started again. These statements are now a blocker, citing the Percona pages plus the MySQL Shell upgrade checker's `syntax` check, which parses routines, triggers and events with the 8.4 grammar. The impact text says which part comes from MARMOT's own test, because no Percona page states it. WAIT_UNTIL_SQL_THREAD_AFTER_GTIDS() stays high: 8.4 still parses the call (as an unknown function), so the upgrade completes and the call fails when it runs. The knowledge entry is split in two for this.
- Fixed: the "included files not provided" note appeared even when those files were passed. See agent/README.md, Known gaps, for the matching rule.
- Not changed yet: MARMOT infers native-password accounts from the server default, while the checker names each account. The checker also lists about 13 more changed defaults than the Percona defaults page that MARMOT follows.

## 2026-12-19: A CHAOS page for Perconian testers

MARMOT has a page on CHAOS Pages (chaos.percona.com/pages/marmot), shared with all signed-in Perconians, to recruit testers. It is also a Build with AI Competition entry. The page follows the PIKA page's layout and the Percona brand design system. The download is built into the page (`git archive` of HEAD, with its SHA-256), so testers don't need access to this private repo. `chaos/build.py` builds it. The brand fonts and the shared G.O.A.T. script are passed in as arguments and are not stored here, because this repo will be public.

## 2026-12-19: No audit plugin advice; five more removed options

- No advice on the `audit_log` and `audit_log_filter` plugins for now, so MARMOT no longer plans a move to `component_audit_log_filter`. Revisit later.
- Five more removed options are blockers: `relay_log_info_repository`, `relay_log_info_file`, `master_info_file`, `slave_rows_search_algorithms` and `show_old_temporals`. Percona's 8.4 pages don't list them, and Percona's breaking-changes page sends readers to the MySQL 8.4 manual for the rest, so they cite the upstream "What is new in MySQL 8.4" page. On the test VM, Percona Server 8.4.13-13 refused each one with `unknown variable`, the same error as `expire_logs_days`.

## 2026-12-20: Repository is public

Supersedes "Repository is private until team review". The repository was made public before the team review, so testers, reviewers and possible teammates can read the code and send pull requests from forks without being added as collaborators. The competition also asks entrants to assume their code will be open source.

## 2026-12-23: Foreign keys on non-unique keys; slow shutdown in every plan

From reviewer feedback:

- New check `schema.fk-non-standard-key` (medium). 8.4 sets `restrict_fk_on_non_standard_key=ON` by default and rejects a new foreign key that references a non-unique or partial key. The MySQL manual says an upgrade keeps existing ones and logs a warning; MARMOT has not tested that. Percona's 8.4 docs do not cover the variable, so the entry cites the MySQL 8.4 manual, plus the Percona breaking-changes page that refers readers to it. On the test VM, Percona Server 8.4.13-13 rejected such a foreign key with error 6125 and failed to reload a mysqldump of the table, while `ALTER TABLE ADD COLUMN` and a rebuild of an existing table still worked. Foreign keys to tables outside the schema dump go to not_checked.
- The PXC 8.4 upgrade guide's mixed-version example says the opposite (8.4 accepts such keys, 8.0 rejects them). The MySQL manual says 8.4 is the one that rejects them, and the test confirmed that for 8.4. The 8.0 side was not tested. So `cluster.mixed-versions` now states it that way and notes the difference.
- Every upgrade plan now has a step to flush dirty pages and stop 8.0 with `innodb_fast_shutdown=0`. Percona's upgrade strategies page lists the slow shutdown as an in-place upgrade prerequisite. Lowering `innodb_max_dirty_pages_pct` in steps beforehand moves the flushing out of the downtime window.
- A unit test now checks the knowledge file against its schema. Six entries, five of them already published, had no Percona source, which the schema requires. They now also cite the Percona breaking-changes page.

## 2026-12-23: Project scan, and the fixes

A scan of the whole project found bugs that the tests had missed. Each fix has a test in `agent/tests/test_regressions.py`. Server behavior was checked on Percona Server 8.4.13-13 on the test VM. The new blockers were not tested in a real upgrade from 8.0.

- Security: a password in `CHANGE MASTER TO ... MASTER_PASSWORD='...'` inside a stored program appeared in the report. SQL excerpts now hide every quoted string, comment and `DEFINER` account. Hiding only known secret names would miss the next one. my.cnf excerpts no longer include comments, and IPv6 addresses are hidden.
- Seven more removed options are blockers: `ssl`, `skip-host-cache`, `innodb`, `no-dd-upgrade`, `old-style-user-limits`, `abort-slave-event-count` and `disconnect-slave-event-count`. So are the `skip-`, `disable-` and `enable-` forms of every removed option, except `skip-new`, which 8.4.13-13 accepts. Percona's pages do not list the seven, so they cite the MySQL manual and the Percona page that refers to it.
- More removed statements are blockers in stored programs: `RESET SLAVE`, `SHOW SLAVE HOSTS`, `SHOW MASTER LOGS`, `PURGE MASTER LOGS`, `FLUSH HOSTS`, and the `MASTER_` options of `CHANGE REPLICATION SOURCE TO` and `START REPLICA`. All are in the MySQL manual, and 8.4.13-13 rejects each one with a syntax error.
- `innodb_api_` options are now low, not blocker. Percona's docs and the MySQL manual list them as removed, but 8.4.13-13 still accepts them. The difference is on the watch list.
- The schema reader now recognizes strings and comments before it looks for delimiters and keywords. It used to work line by line, which hid tables, missed statements split over lines and flagged statements inside comments. A `#` in my.cnf starts a comment anywhere outside quotes, as it does for the server.
- Input files may be UTF-8, UTF-16 with a byte order mark, or Latin-1.
- The worked example in `agent/examples/` is now generated, and a test fails when it is out of date.
