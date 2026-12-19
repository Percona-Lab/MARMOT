"""MARMOT check engine.

check(request, base_dir) reads the inputs named in a request (agent/FORMATS.md),
runs the implemented checks against knowledge/breaking-changes.json, and returns a
report that matches agent/schema/report.schema.json.

Rules this module enforces:
- No citation, no finding. Every finding, step and not-checked fact cites sources
  from the knowledge file, which are verified with percona-dk.
- A check whose inputs are missing, or that is not implemented yet, is listed under
  not_checked. MARMOT never guesses.
"""
import datetime
import json
import os

from . import knowledge, mycnf, paths, schema
from .redact import Redactor

IMPLEMENTED = {"config.removed-variable"}
CATEGORY = {"config", "auth", "replication", "cluster", "schema", "backup", "version", "tooling"}

CHECKLIST = "https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html"
SHELL_UPGRADE = "https://dev.mysql.com/doc/mysql-shell/8.4/en/mysql-shell-utilities-upgrade.html"
COMPAT = "https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html"

REMOVED_IMPACT = ("If a removed option is still in the configuration file, the first 8.4 start aborts with an "
                  "unknown variable error after the data directory has already been upgraded. The 8.0 server can "
                  "no longer start that data directory, so going back means restoring a backup.")
INPUT_LABEL = {"mycnf": "my.cnf", "schema_ddl": "schema DDL", "show_variables": "SHOW VARIABLES",
               "show_global_status": "SHOW GLOBAL STATUS", "pt_summary": "pt-summary",
               "pt_mysql_summary": "pt-mysql-summary", "upgrade_checker_json": "the MySQL Shell Upgrade Checker JSON report"}


class RequestError(ValueError):
    """The request or one of its inputs cannot be used."""


