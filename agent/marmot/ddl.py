"""Split a schema dump (mysqldump --no-data --routines --triggers --events) into objects.

Handles DELIMITER changes and the /*!NNNNN ... */ version comments that mysqldump wraps
around routine, trigger and event definitions. Strings and comments are recognized first, so
a delimiter, a keyword or a parenthesis inside them never counts. Not a full SQL parser: it
finds CREATE TABLE statements, keys added later, and stored programs, which is what MARMOT's
checks need.
"""
import re
from dataclasses import dataclass, field

_IDENT = r"(?:`[^`]+`|\w+)"
_QNAME = rf"({_IDENT}(?:\s*\.\s*{_IDENT})?)"
_TABLE = re.compile(rf"^\s*CREATE\s+(TEMPORARY\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?{_QNAME}\s*(.*)", re.I | re.S)
# Matched on blanked text, so a quoted DEFINER such as 'app'@'%' is spaces around the @.
_ACCOUNT = r"(?:`[^`]*`|[\w.%$-]*)"
_DEFINER = rf"DEFINER\s*=\s*{_ACCOUNT}\s*(?:\(\s*\)\s*)?(?:@\s*{_ACCOUNT}\s*)?"
_PROGRAM = re.compile(rf"^\s*CREATE\s+(?:OR\s+REPLACE\s+)?(?:{_DEFINER})?(?:AGGREGATE\s+)?(PROCEDURE|FUNCTION|TRIGGER|EVENT)\s+"
                      rf"(?:IF\s+NOT\s+EXISTS\s+)?{_QNAME}", re.I)
_USE = re.compile(rf"^\s*USE\s+({_IDENT})\s*$", re.I)
_ALTER = re.compile(rf"^\s*ALTER\s+TABLE\s+{_QNAME}\s+(.*)", re.I | re.S)
_CREATE_UNIQUE = re.compile(rf"^\s*CREATE\s+UNIQUE\s+INDEX\s+{_IDENT}\s+(?:USING\s+\w+\s+)?ON\s+{_QNAME}\s*\((.*)\)", re.I | re.S)
_CONSTRAINT = rf"^(?:CONSTRAINT\s+(?:(?!PRIMARY\b|UNIQUE\b|FOREIGN\b){_IDENT}\s+)?)?"
_PRIMARY = re.compile(_CONSTRAINT + r"PRIMARY\s+KEY\b", re.I)
_UNIQUE = re.compile(_CONSTRAINT + rf"(?:PRIMARY\s+KEY|UNIQUE(?:\s+(?:KEY|INDEX))?)(?:\s*(?!USING\b){_IDENT})?(?:\s*USING\s+\w+)?\s*\((.*)\)", re.I | re.S)
_FK = re.compile(_CONSTRAINT + rf"FOREIGN\s+KEY(?:\s*{_IDENT})?\s*\(([^)]*)\)\s*REFERENCES\s+{_QNAME}\s*\(([^)]*)\)", re.I | re.S)
_NOT_COLUMN = re.compile(r"^(?:CONSTRAINT|PRIMARY|UNIQUE|FOREIGN|KEY|INDEX|FULLTEXT|SPATIAL|CHECK)\b", re.I)
_INLINE_UNIQUE = re.compile(r"\b(?:UNIQUE|KEY|SERIAL)\b", re.I)  # a bare KEY on a column means PRIMARY KEY

_STRING = r"'(?:[^'\\]|\\.|'')*'|\"(?:[^\"\\]|\\.|\"\")*\""
_COMMENT = r"/\*(?!!).*?\*/|--(?=\s|$)[^\n]*|#[^\n]*"
_VERSION = r"/\*!\d*|\*/"
_NOISE = re.compile(rf"`[^`]*`|{_STRING}|{_COMMENT}|{_VERSION}", re.S)
_GAP = re.compile(rf"\s+|{_COMMENT}", re.S)
_DELIMITER = re.compile(r"DELIMITER[ \t]+(\S+)[^\n]*", re.I)


def unquote(name):
    return ".".join(p.strip().strip("`") for p in re.split(r"`?\s*\.\s*`?(?=(?:[^`]*`[^`]*`)*[^`]*$)", name))


def _blank(text, names=False):
    """Blank strings, comments and version-comment markers (and quoted names when names is true).

    Length and line breaks stay the same, so offsets still point into the original text.
    """
    def repl(m):
        t = m.group(0)
        return t if t.startswith("`") and not names else re.sub(r"[^\n]", " ", t)
    return _NOISE.sub(repl, text)


def _mask(text):
    """The text with every string replaced by '<redacted>', comments and the DEFINER account removed.

    Strings can hold passwords, hosts and data. Line breaks stay, so line numbers still match.
    """
    def repl(m):
        t = m.group(0)
        if t.startswith(("`", "/*!", "*/")):
            return t
        return ("'<redacted>'" if t[0] in "'\"" else "") + "\n" * t.count("\n")
    masked = _NOISE.sub(repl, text)
    who = r"(?:`[^`]*`|'<redacted>'|[\w.%$-]+)"
    return re.sub(rf"\bDEFINER\s*=\s*{who}(?:\s*@\s*{who})?", "DEFINER=<redacted>", masked, flags=re.I)


