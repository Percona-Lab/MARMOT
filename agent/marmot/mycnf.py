"""Parse MySQL option files (my.cnf) for MARMOT's checks.

Parsing rules (see test-cases/README.md for the sources):
- Lines starting with '#' or ';' are comments. Blank lines are skipped.
- '[group]' starts an option group. Only server groups are judged: see SERVER_GROUPS.
- '!include' and '!includedir' are recorded, because MARMOT only sees the files it is given.
- Dashes and underscores in option names are interchangeable for matching. The manual's
  exception, log-bin versus log_bin, does not affect any removed option, so matching on the
  normalized name is safe for config.removed-variable.
- Options with the 'loose' prefix are kept as written and are not matched. Known gap.
"""
import re
from dataclasses import dataclass, field

_SERVER_GROUPS = {"mysqld", "server", "mysqld-8.4"}
_MULTI = re.compile(r"^mysqld\d+$")


def is_server_group(group):
    """True for option groups an 8.4 server reads: [mysqld], [server], [mysqld-8.4], [mysqldN]."""
    return group in _SERVER_GROUPS or bool(_MULTI.match(group))


def normalize(name):
    return name.strip().lower().replace("-", "_")


@dataclass
class Option:
    line: int
    group: str
    name: str
    value: object  # str, or None for a bare option
    raw: str

    @property
    def key(self):
        return normalize(self.name)


@dataclass
class OptionFile:
    options: list = field(default_factory=list)
    includes: list = field(default_factory=list)  # (line, raw)

    def server_options(self):
        return [o for o in self.options if is_server_group(o.group)]


def parse(text):
    result = OptionFile()
    group = None
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line[0] in "#;":
            continue
        if line.startswith("!include"):
            result.includes.append((n, line))
            continue
        if line.startswith("[") and "]" in line:
            group = line[1:line.index("]")].strip().lower()
            continue
        if group is None:
            continue
        name, sep, value = line.partition("=")
        name = name.strip()
        if not name:
            continue
        if sep:
            value = value.split(" #", 1)[0].strip().strip("\"'")
        else:
            value = None
        result.options.append(Option(n, group, name, value, raw.rstrip()))
    return result
