"""Parse MySQL option files (my.cnf) for MARMOT's checks.

Parsing rules (see test-cases/README.md for the sources):
- Lines starting with '#' or ';' are comments. Blank lines are skipped.
- A '#' outside quotes starts a comment anywhere in a line. A ';' does not. This matches
  my_print_defaults from Percona Server 8.4.13-13.
- '[group]' starts an option group. Only server groups are judged: see SERVER_GROUPS.
- '!include' and '!includedir' are recorded, because MARMOT only sees the files it is given.
- Dashes and underscores in option names are interchangeable for matching. The manual's
  exception, log-bin versus log_bin, does not affect any removed option, so matching on the
  normalized name is safe for config.removed-variable.
- Options with the 'loose' prefix are kept as written. 8.4 only warns about an unknown loose
  option, so a removed one does not stop the start and is not flagged.
- 'skip', 'disable' and 'enable' prefixes are kept in the name. See base_key.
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
    raw: str  # the line without its comment

    @property
    def key(self):
        return normalize(self.name)

    @property
    def base_key(self):
        """The key without a skip, disable or enable prefix: 'skip-ssl' -> 'ssl'."""
        return re.sub(r"^(?:skip|disable|enable)_", "", self.key)


@dataclass
class OptionFile:
    options: list = field(default_factory=list)
    includes: list = field(default_factory=list)  # (line, raw)
    groups: list = field(default_factory=list)  # (line, name, raw) for every [group] header

    def server_options(self):
        return [o for o in self.options if is_server_group(o.group)]

    def server_value(self, name):
        """The last server-group Option named name (dash/underscore insensitive), or None."""
        key = normalize(name)
        hits = [o for o in self.server_options() if o.key == key]
        return hits[-1] if hits else None

    def first_server_group(self):
        """(line, raw) of the first server group header, or None."""
        return next(((n, raw) for n, g, raw in self.groups if is_server_group(g)), None)


def _strip_comment(line):
    """Drop a '#' comment, using the server's rule: '#' counts unless it is inside quotes."""
    quote, escaped = None, False
    for i, ch in enumerate(line):
        if ch in "\"'" and not escaped and quote in (None, ch):
            quote = None if quote else ch
        if ch == "#" and not quote:
            return line[:i].rstrip()
        escaped = bool(quote) and ch == "\\" and not escaped
    return line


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
            header = line[:line.index("]") + 1]
            group = header[1:-1].rstrip().lower()
            result.groups.append((n, group, header))
            continue
        if group is None:
            continue
        line = _strip_comment(line)
        name, sep, value = line.partition("=")
        name = name.strip()
        if not name:
            continue
        if sep:
            value = value.strip().strip("\"'")
        else:
            value = None
        result.options.append(Option(n, group, name, value, line))
    return result


_SIZE = {"k": 1024, "m": 1024 ** 2, "g": 1024 ** 3, "t": 1024 ** 4}
_BOOL = {"on": "on", "true": "on", "yes": "on", "off": "off", "false": "off", "no": "off"}


def comparable(value):
    """Normalize an option or variable value for comparison with a documented default.

    Booleans become 'on' or 'off', sizes with a K/M/G/T suffix become bytes, and other
    values are lowercased. A bare option (no value) means ON.
    """
    if value is None:
        return "on"
    v = str(value).strip().strip("\"'").lower()
    if v in _BOOL:
        return _BOOL[v]
    m = re.fullmatch(r"(\d+)([kmgt])", v)
    if m:
        return str(int(m.group(1)) * _SIZE[m.group(2)])
    return v
