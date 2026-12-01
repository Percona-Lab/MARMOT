# agent/

**Purpose:** The MARMOT agent itself: the Claude plugin, the MCP server, prompts, and the percona-dk grounding layer that ties every claim to a cited Percona doc.

**Owner:** @thefactremains

## Status

No code yet. This folder is a placeholder until the input and output formats are defined (tracked in a GitHub Issue).

## Design constraints

- Every claim in agent output is grounded through percona-dk (`search_percona_docs`) and cites its source URL. No uncited facts.
- Scope is PS, PXC and PXB 8.0 to 8.4 only.
- Inputs are user-supplied files. The agent never stores them and never sends them anywhere other than company-approved AI services.
