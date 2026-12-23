"""Redact secrets, hostnames and IP addresses from evidence excerpts (agent/FORMATS.md).

SQL excerpts are masked earlier, in ddl.Statement.excerpt: every string literal goes, because it
can hold a password or a host.
"""
import ipaddress
import re

SECRET_SEGMENTS = {"password", "passwd", "passphrase", "pwd", "secret", "credential", "credentials", "auth", "token", "key"}
HOST_SEGMENTS = {"host", "hostname", "address", "whitelist", "allowlist"}
_IP = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_IPV6 = re.compile(r"(?<![\w:.])[0-9A-Fa-f:]*:[0-9A-Fa-f:]*:[0-9A-Fa-f:]*(?:(?:\d{1,3}\.){3}\d{1,3})?(?![\w:])")
_HOST = re.compile(r"\b(?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.){2,}[A-Za-z]{2,}\b")


def _has_segment(name, wanted):
    return any(seg in wanted for seg in re.split(r"[-_]", name.lower()))


def is_secret_option(name):
    """True when a name segment (split on '_' and '-') is one of SECRET_SEGMENTS.

    Matching whole segments redacts wsrep_sst_auth and ssl-key but keeps
    default_authentication_plugin, whose value is the evidence for a finding.
    """
    return _has_segment(name, SECRET_SEGMENTS)


def is_host_option(name):
    """True for options whose value names hosts, such as group_replication_ip_whitelist.

    skip-host-cache and host_cache_size have no host in their value.
    """
    return _has_segment(name, HOST_SEGMENTS) and "cache" not in name.lower()


class Redactor:
    """Keeps placeholders stable within one report: the same IP is always <ip-1>."""

    def __init__(self):
        self.ips, self.hosts = {}, {}

    def _sub(self, table, prefix, m):
        return table.setdefault(m.group(0), f"<{prefix}-{len(table) + 1}>")

    def _ipv6(self, m):
        try:
            ipaddress.IPv6Address(m.group(0))
        except ValueError:  # a time such as 12:30:45
            return m.group(0)
        return self._sub(self.ips, "ip", m)

    def text(self, s):
        s = _IPV6.sub(self._ipv6, s)
        s = _IP.sub(lambda m: self._sub(self.ips, "ip", m), s)
        return _HOST.sub(lambda m: self._sub(self.hosts, "host", m), s)

    def option_line(self, name, raw):
        """An option line, or a SHOW VARIABLES row with a tab or the boxed format."""
        if is_secret_option(name) or is_host_option(name):
            if "=" in raw:
                raw = raw.split("=", 1)[0] + "=<redacted>"
            elif raw.strip().lower() != name.strip().lower():  # a bare option has no value to hide
                raw = f"{name} <redacted>"
        return self.text(raw.replace("\t", " ").strip())