def _load_schema(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def read_inputs(request, base_dir):
    """Return {kind: [(label, text), ...]} for every input in the request."""
    got = {}
    for i, inp in enumerate(request["inputs"]):
        if "content" in inp:
            label, text = inp.get("path") or f"input {i + 1}", inp["content"]
        else:
            path = inp["path"] if os.path.isabs(inp["path"]) else os.path.join(base_dir, inp["path"])
            try:
                with open(path, encoding="utf-8") as fh:
                    text = fh.read()
            except OSError as exc:
                raise RequestError(f"cannot read input {inp['path']}: {exc.strerror}") from None
            label = os.path.basename(inp["path"])
        if inp["kind"] == "schema_ddl" and "insert into" in text.lower():
            raise RequestError(f"{label}: schema DDL must not contain INSERT statements. Dump with --no-data.")
        got.setdefault(inp["kind"], []).append((label, text))
    return got


def _removed_variable(doc, entries, files, red):
    """config.removed-variable: options removed in 8.4 that are still in a server option group."""
    by_name, by_prefix = {}, []
    for e in entries:
        for n in e["detect"].get("option_names", []):
            by_name[mycnf.normalize(n)] = e
        for p in e["detect"].get("option_prefixes", []):
            by_prefix.append((mycnf.normalize(p), e))
    checklist = knowledge.citation(knowledge.source_by_url(doc, CHECKLIST))
    found = []
    for label, parsed in files:
        for opt in parsed.server_options():
            e = by_name.get(opt.key) or next((e for p, e in by_prefix if opt.key.startswith(p)), None)
            if not e:
                continue
            cites = [knowledge.citation(s) for s in e["sources"]]
            if CHECKLIST not in {c["url"] for c in cites}:
                cites.append(checklist)  # the impact statement comes from the checklist
            action = e["action"]
            location = f"line {opt.line}" if len(files) == 1 else f"{label} line {opt.line}"
            title = e["title"] if e["detect"].get("option_names") else f"{opt.name} is removed in 8.4"
            found.append({
                "check_id": "config.removed-variable", "category": "config", "severity": e["severity"],
                "title": title,
                "evidence": [{"input": "mycnf", "location": location, "excerpt": red.option_line(opt.name, opt.raw)}],
                "impact": REMOVED_IMPACT, "action": action, "citations": cites,
            })
    return found


def _not_checked(doc, product, target, kinds, ran, extra):
    out, seen = [], set()
    for e in doc["entries"]:
        cid = e["check_id"]
        if cid in ran or cid in seen or not knowledge.applies(e, product, target):
            continue
        seen.add(cid)
        needs = [k for k in e["detect"]["inputs"] if k != "request"]
        missing = [k for k in needs if k not in kinds]
        if cid in IMPLEMENTED:
            reason = f"Needs {', '.join(INPUT_LABEL[k] for k in needs)}."
        elif not needs:
            reason = "No MARMOT input covers this. Review it by hand: " + e["action"]
        elif missing and len(missing) == len(needs):
            reason = f"Not implemented in this version of MARMOT, and would need {' or '.join(INPUT_LABEL[k] for k in needs)}."
        else:
            reason = "Not implemented in this version of MARMOT."
        item = {"check_id": cid, "reason": reason, "needs": needs}
        if not needs:
            item["citations"] = [knowledge.citation(s) for s in e["sources"] if s["source"] in ("percona", "upstream")]
        out.append(item)
    return out + extra


def _steps(doc, request, findings):
    cite = lambda url: knowledge.citation(knowledge.source_by_url(doc, url))
    plan, order = [], 1
    removed = [f["id"] for f in findings if f["check_id"] == "config.removed-variable"]
    if removed:
        plan.append({"order": order, "phase": "pre", "title": "Remove options that no longer exist in 8.4 from the configuration file",
                     "detail": "Edit every server option group on every server before the first 8.4 start.",
                     "citations": [cite(CHECKLIST), cite(COMPAT)], "related_findings": removed})
        order += 1
    plan.append({"order": order, "phase": "pre", "title": "Run the MySQL Shell upgrade checker with --config-path",
                 "detail": "Install percona-mysql-shell 8.4 first. Without --config-path the checker does not check the configuration file. Pass its JSON report to MARMOT as upgrade_checker_json.",
                 "commands": [{"type": "shell", "text": "mysqlsh -- util check-for-server-upgrade root@localhost:3306 --target-version=8.4 --config-path=/etc/my.cnf --output-format=JSON"}],
                 "citations": [cite(CHECKLIST), cite(SHELL_UPGRADE)]})
    order += 1
    plan.append({"order": order, "phase": "upgrade", "title": "Validate the configuration with the 8.4 mysqld before the first start",
                 "detail": "The command checks the options without touching the data directory and exits non-zero on an unknown variable. RPM packages do not start the server, so run it after installing them. DEB packages start the server during install, so validate on a staging host first.",
                 "commands": [{"type": "shell", "text": "sudo mysqld --validate-config --user=mysql"}],
                 "citations": [cite(CHECKLIST)]})
    backup_cites = [cite(COMPAT), cite(CHECKLIST)]
    backup = {
        "required_pxb_series": {"before_upgrade": "8.0", "after_upgrade": "8.4", "citations": backup_cites},
        "steps": [
            {"order": 1, "phase": "pre", "title": "Take a full backup with Percona XtraBackup 8.0 before the upgrade",
             "detail": "Install percona-xtrabackup-80 from the pxb-80 repository. xtrabackup reads the server settings from the configuration file. Use an empty target directory, then rehearse the restore.",
             "commands": [{"type": "shell", "text": "sudo xtrabackup --backup --target-dir=/data/backups/ps-8.0"}],
             "citations": [cite(CHECKLIST)]},
            {"order": 2, "phase": "post", "title": "Take a new full backup with Percona XtraBackup 8.4 after the upgrade",
             "detail": "PXB 8.4 backs up 8.4 servers only. Install percona-xtrabackup-84 from the pxb-84 repository and write to an empty target directory.",
             "commands": [{"type": "shell", "text": "sudo xtrabackup --backup --target-dir=/data/backups/ps-8.4"}],
             "citations": backup_cites},
        ],
    }
    rollback = [{"order": 1, "phase": "rollback", "title": "Restore the 8.0 backup to go back",
                 "detail": "After the first 8.4 start has upgraded the data directory, the 8.0 server cannot start it. Going back means restoring the backup taken with XtraBackup 8.0.",
                 "citations": [cite(CHECKLIST)], "related_findings": removed or None}]
    if not removed:
        del rollback[0]["related_findings"]
    return plan, backup, rollback


def check(request, base_dir=".", doc=None, now=None):
    """Run MARMOT on a request dict. Raises RequestError for unusable input."""
    req_schema = _load_schema(paths.REQUEST_SCHEMA)
    errs = schema.errors(request, req_schema)
    if errs:
        raise RequestError("request does not match request.schema.json: " + "; ".join(errs[:5]))
    doc = doc or knowledge.load()
    product, target = request["product"], request.get("target_version", "8.4")
    inputs = read_inputs(request, base_dir)
    kinds = set(inputs)
    red = Redactor()

    findings, ran, extra_nc = [], set(), []
    entries = [e for e in doc["entries"] if e["check_id"] == "config.removed-variable" and knowledge.applies(e, product, target)]
    if "mycnf" in kinds and entries:
        files = [(label, mycnf.parse(text)) for label, text in inputs["mycnf"]]
        findings += _removed_variable(doc, entries, files, red)
        ran.add("config.removed-variable")
        includes = [(label, n, raw) for label, p in files for n, raw in p.includes]
        if includes:
            where = "; ".join(f"{label} line {n}: {red.text(raw)}" for label, n, raw in includes)
            extra_nc.append({"check_id": "config.included-files", "needs": ["mycnf"],
                             "reason": f"The configuration includes other files that were not provided ({where}). Pass each included file as another mycnf input."})
    for i, f in enumerate(findings, 1):
        f["id"] = f"F{i}"
        assert f["citations"], "no citation, no finding"
        assert f["category"] in CATEGORY

    plan, backup, rollback = _steps(doc, request, findings)
    echo = {k: request[k] for k in ("product", "source_version", "target_version", "pxb_version", "topology") if k in request}
    echo.setdefault("target_version", target)
    echo["inputs_received"] = sorted(kinds)
    report = {
        "marmot_report_version": "0.1",
        "generated_at": (now or datetime.datetime.now(datetime.timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "request": echo,
        "overall_risk": knowledge.max_severity([f["severity"] for f in findings]) or "none_found",
        "findings": [{k: f[k] for k in ("id", "check_id", "category", "severity", "title", "evidence", "impact", "action", "citations")} for f in findings],
        "not_checked": _not_checked(doc, product, target, kinds, ran, extra_nc),
        "upgrade_plan": plan,
        "rollback": rollback,
        "backup": backup,
    }
    rep_errs = schema.errors(report, _load_schema(paths.REPORT_SCHEMA))
    if rep_errs:
        raise AssertionError("engine produced an invalid report: " + "; ".join(rep_errs[:5]))
    return report
