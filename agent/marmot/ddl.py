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
class ForeignKey:
    line: int
    columns: tuple
    ref_table: str  # as written, unquoted; may lack the database name
    ref_columns: tuple


@dataclass
class Statement:
    start: int
    end: int
    lines: list = field(default_factory=list)  # (line number, raw text)
    kind: str = "other"  # table, alter, index, procedure, function, trigger, event, other
    name: str = ""
    has_primary_key: bool = False
    table_like: bool = False  # CREATE TABLE ... LIKE or ... AS SELECT: key unknown
    unique_keys: list = field(default_factory=list)   # column tuples of PRIMARY KEY and UNIQUE keys on whole columns
    foreign_keys: list = field(default_factory=list)  # [ForeignKey]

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
        if not st.table_like:
            clean = _blank(body)
            _keys(st, clean, clean.index("(", _TABLE.match(clean).end(2)) + 1)
        return st
    clean = _blank(body)
    m = _CREATE_UNIQUE.match(clean)
    if m:
        st.kind, st.name = "index", _qualify(unquote(m.group(1)), db)
        cols = _key_columns(m.group(2))
        st.unique_keys += [cols] if cols else []
        return st
    m = _ALTER.match(clean)
    if m:
        st.kind, st.name = "alter", _qualify(unquote(m.group(1)), db)
        _keys(st, clean, m.start(2))
        return st
    m = _PROGRAM.match(flat)
    if m:
        st.kind, st.name = m.group(1).lower(), _qualify(unquote(m.group(2)), db)
    return st


def _qualify(name, db):
    return name if "." in name or not db else f"{db}.{name}"


_ALTER = re.compile(rf"^\s*ALTER\s+TABLE\s+{_QNAME}\s+(.*)", re.I | re.S)
_CREATE_UNIQUE = re.compile(rf"^\s*CREATE\s+UNIQUE\s+INDEX\s+{_IDENT}\s+(?:USING\s+\w+\s+)?ON\s+{_QNAME}\s*\((.*)\)", re.I | re.S)
_CONSTRAINT = rf"^(?:CONSTRAINT\s+(?:(?!PRIMARY\b|UNIQUE\b|FOREIGN\b){_IDENT}\s+)?)?"
_UNIQUE = re.compile(_CONSTRAINT + rf"(?:PRIMARY\s+KEY|UNIQUE(?:\s+(?:KEY|INDEX))?)(?:\s*(?!USING\b){_IDENT})?(?:\s*USING\s+\w+)?\s*\((.*)\)", re.I | re.S)
_FK = re.compile(_CONSTRAINT + rf"FOREIGN\s+KEY(?:\s*{_IDENT})?\s*\(([^)]*)\)\s*REFERENCES\s+{_QNAME}\s*\(([^)]*)\)", re.I | re.S)
_NOT_COLUMN = re.compile(r"^(?:CONSTRAINT|PRIMARY|UNIQUE|FOREIGN|KEY|INDEX|FULLTEXT|SPATIAL|CHECK)\b", re.I)
_INLINE_UNIQUE = re.compile(r"\b(?:UNIQUE|KEY|SERIAL)\b", re.I)  # a bare KEY on a column means PRIMARY KEY
_NOISE = re.compile(r"`[^`]*`|'(?:[^'\\]|\\.|'')*'|\"(?:[^\"\\]|\\.|\"\")*\"|/\*(?!!).*?\*/|--(?=\s)[^\n]*|#[^\n]*|/\*!\d{5}|/\*!|\*/", re.S)


def _blank(text):
    """Blank strings, comments and version-comment markers. Length and line breaks stay the same."""
    def repl(m):
        t = m.group(0)
        return t if t.startswith("`") else re.sub(r"[^\n]", " ", t)
    return _NOISE.sub(repl, text)


def _split_top(text):
    """Split blanked text on commas outside parentheses and backticks: [(offset, part)].

    Stops at the parenthesis that closes an enclosing list.
    """
    parts, depth, start, quoted, end = [], 0, 0, False, len(text)
    for i, ch in enumerate(text):
        if ch == "`":
            quoted = not quoted
        elif quoted:
            continue
        elif ch == "(":
            depth += 1
        elif ch == ")":
            if depth == 0:
                end = i
                break
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append((start, text[start:i]))
            start = i + 1
    parts.append((start, text[start:end]))
    return parts


def _key_columns(text):
    """'`a`,`b` DESC' -> ('a', 'b'). None if a part is a column prefix or an expression."""
    names = []
    for _, part in _split_top(text):
        m = re.match(r"^(`[^`]+`|\w+)\s*(?:ASC|DESC)?$", part.strip(), re.I)
        if not m:
            return None
        names.append(m.group(1).strip("`").lower())
    return tuple(names)


def _keys(st, clean, base):
    """Fill unique_keys and foreign_keys from the comma-separated items that start at offset base."""
    for off, part in _split_top(clean[base:]):
        start = base + off + len(part) - len(part.lstrip())
        item = part.strip()
        if st.kind == "alter":
            add = re.match(r"ADD\s+(?:COLUMN\s+)?", item, re.I)
            if not add:
                continue
            start, item = start + add.end(), item[add.end():]
        m = _FK.match(item)
        if m:
            cols, ref = _key_columns(m.group(1)), _key_columns(m.group(3))
            if cols and ref:
                line = st.lines[0][0] + clean[:start].count("\n")
                st.foreign_keys.append(ForeignKey(line, cols, unquote(m.group(2)), ref))
            continue
        m = _UNIQUE.match(item)
        cols = _key_columns(m.group(1)) if m else None
        if not m and item and not _NOT_COLUMN.match(item):
            col = re.match(r"^(`[^`]+`|\w+)\s+(.*)$", item, re.S)
            if col and _INLINE_UNIQUE.search(re.sub(r"`[^`]*`", "", col.group(2))):
                cols = (col.group(1).strip("`").lower(),)
        if cols:
            st.unique_keys.append(cols)
