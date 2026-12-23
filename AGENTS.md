# AGENTS.md

This file is the shared context for MARMOT. Every person and every AI tool working in this repository reads it first. It is the source of truth. If something here is wrong or missing, fix it in a PR.

## Data rules

**This repository is public. Write every commit, issue and PR for a public audience. These rules have no exceptions.**

- **No customer data, customer names, ticket contents, hostnames or Percona confidential data, ever.**
- **`test-cases/` holds synthetic or fully anonymized samples only.**
- **Only use company-approved AI tools and vendors.**

If you are unsure whether something is safe to commit, it is not. Ask first.

## Goal

Help DBAs upgrade Percona Server for MySQL (PS), Percona XtraDB Cluster (PXC) and Percona XtraBackup (PXB) from 8.0 to 8.4 safely, by turning the files they already have into a cited risk report and an ordered upgrade plan.

**Inputs**

- `my.cnf`
- Schema DDL
- `SHOW VARIABLES` and `SHOW GLOBAL STATUS` output
- `pt-summary` and `pt-mysql-summary` output

**Outputs**

- Risk report: removed or renamed variables, authentication plugin changes, replication and PXC gotchas, minimum safe source version.
- Ordered upgrade plan.
- Rollback steps.
- PXB backup commands.

**Grounding rule**

Every claim MARMOT makes must be grounded in Percona documentation through the percona-dk MCP server (`search_percona_docs`) and must cite its source URL. No uncited facts, in agent output or in this repository's `knowledge/` and `packaging/` folders. If percona-dk does not support a claim, the claim is marked unverified or left out.

Exception: where a Percona doc defers to the upstream MySQL documentation, MARMOT may cite the MySQL doc instead, labeled as upstream. Percona docs always take precedence when they say something different.

## Reusing other projects

Reuse is encouraged when the license allows it. Any reused code keeps its license header and is credited in a NOTICE file.

| Project | License | How to reuse |
|---------|---------|--------------|
| MySQL Shell Upgrade Checker | GPLv2 | Run it as an external tool and read its JSON report. Never copy its code into this repository. |
| [mysql-upgrade-advisor](https://github.com/mfrankmysql/mysql-upgrade-advisor) | UPL-1.0 | Code and rule data can be reused. Its data model (version paths, methods, recipes, offline facts) is a template for `packaging/` and the agent input format. |
| [aws-samples/sample-rds-mysql-upgrade-assistant](https://github.com/aws-samples/sample-rds-mysql-upgrade-assistant) | Apache-2.0 | Code can be reused. The read-only precheck SQL and the remediation playbook are the useful parts. The orchestration scripts are RDS-only. |
| huaweicloud-samples/enterprise-rds-mysql-upgrade-assistant | None | Do not copy. No license means all rights reserved. |

Check with Percona's open source licensing contact before third-party code is merged.

## Scope

- In scope: PS, PXC and PXB, 8.0 to 8.4 only.
- Out of scope for now: 9.x, other upgrade paths (for example 5.7 to 8.0), and other products.

Scope changes are recorded in [DECISIONS.md](DECISIONS.md).

## Supported AI tools

MARMOT is not tied to one AI vendor. The MCP server is the product. Setup for each AI tool is in [agent/README.md](agent/README.md#connect-an-ai-tool). Per-tool adapters in `agent/adapters/` and the shared skill are planned, not built yet (issue #2).

| Tool | How it connects to MARMOT | Reads this repo's instructions from |
|------|---------------------------|-------------------------------------|
| Claude (Claude Code, Claude Desktop) | `claude mcp add`, or `mcpServers` in `claude_desktop_config.json`. Planned: a plugin that bundles this with the MARMOT skill | CLAUDE.md (points here) |
| OpenAI Codex | `codex mcp add`, or `[mcp_servers]` in `.codex/config.toml` | AGENTS.md |
| GitHub Copilot | `.vscode/mcp.json` in agent mode, or repository MCP config for the coding agent | AGENTS.md |
| xAI Grok | `grok mcp add --transport http` in the Grok CLI, or remote MCP tools in the xAI API | To be confirmed |

Design rules:

- All MARMOT logic lives in the MCP server. Adapters only contain setup and configuration.
- Expose MCP tools only. Copilot's coding agent supports MCP tools but not MCP prompts or resources.
- Support both stdio (local) and Streamable HTTP (remote) transports. The xAI API connects to remote MCP servers from xAI's side, so Grok through the API needs a reachable HTTPS endpoint. That endpoint can also serve the competition's hosted-URL option.
- Write the MARMOT skill once as a `SKILL.md`. Claude and Codex both load skills in this format.
- Adapters never add facts. The grounding rule applies the same way in every tool.
- Each tool must be company-approved before anyone uses it with MARMOT (see Data rules).

## Folder ownership

Each folder has one owner. CODEOWNERS currently routes everything to the default owner until folder owners are confirmed.

| Folder | Purpose | Owner |
|--------|---------|-------|
| `/` (root files) | README, AGENTS.md, DECISIONS.md, CODEOWNERS, repo config | @thefactremains |
| `knowledge/` | Breaking changes, gotchas, doc links | Unassigned (intended: docs) |
| `packaging/` | Repos, package names, supported version paths, minimum source versions | Unassigned (intended: build/release) |
| `agent/` | MCP server, per-tool adapters, skill, percona-dk grounding | @thefactremains |
| `test-cases/` | Synthetic configs and summary outputs to test against | Unassigned (default owner reviews) |
| `demo/` | Judge setup instructions, demo video script | Unassigned (default owner reviews) |
| `chaos/` | Source and build script for the MARMOT page on CHAOS Pages, for Perconian testers | @thefactremains |

## How to work

- Each folder has one owner. Edits to someone else's folder go through a PR they review.
- Anything one person's AI session learns that others need goes into AGENTS.md or DECISIONS.md, not chat.
- Tasks live in GitHub Issues, one assignee each.
- Write in US English. No em dashes; use commas, colons or separate sentences.
- Cite or omit: every fact in `knowledge/` and `packaging/` carries a source URL and a verification status.

## Competition submission requirements

MARMOT is an entry in Percona's internal Build with AI Competition (November 2026 to February 2027), New Projects category. The submission needs:

- A demo video of 5 minutes or less showing it working.
- A functional demo: a hosted URL, or complete setup and run instructions judges can follow themselves.
- A description of the problem it solves, and the models and AI services used and how.
- Submissions are visible to all of Percona.

Details and progress live in [demo/README.md](demo/README.md).

## Seed knowledge

Starting sources, verified with percona-dk on 2026-12-01. Notes and status for each are in [knowledge/sources.md](knowledge/sources.md).

- [PS 8.4 breaking and incompatible changes](https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html)
- [PS upgrade overview, 8.0 to 8.4](https://docs.percona.com/percona-server/8.4/upgrade.html)
- [PS 8.4 upgrade checklist](https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html)
- [PXC 8.4 upgrade guide](https://docs.percona.com/percona-xtradb-cluster/8.4/upgrade-guide.html)

Items that are not verified yet are on the [watch list](knowledge/breaking-changes.md#watch-list). How the first gotchas were resolved is in [knowledge/sources.md](knowledge/sources.md).
