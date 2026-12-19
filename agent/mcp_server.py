"""MARMOT MCP server, following the CAIRN starter pattern (FastMCP).

Run:  /absolute/path/to/uv run --directory /path/to/MARMOT/agent mcp_server.py
HTTP: add --http [--port 8000] to serve Streamable HTTP instead of stdio.

The check engine in marmot/ uses the standard library only; this file is the
only place that depends on the MCP SDK. MARMOT needs no credentials, so there
is no .env file and no DOTENV_PATH.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mcp.server.fastmcp import FastMCP  # noqa: E402

from marmot import engine, knowledge, render  # noqa: E402

mcp = FastMCP(
    "marmot",
    instructions=(
        "MARMOT checks Percona Server for MySQL and Percona XtraDB Cluster 8.0 setups before an upgrade to 8.4. "
        "Call marmot_check with a request. Report only what the report cites, and search Percona docs "
        "(percona-dk) for follow-up questions."
    ),
)


@mcp.tool()
def marmot_check(request: dict, base_dir: str = "", format: str = "both") -> str:
    """Check a PS or PXC 8.0 setup for risks when upgrading to 8.4.

    request: a MARMOT request (agent/FORMATS.md, agent/schema/request.schema.json). Each input has a
      kind (mycnf, schema_ddl, show_variables, ...) and either content (the text) or path (a file on this machine).
    base_dir: folder that relative input paths are resolved against. Defaults to the server's working directory.
    format: markdown, json or both (default).

    Returns findings with severity, evidence and cited Percona docs, the checks that could not run,
    an upgrade plan, backup steps and rollback steps.
    """
    try:
        report = engine.check(request, base_dir or os.getcwd())
    except engine.RequestError as exc:
        return f"**MARMOT could not use the request.** {exc}"
    except Exception as exc:  # never let one bad call take the server down
        print(f"marmot: {type(exc).__name__}: {exc}", file=sys.stderr)
        return "**MARMOT hit an internal error.** The details are in the server log."
    parts = []
    if format in ("markdown", "both"):
        parts.append(render.markdown(report))
    if format in ("json", "both"):
        parts.append("```json\n" + json.dumps(report, indent=2) + "\n```")
    return "\n\n".join(parts)


@mcp.tool()
def marmot_list_checks() -> str:
    """List every check in MARMOT's knowledge base, its severity, the inputs it needs, and whether it runs in this version."""
    doc = knowledge.load()
    rows = {}
    for e in doc["entries"]:
        r = rows.setdefault(e["check_id"], {"sev": set(), "inputs": set(), "products": set()})
        r["sev"].add(e["severity"])
        r["inputs"].update(i for i in e["detect"]["inputs"] if i != "request")
        r["products"].update(e["products"])
    out = [f"Knowledge verified with percona-dk on {doc['verified_on']}.", "",
           "| Check | Runs now | Severity | Inputs | Products |", "|---|---|---|---|---|"]
    for cid in sorted(rows, key=lambda c: (c not in engine.IMPLEMENTED, c)):
        r = rows[cid]
        out.append(f"| `{cid}` | {'yes' if cid in engine.IMPLEMENTED else 'no'} | {', '.join(sorted(r['sev']))} | "
                   f"{', '.join(sorted(r['inputs'])) or 'manual review'} | {', '.join(sorted(r['products']))} |")
    return "\n".join(out)


if __name__ == "__main__":
    if "--http" in sys.argv:
        port = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8000
        mcp.settings.port = port
        mcp.run(transport="streamable-http")
    else:
        mcp.run()
