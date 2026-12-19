"""Split a schema dump (mysqldump --no-data --routines --triggers --events) into objects.

Handles DELIMITER changes and the /*!NNNNN ... */ version comments that mysqldump wraps
around routine, trigger and event definitions. Not a full SQL parser: it finds CREATE TABLE
statements and stored programs, which is what MARMOT's checks need.
"""
import re
from dataclasses import dataclass, field

_IDENT = r"(?:`[^`]+`|\w+)"
_QNAME = rf"({_IDENT}(?:\s*\.\s*{_IDENT})?)"
_TABLE = re.compile(rf"^\s*CREATE\s+(TEMPORARY\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?{_QNAME}\s*(.*)", re.I | re.S)
_PROGRAM = re.compile(rf"^\s*CREATE\b.*?\b(PROCEDURE|FUNCTION|TRIGGER|EVENT)\s+(?:IF\s+NOT\s+EXISTS\s+)?{_QNAME}", re.I | re.S)
_USE = re.compile(rf"^\s*USE\s+({_IDENT})\s*$", re.I)
_VERSION_COMMENT = re.compile(r"/\*!\d{5}\s?|\*/")
_PK = re.compile(r"\bPRIMARY\s+KEY\b", re.I)


def unquote(name):
    return ".".join(p.strip().strip("`") for p in re.split(r"`?\s*\.\s*`?(?=(?:[^`]*`[^`]*`)*[^`]*$)", name))


@dataclass
class Statement:
    start: int
    end: int
    lines: list = field(default_factory=list)  # (line number, raw text)
    kind: str = "other"  # table, procedure, function, trigger, event, other
    name: str = ""
    has_primary_key: bool = False
    table_like: bool = False  # CREATE TABLE ... LIKE or ... AS SELECT: key unknown

    @property
    def location(self):
        return f"line {self.start}" if self.start == self.end else f"lines {self.start}-{self.end}"

    @property
    def first_line(self):
        return self.lines[0][1].strip() if self.lines else ""

    def code_lines(self):
        """(line, text) with line comments dropped and quoted strings blanked, for keyword matching."""
        out = []
        for n, raw in self.lines:
            t = raw.strip()
            if t.startswith("--") or t.startswith("#"):
                continue
            t = re.sub(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"", "''", raw)
            t = re.sub(r"\s--\s.*$", "", t)
            out.append((n, t))
        return out


def parse(text):
    stmts, cur, delim, db = [], None, ";", None
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if cur is None:
            if not line or line.startswith("--") or line.startswith("#"):
                continue
            m = re.match(r"^DELIMITER\s+(\S+)\s*$", line, re.I)
            if m:
                delim = m.group(1)
                continue
            cur = Statement(n, n)
        cur.lines.append((n, raw))
        cur.end = n
        if line.endswith(delim):
            stmts.append(_classify(cur, delim, db))
            if stmts[-1].kind == "use":
                db = stmts[-1].name
            cur = None
    if cur is not None:
        stmts.append(_classify(cur, delim, db))
    return stmts


def _classify(st, delim, db):
    body = "\n".join(t for _, t in st.lines)
    body = body.rstrip()
    if body.endswith(delim):
        body = body[: -len(delim)]
    flat = _VERSION_COMMENT.sub(" ", body)
    m = _USE.match(flat)
    if m:
        st.kind, st.name = "use", m.group(1).strip("`")
        return st
    m = _TABLE.match(flat)
    if m and not m.group(1):
        st.kind, rest = "table", m.group(3)
        st.name = _qualify(unquote(m.group(2)), db)
        st.table_like = not rest.startswith("(") or bool(re.match(r"^\(?\s*LIKE\b", rest, re.I))
        st.has_primary_key = bool(_PK.search(flat))
        return st
    m = _PROGRAM.match(flat)
    if m:
        st.kind, st.name = m.group(1).lower(), _qualify(unquote(m.group(2)), db)
    return st


def _qualify(name, db):
    return name if "." in name or not db else f"{db}.{name}"
