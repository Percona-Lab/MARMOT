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