@dataclass
class ForeignKey:
    line: int
    columns: tuple
    ref_table: str  # as written, unquoted; may lack the database name
    ref_columns: tuple


@dataclass
class Statement:
    start: int  # first line number
    text: str   # as written, without the delimiter
    kind: str = "other"  # table, alter, index, use, procedure, function, trigger, event, other
    name: str = ""
    has_primary_key: bool = False
    table_like: bool = False  # CREATE TABLE ... LIKE or ... AS SELECT: key unknown
    unique_keys: list = field(default_factory=list)   # column tuples of PRIMARY KEY and UNIQUE keys on whole columns
    foreign_keys: list = field(default_factory=list)  # [ForeignKey]

    @property
    def end(self):
        return self.start + self.text.count("\n")

    @property
    def location(self):
        return self.lines_at(self.start, self.end)

    @staticmethod
    def lines_at(first, last):
        return f"line {first}" if first == last else f"lines {first}-{last}"

    def line_of(self, offset):
        return self.start + self.text.count("\n", 0, offset)

    def excerpt(self, first=None, last=None):
        """Lines first to last on one line, with strings, comments and accounts masked. For evidence."""
        first = first or self.start
        lines = _mask(self.text).split("\n")[first - self.start:(last or first) - self.start + 1]
        return " ".join(" ".join(lines).split())

    @property
    def code(self):
        """The text with strings, comments and quoted names blanked, for keyword matching. Offsets match text."""
        return _blank(self.text, names=True)


def _block_change(text):
    """How many BEGIN and CASE blocks this piece of a stored program opens, minus those it closes."""
    code = re.sub(r"\s+", " ", _blank(text, names=True))
    opened = len(re.findall(r"\bBEGIN\b|(?<!\bEND )\bCASE\b", code, re.I))
    return opened - len(re.findall(r"\bEND\b(?! (?:IF|LOOP|WHILE|REPEAT)\b)", code, re.I))


def _find_end(text, pos, delim):
    """Offset of the next delimiter outside strings, quoted names and comments, or the end of the text.

    Dumps set another DELIMITER around stored programs. Hand-written files may not, and there a ';'
    inside BEGIN ... END does not end the statement.
    """
    program = delim == ";" and _PROGRAM.match(_blank(text[pos:pos + 2000]))
    depth, piece = 0, pos
    for m in re.compile(rf"(?P<delim>{re.escape(delim)})|{_NOISE.pattern}", re.S).finditer(text, pos):
        if not m.group("delim"):
            continue
        if program:
            depth += _block_change(text[piece:m.start()])
            piece = m.end()
        if depth <= 0:
            return m.start()
    return len(text)


def parse(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    stmts, pos, delim, db, line, counted = [], 0, ";", None, 1, 0
    while True:
        gap = _GAP.match(text, pos)
        while gap:
            pos = gap.end()
            gap = _GAP.match(text, pos)
        if pos >= len(text):
            return stmts
        m = _DELIMITER.match(text, pos)
        if m:
            delim, pos = m.group(1), m.end()
            continue
        end = _find_end(text, pos, delim)
        if text[pos:end].strip():
            line += text.count("\n", counted, pos)
            counted = pos
            stmts.append(_classify(Statement(line, text[pos:end].rstrip()), db))
            if stmts[-1].kind == "use":
                db = stmts[-1].name
        pos = end + len(delim)


def _classify(st, db):
    clean = _blank(st.text)
    m = _USE.match(clean)
    if m:
        st.kind, st.name = "use", m.group(1).strip("`")
        return st
    m = _TABLE.match(clean)
    if m and not m.group(1):
        st.kind, st.name, rest = "table", _qualify(unquote(m.group(2)), db), m.group(3)
        st.table_like = not rest.startswith("(") or bool(re.match(r"^\(?\s*LIKE\b", rest, re.I))
        if not st.table_like:
            _keys(st, clean, m.start(3) + 1)
        return st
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
    m = _PROGRAM.match(clean)
    if m:
        st.kind, st.name = m.group(1).lower(), _qualify(unquote(m.group(2)), db)
    return st


def _qualify(name, db):
    return name if "." in name or not db else f"{db}.{name}"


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
    """Fill has_primary_key, unique_keys and foreign_keys from the comma-separated items that start at offset base."""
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
                st.foreign_keys.append(ForeignKey(st.line_of(start), cols, unquote(m.group(2)), ref))
            continue
        if _PRIMARY.match(item):
            st.has_primary_key = True  # also when it covers a column prefix, which _key_columns skips
        m = _UNIQUE.match(item)
        cols = _key_columns(m.group(1)) if m else None
        if not m and item and not _NOT_COLUMN.match(item):
            col = re.match(r"^(`[^`]+`|\w+)\s+(.*)$", item, re.S)
            spec = re.sub(r"`[^`]*`", "", col.group(2)) if col else ""
            if _INLINE_UNIQUE.search(spec):
                cols = (col.group(1).strip("`").lower(),)
                if re.search(r"\bKEY\b", re.sub(r"\bUNIQUE\s+KEY\b", "", spec, flags=re.I), re.I):
                    st.has_primary_key = True
        if cols:
            st.unique_keys.append(cols)
