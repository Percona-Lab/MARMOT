"""MARMOT MCP server over stdio, standard library only.

Speaks JSON-RPC 2.0, one message per line, as the MCP stdio transport defines.
Implements initialize, ping, tools/list and tools/call. Logs go to stderr only:
stdout carries protocol messages and nothing else.

Tools:
- marmot_check: run MARMOT on a request (agent/FORMATS.md) and return the report.
- marmot_list_checks: list the checks MARMOT knows, and which ones run today.
"""
import json
import os
import sys

from . import __version__, engine, knowledge, render

SUPPORTED_PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")

REQUEST_SCHEMA_HINT = {
    "type": "object",
    "required": ["request"],
    "properties": {
        "request": {
            "type": "object",
            "description": "A MARMOT request as defined in agent/FORMATS.md and agent/schema/request.schema.json. "
                           "Each input has a kind and either content (the text) or path (a file on this machine).",
        },
        "base_dir": {"type": "string", "description": "Folder that relative input paths are resolved against. Defaults to the server's working directory."},
        "format": {"type": "string", "enum": ["markdown", "json", "both"], "description": "Report format. Default: both."},
    },
}

TOOLS = [
    {
        "name": "marmot_check",
        "title": "MARMOT upgrade check",
        "description": (
            "Check a Percona Server for MySQL or Percona XtraDB Cluster 8.0 setup for risks when upgrading to 8.4. "
            "Takes my.cnf and other inputs, returns findings with severity, evidence and cited Percona documentation, "
            "the checks that could not run, an upgrade plan, backup steps and rollback steps. "
            "Do not add facts that the report does not cite; search Percona docs (percona-dk) to answer follow-up questions."
        ),
        "inputSchema": REQUEST_SCHEMA_HINT,
    },
    {
        "name": "marmot_list_checks",
        "title": "List MARMOT checks",
        "description": "List every check in MARMOT's knowledge base, its severity, the inputs it needs, and whether it runs in this version.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def _text(s):
    return {"type": "text", "text": s}


def _call(name, args):
    if name == "marmot_check":
        req = args.get("request")
        if isinstance(req, str):
            req = json.loads(req)
        if not isinstance(req, dict):
            return {"content": [_text("request must be an object matching agent/schema/request.schema.json")], "isError": True}
        try:
            report = engine.check(req, args.get("base_dir") or os.getcwd())
        except engine.RequestError as exc:
            return {"content": [_text(f"MARMOT could not use the request: {exc}")], "isError": True}
        fmt = args.get("format", "both")
        content = []
        if fmt in ("markdown", "both"):
            content.append(_text(render.markdown(report)))
        if fmt in ("json", "both"):
            content.append(_text(json.dumps(report, indent=2)))
        return {"content": content, "structuredContent": report, "isError": False}
    if name == "marmot_list_checks":
        doc = knowledge.load()
        rows = {}
        for e in doc["entries"]:
            r = rows.setdefault(e["check_id"], {"check_id": e["check_id"], "severities": set(), "inputs": set(),
                                                "products": set(), "implemented": e["check_id"] in engine.IMPLEMENTED})
            r["severities"].add(e["severity"]); r["inputs"].update(i for i in e["detect"]["inputs"] if i != "request")
            r["products"].update(e["products"])
        out = [{k: (sorted(v) if isinstance(v, set) else v) for k, v in r.items()} for r in rows.values()]
        out.sort(key=lambda r: (not r["implemented"], r["check_id"]))
        return {"content": [_text(json.dumps({"verified_on": doc["verified_on"], "checks": out}, indent=2))], "isError": False}
    raise ValueError(name)


def handle(msg):
    """Return a response dict, or None for notifications."""
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:  # notification, e.g. notifications/initialized
        return None
    try:
        if method == "initialize":
            asked = (msg.get("params") or {}).get("protocolVersion")
            result = {
                "protocolVersion": asked if asked in SUPPORTED_PROTOCOLS else SUPPORTED_PROTOCOLS[0],
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "marmot", "title": "MARMOT", "version": __version__},
                "instructions": "MARMOT checks PS and PXC 8.0 setups before an upgrade to 8.4. Call marmot_check with a request. Report only what the report cites.",
            }
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            params = msg.get("params") or {}
            if params.get("name") not in {t["name"] for t in TOOLS}:
                return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"Unknown tool: {params.get('name')}"}}
            result = _call(params["name"], params.get("arguments") or {})
        else:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}}
        return {"jsonrpc": "2.0", "id": mid, "result": result}
    except Exception as exc:  # never crash the server on one bad call
        print(f"marmot: {type(exc).__name__}: {exc}", file=sys.stderr)
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32603, "message": "Internal error"}}


def serve(stdin=sys.stdin, stdout=sys.stdout):
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            stdout.write(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}) + "\n")
            stdout.flush()
            continue
        resp = handle(msg)
        if resp is not None:
            stdout.write(json.dumps(resp) + "\n")
            stdout.flush()
