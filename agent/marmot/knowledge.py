"""Load knowledge/breaking-changes.json and answer questions about it."""
import json
import re

from . import paths

_SEV = ["blocker", "high", "medium", "low", "info"]


def load(path=paths.KNOWLEDGE):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def version_tuple(v, latest_if_short=True):
    """'8.4' -> (8, 4, inf) when latest_if_short, '8.4.11-11' -> (8, 4, 11)."""
    m = re.match(r"^(\d+)\.(\d+)(?:\.(\d+))?", v or "")
    if not m:
        return None
    patch = m.group(3)
    if patch is None:
        return (int(m.group(1)), int(m.group(2)), float("inf") if latest_if_short else 0)
    return (int(m.group(1)), int(m.group(2)), int(patch))


def applies(entry, product, target_version):
    if product not in entry["products"]:
        return False
    rng = entry.get("applies_to_target")
    if not rng:
        return True
    t = version_tuple(target_version)
    if t is None:
        return True
    if "from" in rng and t < version_tuple(rng["from"]):
        return False
    if "before" in rng and t >= version_tuple(rng["before"]):
        return False
    return True


def citation(source, section=None):
    c = {"url": source["url"], "title": source["title"], "source": source["source"], "verified_on": source["verified_on"]}
    if section:
        c["section"] = section
    if c["source"] not in ("percona", "upstream"):
        raise ValueError(f"{source['url']}: only percona and upstream sources can be cited in reports")
    return c


def source_by_url(doc, url):
    for e in doc["entries"]:
        for s in e["sources"]:
            if s["url"] == url:
                return s
    raise KeyError(url)


def max_severity(sevs):
    sevs = [s for s in sevs if s in _SEV]
    return min(sevs, key=_SEV.index) if sevs else None
