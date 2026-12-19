"""Start the MARMOT MCP server on stdio.

Point any MCP client at:  python3 /path/to/MARMOT/agent/run_mcp.py
No packages to install: MARMOT uses the Python standard library only (Python 3.9 or later).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from marmot import mcp_server  # noqa: E402

if __name__ == "__main__":
    mcp_server.serve()
