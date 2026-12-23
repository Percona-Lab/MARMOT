"""Render knowledge/breaking-changes.md from breaking-changes.json.

Usage:
  python3 knowledge/render.py          write breaking-changes.md
  python3 knowledge/render.py --check  exit 1 if breaking-changes.md is out of date

Standard library only. The JSON file is the source of truth: edit it, then run this.
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SEV = ["blocker", "high", "medium", "low", "info"]
PRODUCT = {"ps": "PS", "pxc": "PXC", "pxb": "PXB"}


def cell(text):
    return str(text).replace("|", "\\|")


def render(doc):
    out = [
        "# Breaking changes, 8.0 to 8.4",
        "",
        "Generated from [breaking-changes.json](breaking-changes.json) by `python3 knowledge/render.py`. Do not edit by hand.",
        "",
        f"Every source was checked with percona-dk on {doc['verified_on']}. Sources marked upstream are the MySQL manual, used where Percona docs defer to it.",
        "",
        "`use` says how MARMOT uses an entry: `finding` entries become report findings when the inputs show the problem; `plan` entries shape the upgrade plan or the not-checked list.",
        "",
    ]
    by_check = {}
    for e in doc["entries"]:
        by_check.setdefault(e["check_id"], []).append(e)
    out += ["## Checks", "", "| Check | Entries | Severity | Use | Products |", "|-------|---------|----------|-----|----------|"]
    for cid, es in sorted(by_check.items()):
        sevs = sorted({e["severity"] for e in es}, key=SEV.index)
        prods = sorted({p for e in es for p in e["products"]}, key=list(PRODUCT).index)
        out.append(f"| [`{cid}`](#{cid.replace('.', '')}) | {len(es)} | {', '.join(sevs)} | {', '.join(sorted({e['use'] for e in es}))} | {', '.join(PRODUCT[p] for p in prods)} |")
    for cid, es in sorted(by_check.items()):
        out += ["", f"## {cid}", ""]
        if len(es) > 1 and all(set(e["detect"]) <= {"inputs", "option_names", "option_prefixes"} and "applies_to_target" not in e for e in es):
            first = es[0]
            out += [f"Inputs: {', '.join('`' + i + '`' for i in first['detect']['inputs'])}. Action for every row: {first['action'].split(',')[0].rstrip('.')}, and use the replacement if there is one.", "",
                    "| Option | Replacement | Severity | Sources |", "|--------|-------------|----------|---------|"]
            for e in es:
                srcs = ", ".join(f"[{s['title']}]({s['url']})" for s in e["sources"])
                names = e["detect"].get("option_names", []) + [p + "*" for p in e["detect"].get("option_prefixes", [])]
                out.append(f"| {', '.join('`' + n + '`' for n in names)} | {cell(e['replacement'] or 'None listed')} | {e['severity']} | {srcs} |")
            continue
        for e in es:
            out += [f"### {e['title']}", ""]
            meta = [f"**Severity:** {e['severity']}", f"**Use:** {e['use']}",
                    f"**Products:** {', '.join(PRODUCT[p] for p in e['products'])}"]
            t = e.get("applies_to_target")
            if t:
                rng = []
                if "from" in t:
                    rng.append(f"from {t['from']}")
                if "before" in t:
                    rng.append(f"before {t['before']}")
                meta.append(f"**Target:** {' and '.join(rng)}")
            ins = e["detect"]["inputs"]
            meta.append(f"**Inputs:** {', '.join('`' + i + '`' for i in ins) if ins else 'none (manual review)'}")
            out += ["- " + " | ".join(meta)]
            if e["replacement"]:
                out.append(f"- **Replacement:** {e['replacement']}")
            out.append(f"- **Action:** {e['action']}")
            srcs = ", ".join(f"[{s['title']}]({s['url']})" + (" (upstream)" if s["source"] == "upstream" else "") for s in e["sources"])
            out += [f"- **Sources:** {srcs}", ""]
        if out[-1] == "":
            out.pop()
    out += ["", "## Watch list", "", "Items that MARMOT does not check yet, or where the docs disagree. `unverified` means not confirmed in Percona docs or release notes.", ""]
    for w in doc["watch"]:
        status = w["status"] + (f" {w['verified_on']}" if w.get("verified_on") else "")
        srcs = ", ".join(f"[{s['title']}]({s['url']})" for s in w["sources"])
        out += [f"### {w['title']}", "", f"- **Status:** {status}", f"- **Note:** {w['note']}", f"- **Sources:** {srcs}", ""]
    return "\n".join(out).rstrip("\n") + "\n"


def main():
    with open(os.path.join(HERE, "breaking-changes.json"), encoding="utf-8") as fh:
        doc = json.load(fh)
    md = render(doc)
    path = os.path.join(HERE, "breaking-changes.md")
    if "--check" in sys.argv:
        current = ""
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                current = fh.read()
        if current != md:
            print("breaking-changes.md is out of date. Run: python3 knowledge/render.py")
            sys.exit(1)
        print("breaking-changes.md is up to date")
        return
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(md)
    print("wrote", path)


if __name__ == "__main__":
    main()
