"""Command line: python3 -m marmot (run from the agent/ folder, or with agent/ on PYTHONPATH).

  python3 -m marmot check request.json [--json]   print a report (Markdown by default)
  python3 -m marmot cases                         score the engine against test-cases/
  python3 -m marmot mcp                           run the MCP server on stdio
"""
import json
import os
import sys

from . import cases, engine, render


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    cmd = argv[0]
    if cmd == "check" and len(argv) >= 2:
        with open(argv[1], encoding="utf-8") as fh:
            req = json.load(fh)
        try:
            report = engine.check(req, os.path.dirname(os.path.abspath(argv[1])))
        except engine.RequestError as exc:
            print(f"marmot: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(report, indent=2) if "--json" in argv else render.markdown(report), end="" if "--json" not in argv else "\n")
        return 0
    if cmd == "cases":
        return 0 if cases.run() else 1
    if cmd == "mcp":
        from . import mcp_server
        mcp_server.serve()
        return 0
    print(__doc__.strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
