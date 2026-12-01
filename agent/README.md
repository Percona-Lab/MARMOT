# agent/

**Purpose:** The MARMOT agent itself: the Claude plugin, the MCP server, prompts, and the percona-dk grounding layer that ties every claim to a cited Percona doc.

**Owner:** @thefactremains

## Status

No code yet. This folder is a placeholder until the input and output formats are defined (tracked in a GitHub Issue).

## Design constraints

- Every claim in agent output is grounded through percona-dk (`search_percona_docs`) and cites its source URL. No uncited facts. Where Percona docs defer to the upstream MySQL manual, the agent may cite that, labeled as upstream.
- Generic MySQL checks can come from the MySQL Shell Upgrade Checker, run as an external tool with its JSON report as an optional input. See "Reusing other projects" in AGENTS.md.
- Scope is PS, PXC and PXB 8.0 to 8.4 only.
- Inputs are user-supplied files. The agent never stores them and never sends them anywhere other than company-approved AI services.
