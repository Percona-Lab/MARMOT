# agent/

**Purpose:** The MARMOT agent itself: the MCP server, the setup adapters for each supported AI tool, the shared skill, and the percona-dk grounding layer that ties every claim to a cited Percona doc.

## Layout

- `marmot/`: the engine, Python standard library only (Python 3.9 or later). All MARMOT logic lives here.
  - `engine.py`: reads a request, runs the checks, returns a report that matches [schema/report.schema.json](schema/report.schema.json).
  - `mycnf.py`, `redact.py`, `knowledge.py`: option file parsing, redaction, and access to [knowledge/breaking-changes.json](../knowledge/breaking-changes.json).
  - `render.py`: the Markdown report. `cases.py`: scores the engine against [test-cases/](../test-cases/).
- `mcp_server.py`: the MCP server, built with [CAIRN](https://github.com/Percona-Lab/CAIRN)'s starter pattern on FastMCP (the official MCP Python SDK, pinned below 2). Tools: `marmot_check`, `marmot_list_checks`. Transports: stdio, and Streamable HTTP with `--http [--port N]` (binds to 127.0.0.1).
- `pyproject.toml`, `uv.lock`: the server's one dependency, `mcp`. The engine needs none.
- `tests/`: unit tests. The server tests run under `uv run` and are skipped without the SDK.

Planned: `skills/marmot/SKILL.md` (shared skill), `adapters/` per AI tool, and a `.mcpb` bundle for one-click install in Claude Desktop (issue #2).

See "Supported AI tools" in [AGENTS.md](../AGENTS.md) for the design rules.

**Owner:** @thefactremains

## Status

MVP (issue #4). One check runs: `config.removed-variable`, which finds options removed in 8.4 in `my.cnf` and cites the Percona docs for each. Every other check in the knowledge base is listed under "not checked" in the report, with the inputs it would need. Formats: [FORMATS.md](FORMATS.md), schemas in [schema/](schema/), worked example in [examples/pxc-3-node/](examples/pxc-3-node/).

## Run it

From this folder:

```shell
python3 -m marmot check ../test-cases/01-ps-removed-variables/request.json
python3 -m marmot check ../test-cases/01-ps-removed-variables/request.json --json
python3 -m marmot cases
uv run python -m unittest discover -s tests -t .
```

`cases` scores the engine against every test case. Only implemented checks are judged; the rest are reported as pending.

## Connect an AI tool

MARMOT runs as a local MCP server. It needs [uv](https://docs.astral.sh/uv/), which installs the MCP SDK on first run. MARMOT needs no credentials: there is no `.env` file.

Use absolute paths. AI tools start servers with a restricted `PATH`, so find uv's full path with `command -v uv` and replace `/path/to/MARMOT` with your clone.

- **Claude Code:** `claude mcp add marmot -- /abs/path/to/uv run --directory /path/to/MARMOT/agent mcp_server.py`
- **Claude Desktop:** in `claude_desktop_config.json`, add `"marmot": {"command": "/abs/path/to/uv", "args": ["run", "--directory", "/path/to/MARMOT/agent", "mcp_server.py"]}` under `mcpServers`.
- **OpenAI Codex CLI:** `codex mcp add marmot -- /abs/path/to/uv run --directory /path/to/MARMOT/agent mcp_server.py`
- **GitHub Copilot in VS Code:** in `.vscode/mcp.json`: `{"servers": {"marmot": {"type": "stdio", "command": "/abs/path/to/uv", "args": ["run", "--directory", "/path/to/MARMOT/agent", "mcp_server.py"]}}}`
- **xAI Grok:** needs a reachable HTTPS endpoint. `mcp_server.py --http` serves Streamable HTTP on localhost; hosting it is not set up yet.

Then ask the assistant to run `marmot_check` on your `my.cnf`, for example with the request in [examples/pxc-3-node/request.json](examples/pxc-3-node/request.json). Also connect percona-dk, so follow-up questions are answered from Percona docs.

## Known gaps

- Options with the `loose` prefix are not matched.
- Only `[mysqld]`, `[server]`, `[mysqld-8.4]` and `[mysqldN]` groups are judged. Options in other groups, including `[mysqld-8.0]`, are not flagged.
- Files pulled in with `!include` or `!includedir` are not read. The report lists them under "not checked"; pass each file as another `mycnf` input.

## Design constraints

- Every claim in agent output is grounded through percona-dk (`search_percona_docs`) and cites its source URL. No uncited facts. Where Percona docs defer to the upstream MySQL manual, the agent may cite that, labeled as upstream.
- Generic MySQL checks can come from the MySQL Shell Upgrade Checker, run as an external tool with its JSON report as an optional input. See "Reusing other projects" in AGENTS.md.
- Scope is PS, PXC and PXB 8.0 to 8.4 only.
- Inputs are user-supplied files. The agent never stores them and never sends them anywhere other than company-approved AI services.
