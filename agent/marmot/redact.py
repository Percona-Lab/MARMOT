"""Redact secrets, hostnames and IP addresses from evidence excerpts (agent/FORMATS.md)."""
import re

SECRET_SEGMENTS = {"password", "passwd", "secret", "auth", "token", "key"}
_IP = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_HOST = re.compile(r"\b(?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.){2,}[A-Za-z]{2,}\b")


def is_secret_option(name):
    """True when a name segment (split on '_' and '-') is one of SECRET_SEGMENTS.

    Matching whole segments redacts wsrep_sst_auth and ssl-key but keeps
    default_authentication_plugin, whose value is the evidence for a finding.
    """
    return any(seg in SECRET_SEGMENTS for seg in re.split(r"[-_]", name.lower()))


class Redactor:
    """Keeps placeholders stable within one report: the same IP is always <ip-1>."""

    def __init__(self):
        self.ips, self.hosts = {}, {}

    def _sub(self, table, prefix, m):
        return table.setdefault(m.group(0), f"<{prefix}-{len(table) + 1}>")

    def text(self, s):
        s = _IP.sub(lambda m: self._sub(self.ips, "ip", m), s)
        return _HOST.sub(lambda m: self._sub(self.hosts, "host", m), s)

    def option_line(self, name, raw):
        if is_secret_option(name) and "=" in raw:
            raw = raw.split("=", 1)[0] + "=<redacted>"
        return self.text(raw.strip())
