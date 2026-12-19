"""Parse SHOW GLOBAL VARIABLES output for MARMOT's checks.

Accepted formats (agent/FORMATS.md):
- mysql -NBe "SHOW GLOBAL VARIABLES": one variable per line, name and value separated by a tab.
- The boxed table format of the mysql client: | Variable_name | Value |.
Line numbers refer to the input as given, so evidence points at the right line.
"""
from dataclasses import dataclass

from .mycnf import normalize


@dataclass
class Var:
    line: int
    name: str
    value: str
    raw: str

    @property
    def key(self):
        return normalize(self.name)


def parse(text):
    """Return {normalized name: Var}. If a name repeats, the last one wins."""
    out = {}
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("+"):
            continue
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) < 2 or cells[0].lower() == "variable_name":
                continue
            name, value = cells[0], "|".join(cells[1:]).strip()
        elif "\t" in line:
            name, value = line.split("\t", 1)
        else:
            parts = line.split(None, 1)
            name, value = parts[0], parts[1] if len(parts) > 1 else ""
        if name.lower() == "variable_name":
            continue
        v = Var(n, name.strip(), value.strip(), raw.rstrip())
        out[v.key] = v
    return out
