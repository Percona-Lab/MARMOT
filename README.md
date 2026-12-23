# MARMOT

**MySQL Alerts for Risks, Migration Obstacles & Traps**

> Status: proof of concept, not an official Percona product.

MARMOT is an AI agent, built as an MCP server that works with any MCP-capable AI tool (with ready-made setup for Claude, OpenAI Codex, GitHub Copilot and xAI Grok), that helps DBAs upgrade Percona Server for MySQL (PS), Percona XtraDB Cluster (PXC) and Percona XtraBackup (PXB) from 8.0 to 8.4. You give it what you already have: `my.cnf`, schema DDL, `SHOW VARIABLES` and `SHOW GLOBAL STATUS` output, and `pt-summary` or `pt-mysql-summary` output. It gives back a risk report (removed or renamed variables, authentication plugin changes, replication and PXC gotchas, minimum safe source version), an ordered upgrade plan, rollback steps and the PXB backup commands to run first. Every claim in that output is grounded in Percona documentation through the [percona-dk](https://github.com/Percona-Lab/percona-dk) MCP server and cites its source. Where Percona docs defer to the upstream MySQL manual, MARMOT cites that instead and labels it as upstream. If MARMOT cannot cite it, MARMOT does not say it.

## Why

The 8.0 to 8.4 upgrade is not a simple version bump. Options removed in 8.4 that are still in `my.cnf` can stop the first 8.4 start after the data dictionary has already been upgraded, at which point going back means restoring a backup ([PS 8.4 upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)). MARMOT finds those traps before the upgrade, not during it.

## Scope

- Products: PS, PXC and PXB.
- Path: 8.0 to 8.4 only. 9.x is out of scope for now.

## Repository layout

| Path | Purpose |
|------|---------|
| [AGENTS.md](AGENTS.md) | Shared context for every contributor and every AI tool. Read it first. |
| [DECISIONS.md](DECISIONS.md) | Append-only, dated decision log. |
| [knowledge/](knowledge/) | Breaking changes, gotchas and doc links. |
| [packaging/](packaging/) | Repos, package names, supported version paths, minimum source versions. |
| [agent/](agent/) | Check engine, MCP server and setup steps for Claude, Codex, Copilot and Grok. Per-tool adapters and a shared skill are planned. |
| [test-cases/](test-cases/) | Synthetic configs and summary outputs to test against. |
| [demo/](demo/) | Judge setup instructions and the demo video script. |

## Contributing

Read [AGENTS.md](AGENTS.md) before opening a PR. This repository is public: never commit customer data, customer names, ticket contents, hostnames or Percona confidential data.

## Background

MARMOT is an entry in Percona's internal Build with AI Competition (November 2026 to February 2027), New Projects category.

## License

[Apache License 2.0](LICENSE)
