# agent/

**Purpose:** The MARMOT agent itself: the check engine and the MCP server that runs it. Every claim cites a Percona doc, or the MySQL manual where Percona defers to it.

## Layout

- `marmot/`: the engine, Python standard library only (Python 3.9 or later). All MARMOT logic lives here.
  - `engine.py`: reads a request, runs the checks, returns a report that matches [schema/report.schema.json](schema/report.schema.json).
  - `checks.py`: the checks, one function each, with the inputs each one needs.
  - `mycnf.py`, `showvars.py`, `ddl.py`: readers for my.cnf, SHOW VARIABLES (tab separated or boxed) and schema dumps.
  - `redact.py`, `knowledge.py`: redaction, and access to [knowledge/breaking-changes.json](../knowledge/breaking-changes.json).
  - `render.py`: the Markdown report. `cases.py`: scores the engine against [test-cases/](../test-cases/).
- `mcp_server.py`: the MCP server, built with [CAIRN](https://github.com/Percona-Lab/CAIRN)'s starter pattern on FastMCP (the official MCP Python SDK, pinned below 2). Tools: `marmot_check`, `marmot_list_checks`. Transports: stdio; Streamable HTTP on localhost (`--http`); HTTPS with a bearer token (`--https`), see [Serve over HTTPS](#serve-over-https).
- `pyproject.toml`, `uv.lock`: the server's one dependency, `mcp`. The engine needs none.
- `tests/`: unit tests. The server tests run under `uv run` and are skipped without the SDK.

Planned: `skills/marmot/SKILL.md` (shared skill), `adapters/` per AI tool, and a `.mcpb` bundle for one-click install in Claude Desktop (issue #2).

See "Supported AI tools" in [AGENTS.md](../AGENTS.md) for the design rules.

**Owner:** @thefactremains

## Status

MVP (issue #4) plus follow-up checks. Eleven checks run, each citing the Percona docs (or the MySQL manual where Percona's docs defer to it):

| Check | Needs | Finds |
|---|---|---|
| `config.removed-variable` | my.cnf | Options removed in 8.4 in a server option group, including `skip-`, `disable-` and `enable-` forms (blocker). `innodb_api_` options are low, because 8.4.13-13 still accepts them |
| `auth.native-password-disabled` | my.cnf or SHOW VARIABLES | `default_authentication_plugin=mysql_native_password`, so accounts likely use the plugin 8.4 disables |
| `config.new-defaults` | SHOW VARIABLES | Variables running at an 8.0 default that changes in 8.4 and not set in my.cnf (one grouped finding) |
| `config.old-default-override` | my.cnf | Lines that pin a variable to its old 8.0 default |
| `replication.legacy-syntax` | schema DDL | Removed MASTER/SLAVE statements and options, and `FLUSH HOSTS`, in procedures, functions, triggers and events (blocker: they stop the data dictionary upgrade), and `WAIT_UNTIL_SQL_THREAD_AFTER_GTIDS()` (high: fails only when it runs) |
| `cluster.strict-mode-primary-key` | schema DDL (PXC) | Tables without a primary key under strict mode ENFORCING or MASTER |
| `cluster.pk-ddl-blocked` | schema DDL (PXC) | The same tables when the target is PXC 8.4.11 up to 8.4.13, which also blocks CREATE and ALTER |
| `schema.fk-non-standard-key` | schema DDL | Foreign keys that reference a non-unique key or part of a unique key, which 8.4 keeps after an upgrade but will not create again (`restrict_fk_on_non_standard_key`) |
| `config.keyring-plugin` | my.cnf | The `keyring_file` plugin (blocker, with encrypted tables from the schema dump as extra evidence) or `keyring_vault` (high) |
| `config.plugin-to-component` | my.cnf | The `data_masking` plugin (move on 8.0). `audit_log` and `audit_log_filter` get no advice on purpose (see DECISIONS.md) |
| `version.minimum-source` | request or SHOW VARIABLES (PXC) | The source version, with a reminder to reach the latest 8.0 release first |

Every upgrade plan also has a slow shutdown step (`innodb_fast_shutdown=0`), with dirty pages flushed first to shorten the downtime.

Every other check in the knowledge base is listed under "not checked" in the report, with the inputs it would need. Formats: [FORMATS.md](FORMATS.md), schemas in [schema/](schema/), worked example in [examples/pxc-3-node/](examples/pxc-3-node/).

## Run it

From this folder:

```shell
python3 -m marmot check ../test-cases/01-ps-removed-variables/request.json
python3 -m marmot check ../test-cases/01-ps-removed-variables/request.json --json
python3 -m marmot cases
uv run python -m unittest discover -s tests -t .
```

CI runs the same on every pull request: [.github/workflows/tests.yml](../.github/workflows/tests.yml) (test cases and unit tests on Python 3.9 and 3.13, the MCP server tests from `uv.lock`, the knowledge render check, and the no-dash rule).

`cases` scores the engine against every test case. Only implemented checks are judged; the rest are reported as pending.

## Connect an AI tool

MARMOT runs as a local MCP server. It needs [uv](https://docs.astral.sh/uv/), which installs the MCP SDK on first run. Local use needs no credentials and no `.env` file.

Use absolute paths. AI tools start servers with a restricted `PATH`, so find uv's full path with `command -v uv` and replace `/path/to/MARMOT` with your clone.

- **Claude Code:** `claude mcp add marmot -- /abs/path/to/uv run --directory /path/to/MARMOT/agent mcp_server.py`
- **Claude Desktop:** in `claude_desktop_config.json`, add `"marmot": {"command": "/abs/path/to/uv", "args": ["run", "--directory", "/path/to/MARMOT/agent", "mcp_server.py"]}` under `mcpServers`.
- **OpenAI Codex CLI:** `codex mcp add marmot -- /abs/path/to/uv run --directory /path/to/MARMOT/agent mcp_server.py`
- **GitHub Copilot in VS Code:** in `.vscode/mcp.json`: `{"servers": {"marmot": {"type": "stdio", "command": "/abs/path/to/uv", "args": ["run", "--directory", "/path/to/MARMOT/agent", "mcp_server.py"]}}}`
- **xAI Grok:** connects to remote MCP servers only, so it needs MARMOT served over HTTPS (below), with the server URL and the bearer token entered in Grok's remote MCP settings.

Then ask the assistant to run `marmot_check` on your `my.cnf`, for example with the request in [examples/pxc-3-node/request.json](examples/pxc-3-node/request.json). Also connect percona-dk, so follow-up questions are answered from Percona docs.

## Serve over HTTPS

For clients that cannot start a local process, such as Grok. Run these from the repo root.

1. Create the token. It goes to `agent/.env` with mode 600 and is not printed:

   ```bash
   uv run --directory agent mcp_server.py --new-token
   ```

   To keep the file elsewhere, set `DOTENV_PATH` to its path. The server refuses to start if other users can read it.
2. Get a TLS certificate for the server's DNS name from a public CA (for example Let's Encrypt). Clients reject self-signed certificates.
3. Start the server:

   ```bash
   uv run --directory agent mcp_server.py --https --cert /path/fullchain.pem --key /path/privkey.pem --host 0.0.0.0 --port 8443 --public-name marmot.example.com
   ```

4. Point the client at `https://marmot.example.com:8443/mcp` with the header `Authorization: Bearer <token>`.

Rules the server enforces:

- Off localhost it will not start without TLS, a token and `--public-name`. Requests whose `Host` header is not that name are refused, which blocks DNS rebinding.
- Requests without the right token get 401.
- Inputs must be sent as `content`. File `path` inputs are refused, so a remote caller cannot read files on the server.
- Treat the token like a password: never put it in an MCP config file, a command line or chat. Inputs can still hold hostnames and settings, so run the server only where the people sending them may see them, such as inside the VPN.

Hosting MARMOT for others (a server, a DNS name, a certificate) is not set up yet.

## Known gaps

- Removed options with the `loose` prefix are not flagged, because 8.4 only warns about them. A loose keyring or plugin option is still matched.
- Options of the `keyring_encrypted_file` and `keyring_oci` plugins, which the MySQL manual lists as removed, are not checked.
- `authentication_policy=mysql_native_password` is not flagged. Only `default_authentication_plugin` is read.
- Only `[mysqld]`, `[server]`, `[mysqld-8.4]` and `[mysqldN]` groups are judged. Options in other groups, including `[mysqld-8.0]`, are not flagged.
- Files pulled in with `!include` or `!includedir` are not read. Pass each file as another `mycnf` input. An `!include` counts as covered when another `mycnf` input has the same file name (inputs given as `content` have no file name, so the note stays). MARMOT cannot list an `!includedir` directory offline, so it counts as covered when any other `mycnf` input is passed.
- MARMOT does not see account definitions. When the default plugin is not `mysql_native_password`, accounts created with it are still not checked, and the report says so.
- `replication.legacy-syntax` reads stored programs only. Scripts, runbooks, automation and top-level statements in a dump are not judged. Neither is SQL that a program builds in a string and runs with `PREPARE`.
- The DDL reader finds `CREATE TABLE` statements, keys added by `ALTER TABLE` or `CREATE UNIQUE INDEX`, and stored programs; it is not a full SQL parser. Tables made with `CREATE TABLE ... LIKE` or `AS SELECT` are skipped, because their key is not visible.
- For `pxc_strict_mode`, my.cnf wins over SHOW VARIABLES, because the upgrade restarts the server. Without either, MARMOT assumes the default ENFORCING and says so.
- `version.minimum-source` cannot know the latest PXC 8.0 release offline, so it always asks you to confirm it.
- Keyring and plugin checks read my.cnf only. Components loaded through a manifest file, and plugins installed with `INSTALL PLUGIN`, are not visible.
- `config.new-defaults` skips `innodb_buffer_pool_populate`, which has no 8.0 value to compare, and computes the 8.0 `innodb_doublewrite_files` default only when SHOW VARIABLES includes `innodb_buffer_pool_instances`.

## Design constraints

- Every claim in agent output is grounded through percona-dk (`search_percona_docs`) and cites its source URL. No uncited facts. Where Percona docs defer to the upstream MySQL manual, the agent may cite that, labeled as upstream.
- Generic MySQL checks can come from the MySQL Shell Upgrade Checker, run as an external tool with its JSON report as an optional input. See "Reusing other projects" in AGENTS.md.
- Scope is PS, PXC and PXB 8.0 to 8.4 only.
- Inputs are user-supplied files. The agent never stores them and never sends them anywhere other than company-approved AI services.
