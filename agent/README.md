# agent/

**Purpose:** The MARMOT agent itself: the MCP server, the setup adapters for each supported AI tool, the shared skill, and the percona-dk grounding layer that ties every claim to a cited Percona doc.

## Planned layout

- `server/`: the MCP server. All MARMOT logic lives here. Exposes MCP tools only, over stdio and Streamable HTTP.
- `skills/marmot/SKILL.md`: the shared skill, loaded by Claude and Codex.
- `adapters/claude/`: Claude plugin (MCP config plus skill).
- `adapters/codex/`: `.codex/config.toml` snippet and skill install steps.
- `adapters/copilot/`: `.vscode/mcp.json` and coding agent MCP config.
- `adapters/grok/`: Grok CLI `grok mcp add` steps and an xAI API remote MCP example.

See "Supported AI tools" in [AGENTS.md](../AGENTS.md) for the design rules.

**Owner:** @thefactremains

## Status

No code yet. The input and output formats are defined in [FORMATS.md](FORMATS.md), with JSON schemas in [schema/](schema/) and a worked example in [examples/pxc-3-node/](examples/pxc-3-node/). The check engine is next (issue #4).

## Design constraints

- Every claim in agent output is grounded through percona-dk (`search_percona_docs`) and cites its source URL. No uncited facts. Where Percona docs defer to the upstream MySQL manual, the agent may cite that, labeled as upstream.
- Generic MySQL checks can come from the MySQL Shell Upgrade Checker, run as an external tool with its JSON report as an optional input. See "Reusing other projects" in AGENTS.md.
- Scope is PS, PXC and PXB 8.0 to 8.4 only.
- Inputs are user-supplied files. The agent never stores them and never sends them anywhere other than company-approved AI services.
