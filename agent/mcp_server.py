"""MARMOT MCP server, following the CAIRN starter pattern (FastMCP).

Run (stdio, the default for local AI tools):
  /absolute/path/to/uv run --directory /path/to/MARMOT/agent mcp_server.py

Streamable HTTP, localhost only, no TLS (for testing):
  ... mcp_server.py --http [--port 8000]

HTTPS, for remote clients such as Grok:
  ... mcp_server.py --new-token            writes MARMOT_HTTP_TOKEN to agent/.env (mode 0600)
  ... mcp_server.py --https --cert FULLCHAIN.pem --key PRIVKEY.pem \
        --host 0.0.0.0 --port 8443 --public-name marmot.example.com
  Clients send "Authorization: Bearer <token>". The token is required whenever
  the server listens beyond loopback, and it is read only from the .env file
  named by DOTENV_PATH (default agent/.env), never from the command line.

Over HTTP and HTTPS, inputs must be inline content: file paths are refused, so a
remote caller cannot read files on the server.

The check engine in marmot/ uses the standard library only; this file is the
only place that depends on the MCP SDK.
"""
import argparse
import hmac
import json
import os
import secrets
import stat
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mcp.server.fastmcp import FastMCP  # noqa: E402

from marmot import engine, knowledge, render  # noqa: E402

HERE = Path(__file__).resolve().parent
LOOPBACK = ("127.0.0.1", "localhost", "::1")
REMOTE = False  # set when serving over HTTP or HTTPS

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
    if format not in ("markdown", "json", "both"):
        return f"**MARMOT could not use the request.** format is {format!r}, but must be markdown, json or both."
    if REMOTE:
        inputs = request.get("inputs")  # any other type is reported by the schema check below
        if isinstance(inputs, list) and any(isinstance(i, dict) and "path" in i for i in inputs):
            return ("**MARMOT could not use the request.** This server is reached over the network, so it reads "
                    "no files: send each input as content (the file's text), not as a path.")
        base_dir = ""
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


def _dotenv_path() -> Path:
    return Path(os.getenv("DOTENV_PATH") or HERE / ".env")


def _read_token() -> str:
    """Read MARMOT_HTTP_TOKEN from the .env file. Refuse a file others can read."""
    path = _dotenv_path()
    if not path.is_file():
        return ""
    if os.name == "posix" and path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        sys.exit(f"marmot: {path} is readable by other users. Run: chmod 600 {path}")
    for line in path.read_text().splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and key.strip() == "MARMOT_HTTP_TOKEN":
            return value.strip().strip('"').strip("'")
    return ""


def _new_token() -> None:
    path = _dotenv_path()
    if path.exists() and _read_token():
        sys.exit(f"marmot: {path} already has MARMOT_HTTP_TOKEN. Remove that line first to replace it.")
    old = path.read_text() if path.exists() else ""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(old + ("" if not old or old.endswith("\n") else "\n") + f"MARMOT_HTTP_TOKEN={secrets.token_urlsafe(32)}\n")
    os.chmod(path, 0o600)
    print(f"marmot: wrote a new MARMOT_HTTP_TOKEN to {path} (mode 600). Read it from that file; it is not printed here.")


class BearerAuth:
    """ASGI middleware: every HTTP request must carry Authorization: Bearer <token>."""

    def __init__(self, app, token: str):
        self.app, self.expected = app, f"Bearer {token}".encode()

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            got = dict(scope.get("headers") or []).get(b"authorization", b"")
            if not hmac.compare_digest(got, self.expected):
                await send({"type": "http.response.start", "status": 401,
                            "headers": [(b"content-type", b"application/json"), (b"www-authenticate", b"Bearer")]})
                await send({"type": "http.response.body", "body": b'{"error":"unauthorized"}'})
                return
        await self.app(scope, receive, send)


def _serve_http(args) -> None:
    import uvicorn
    from mcp.server.transport_security import TransportSecuritySettings

    global REMOTE
    REMOTE = True
    host = args.host
    if not args.https and host not in LOOPBACK:
        sys.exit("marmot: plain --http listens on localhost only. Use --https to listen on other addresses.")
    if args.https and not (args.cert and args.key):
        sys.exit("marmot: --https needs --cert and --key (PEM files).")
    token = _read_token()
    if host not in LOOPBACK and not token:
        sys.exit(f"marmot: no MARMOT_HTTP_TOKEN in {_dotenv_path()}. Run: mcp_server.py --new-token")
    if host not in LOOPBACK and not args.public_name:
        sys.exit("marmot: --public-name is required (the DNS name clients use), to block DNS rebinding.")
    if args.public_name:
        name = args.public_name
        mcp.settings.transport_security = TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=[name, f"{name}:*"],
            allowed_origins=[f"https://{name}", f"https://{name}:*"],
        )
    app = mcp.streamable_http_app()
    if token:
        app = BearerAuth(app, token)
    scheme = "https" if args.https else "http"
    print(f"marmot: serving MCP at {scheme}://{args.public_name or host}:{args.port}/mcp"
          f"{' (bearer token required)' if token else ''}", file=sys.stderr)
    uvicorn.run(app, host=host, port=args.port, log_level="warning",
                ssl_certfile=args.cert if args.https else None, ssl_keyfile=args.key if args.https else None)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="MARMOT MCP server. With no options it serves MCP over stdio.")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--http", action="store_true", help="Streamable HTTP on localhost, no TLS")
    mode.add_argument("--https", action="store_true", help="Streamable HTTP over TLS")
    mode.add_argument("--new-token", action="store_true", help="write MARMOT_HTTP_TOKEN to the .env file")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--cert", help="TLS certificate chain (PEM)")
    ap.add_argument("--key", help="TLS private key (PEM)")
    ap.add_argument("--public-name", help="DNS name clients connect to; required off localhost")
    args = ap.parse_args(argv)
    if args.new_token:
        _new_token()
    elif args.http or args.https:
        _serve_http(args)
    else:
        mcp.run()


if __name__ == "__main__":
    main()
