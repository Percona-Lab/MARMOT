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
import codecs
import datetime
import json
import os
import re

from . import checks, ddl, knowledge, mycnf, paths, schema, showvars
from .checks import BREAKING, CHECKLIST, COMPAT, COMPONENTS, DEFAULTS, PXC_8411, PXC_8413, PXC_UPGRADE
from .redact import Redactor

IMPLEMENTED = set(checks.NEEDS)
CATEGORY = {"config", "auth", "replication", "cluster", "schema", "backup", "version", "tooling"}

SHELL_UPGRADE = "https://dev.mysql.com/doc/mysql-shell/8.4/en/mysql-shell-utilities-upgrade.html"
AUTH_METHODS = "https://docs.percona.com/percona-server/8.4/authentication-methods.html"
STRATEGIES = "https://docs.percona.com/percona-server/8.4/upgrade-strategies.html"
SERVER_VARS = "https://dev.mysql.com/doc/refman/8.4/en/server-system-variables.html"
INNODB_VARS = "https://dev.mysql.com/doc/refman/8.4/en/innodb-parameters.html"
# Checks whose knowledge entry always becomes a plan step, so they never go to not_checked.
ALWAYS_PLANNED = {"upgrade.slow-shutdown"}
INPUT_LABEL = {"request": "source_version in the request", "mycnf": "my.cnf", "schema_ddl": "schema DDL", "show_variables": "SHOW VARIABLES",
               "show_global_status": "SHOW GLOBAL STATUS", "pt_summary": "pt-summary",
               "pt_mysql_summary": "pt-mysql-summary", "upgrade_checker_json": "the MySQL Shell Upgrade Checker JSON report"}


class RequestError(ValueError):
    """The request or one of its inputs cannot be used."""


def _load_schema(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def decode(data):
    """Text from file bytes: UTF-8 or UTF-16 with a byte order mark, UTF-8, else Latin-1 (never fails).

    Windows editors and PowerShell add byte order marks. Option names and SQL keywords are ASCII, so
    Latin-1 is a safe fallback for comments and strings in another encoding.
    """
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def read_inputs(request, base_dir):
    """Return {kind: [(label, text), ...]} for every input in the request."""
    got = {}
    for i, inp in enumerate(request["inputs"]):
        if "content" in inp:
            label, text = inp.get("path") or f"input {i + 1}", inp["content"].lstrip("\ufeff")
        else:
            path = inp["path"] if os.path.isabs(inp["path"]) else os.path.join(base_dir, inp["path"])
            try:
                with open(path, "rb") as fh:
                    text = decode(fh.read())
            except (OSError, ValueError) as exc:  # ValueError: a null byte in the path
                raise RequestError(f"cannot read input {inp['path']!r}: {getattr(exc, 'strerror', None) or exc}") from None
            label = os.path.basename(inp["path"])
        if inp["kind"] == "schema_ddl":
            rows = [st for st in ddl.parse(text) if st.kind == "other" and re.match(r"\s*(?:INSERT|REPLACE)\b", st.code, re.I)]
            if rows:
                raise RequestError(f"{label} line {rows[0].start}: schema DDL must not contain row data (INSERT or REPLACE statements). Dump with --no-data.")
        got.setdefault(inp["kind"], []).append((label, text))
    return got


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
            req = checks.NEEDS[cid]
            joiner = " or " if isinstance(req, tuple) else " and "
            needs = [k for k in req if k != "request"]
            reason = f"Needs {joiner.join(INPUT_LABEL[k] for k in req)}."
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


def _steps(doc, request, findings, extra_plan=()):
    cite = lambda url: knowledge.citation(knowledge.source_by_url(doc, url))
    ids = lambda *cids: [f["id"] for f in findings if f["check_id"] in cids]
    plan, order = [], 1

    def add(step):
        nonlocal order
        step["order"] = order
        plan.append(step)
        order += 1

    if ids("version.minimum-source"):
        add({"phase": "pre", "title": "Upgrade every node to the latest PXC 8.0 release",
             "detail": "The PXC upgrade guide asks for the latest 8.0 release before the upgrade to 8.4.",
             "citations": [cite(PXC_UPGRADE)], "related_findings": ids("version.minimum-source")})
    removed = ids("config.removed-variable")
    stops_start = [f["id"] for f in findings if f["id"] in removed and f["severity"] == "blocker"]
    if removed:
        add({"phase": "pre", "title": "Remove options that no longer exist in 8.4 from the configuration file",
             "detail": "Edit every server option group on every server before the first 8.4 start.",
             "citations": [cite(CHECKLIST), cite(COMPAT)], "related_findings": removed})
    keyfile = [f["id"] for f in findings if f["check_id"] == "config.keyring-plugin" and "keyring_file" in f["title"]]
    if keyfile:
        add({"phase": "pre", "title": "Migrate the keys from the keyring_file plugin to component_keyring_file on 8.0",
             "detail": "Use a keyring migration server while the server still runs 8.0, load the component through the manifest, and remove the plugin options. This cannot be fixed after the upgrade. Rehearse on staging and back up the keyring file and data directory first.",
             "citations": [cite(COMPONENTS)], "related_findings": keyfile})
    masking = ids("config.plugin-to-component")
    if masking:
        add({"phase": "pre", "title": "Move from the data_masking plugin to component_masking_functions on 8.0",
             "detail": "Percona advises this transition in the 8.0 series, before the upgrade. Test it in staging.",
             "citations": [cite(COMPONENTS)], "related_findings": masking})
    if ids("auth.native-password-disabled"):
        add({"phase": "pre", "title": "Inventory accounts that use mysql_native_password",
             "detail": "Identify the accounts and applications that use mysql_native_password, check that their drivers support caching_sha2_password and TLS, and plan the migration before the upgrade.",
             "citations": [cite(BREAKING), cite(AUTH_METHODS)], "related_findings": ids("auth.native-password-disabled")})
    if ids("replication.legacy-syntax"):
        add({"phase": "pre", "title": "Replace removed replication statements in stored programs",
             "detail": "Do this on 8.0: a stored program with a removed statement stops the data dictionary upgrade. Replace only the replication statements with their SOURCE/REPLICA equivalents. Leave identifiers, the REPLICATION SLAVE privilege and the slave_* system tables untouched. Review scripts, automation and runbooks by hand too: they are not MARMOT inputs.",
             "citations": [cite(BREAKING), cite(COMPAT)], "related_findings": ids("replication.legacy-syntax")})
    pk = ids("cluster.strict-mode-primary-key", "cluster.pk-ddl-blocked")
    if pk:
        add({"phase": "pre", "title": "Add primary keys to tables that have none",
             "detail": "Choose each key with the application team. Add the keys while the cluster still runs 8.0, and do not target a PXC release from 8.4.11 up to 8.4.13 while tables without a primary key remain.",
             "citations": [cite(PXC_8413), cite(PXC_8411)], "related_findings": pk})
    fks = ids("schema.fk-non-standard-key")
    if fks:
        add({"phase": "pre", "title": "Fix foreign keys that reference non-unique or partial keys",
             "detail": "Where the parent data is unique, add a UNIQUE key on the referenced columns, or point the foreign key at the "
                       "parent's primary key. Choose with the application team. Foreign keys left as they are cannot be created "
                       "again on 8.4, for example when a dump is reloaded, unless restrict_fk_on_non_standard_key is OFF.",
             "citations": [cite(BREAKING), cite(SERVER_VARS)], "related_findings": fks})
    add({"phase": "pre", "title": "Run the MySQL Shell upgrade checker with --config-path",
                 "detail": "Install percona-mysql-shell 8.4 first. Without --config-path the checker does not check the configuration file. Pass its JSON report to MARMOT as upgrade_checker_json.",
                 "commands": [{"type": "shell", "text": "mysqlsh -- util check-for-server-upgrade root@localhost:3306 --target-version=8.4 --config-path=/etc/my.cnf --output-format=JSON"}],
                 "citations": [cite(CHECKLIST), cite(SHELL_UPGRADE)]})
    each = " On PXC, do this on each node as you upgrade it." if request["product"] == "pxc" else ""
    add({"phase": "upgrade", "title": "Flush dirty pages, then stop 8.0 with a slow shutdown",
         "detail": "Set innodb_fast_shutdown=0 before stopping 8.0, so InnoDB does a full purge and change buffer merge. "
                   "Percona lists this as a prerequisite for an in-place upgrade, and the MySQL manual advises it before "
                   "upgrading between major releases. A slow shutdown of a server with many dirty pages and a large redo log "
                   "can take a long time, and all of it is downtime. To shorten it, flush dirty pages first while the server "
                   "still serves traffic: lower innodb_max_dirty_pages_pct in steps, for example 80, then 60, and so on down to "
                   "1, and wait for Innodb_buffer_pool_pages_dirty to fall after each step. Below innodb_max_dirty_pages_pct_lwm, "
                   "the server lowers that variable too and warns about it. Flushing adds write I/O, so expect slower queries "
                   "while it runs. If you postpone the shutdown, set the old values back: SET GLOBAL changes last until the "
                   "restart." + each,
         "commands": [{"type": "sql", "text": "SET GLOBAL innodb_max_dirty_pages_pct = 80;"},
                      {"type": "sql", "text": "SHOW GLOBAL STATUS LIKE 'Innodb_buffer_pool_pages_dirty';"},
                      {"type": "sql", "text": "SET GLOBAL innodb_max_dirty_pages_pct = 1;"},
                      {"type": "sql", "text": "SHOW GLOBAL STATUS LIKE 'Innodb_buffer_pool_pages_dirty';"},
                      {"type": "sql", "text": "SET GLOBAL innodb_fast_shutdown = 0;"},
                      {"type": "shell", "text": "sudo systemctl stop mysql"}],
         "citations": [cite(STRATEGIES), cite(INNODB_VARS)]})
    add({"phase": "upgrade", "title": "Validate the configuration with the 8.4 mysqld before the first start",
                 "detail": "The command checks the options without touching the data directory and exits non-zero on an unknown variable. RPM packages do not start the server, so run it after installing them. DEB packages start the server during install, so validate on a staging host first.",
                 "commands": [{"type": "shell", "text": "sudo mysqld --validate-config --user=mysql"}],
                 "citations": [cite(CHECKLIST)]})
    vault = [f["id"] for f in findings if f["check_id"] == "config.keyring-plugin" and "keyring_vault" in f["title"]]
    if vault:
        add({"phase": "post", "title": "Move from the keyring_vault plugin to component_keyring_vault",
             "detail": "Convert the keyring_vault_config file to the component's JSON format, load the component, and verify that encrypted data stays readable. Test in staging first.",
             "citations": [cite(COMPONENTS)], "related_findings": vault})
    for step in extra_plan:
        add(dict(step))
    tuning = ids("config.new-defaults", "config.old-default-override")
    if tuning:
        add({"phase": "post", "title": "Re-evaluate the configuration with the 8.4 defaults",
             "detail": "Benchmark the workload on 8.4 against an 8.0 baseline. Remove overrides that only reassert 8.0 defaults unless a benchmark shows they help, and change one variable at a time.",
             "citations": [cite(DEFAULTS)], "related_findings": tuning})
    backup_cites = [cite(COMPAT), cite(CHECKLIST)]
    backup = {
        "required_pxb_series": {"before_upgrade": "8.0", "after_upgrade": "8.4", "citations": backup_cites},
        "steps": [
            {"order": 1, "phase": "pre", "title": "Take a full backup with Percona XtraBackup 8.0 before the upgrade",
             "detail": "Install percona-xtrabackup-80 from the pxb-80 repository. xtrabackup reads the server settings from the configuration file. Use an empty target directory, then rehearse the restore.",
             "commands": [{"type": "shell", "text": "sudo xtrabackup --backup --target-dir=/data/backups/" + request["product"] + "-8.0"}],
             "citations": [cite(CHECKLIST)]},
            {"order": 2, "phase": "post", "title": "Take a new full backup with Percona XtraBackup 8.4 after the upgrade",
             "detail": "PXB 8.4 backs up 8.4 servers only. Install percona-xtrabackup-84 from the pxb-84 repository and write to an empty target directory.",
             "commands": [{"type": "shell", "text": "sudo xtrabackup --backup --target-dir=/data/backups/" + request["product"] + "-8.4"}],
             "citations": backup_cites},
        ],
    }
    rollback = [{"order": 1, "phase": "rollback", "title": "Restore the 8.0 backup to go back",
                 "detail": "After the first 8.4 start has upgraded the data directory, the 8.0 server cannot start it. Going back means restoring the backup taken with XtraBackup 8.0.",
                 "citations": [cite(CHECKLIST)], "related_findings": stops_start or None}]
    if not stops_start:
        del rollback[0]["related_findings"]
    return plan, backup, rollback


def _missing_includes(parsed):
    """Include directives whose files were not passed as mycnf inputs.

    '!include FILE' is covered when another mycnf input has the same file name. MARMOT cannot list an
    '!includedir' directory offline, so it is covered when any other mycnf input was passed.
    """
    missing = []
    for i, (label, p) in enumerate(parsed):
        others = [os.path.basename(str(lb)) for j, (lb, _) in enumerate(parsed) if j != i]
        for n, raw in p.includes:
            directive, _, target = raw.partition(" ")
            target = target.strip()
            if directive == "!includedir":
                covered = bool(others)
            else:
                covered = os.path.basename(target) in others
            if not covered:
                missing.append((label, n, raw))
    return missing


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

    ctx = checks.Context(doc, product, target, request, red)
    ctx.mycnf = [(label, mycnf.parse(text)) for label, text in inputs.get("mycnf", [])]
    ctx.showvars = [(label, showvars.parse(text)) for label, text in inputs.get("show_variables", [])]
    ctx.ddl = [(label, ddl.parse(text)) for label, text in inputs.get("schema_ddl", [])]

    findings, ran = [], set()
    for cid, run in checks.CHECKS:
        req = checks.NEEDS[cid]
        avail = kinds | {"request"} if request.get("source_version") else kinds
        have = any(k in avail for k in req) if isinstance(req, tuple) else all(k in avail for k in req)
        if not have or not ctx.entries(cid):
            continue
        findings += run(ctx)
        ran.add(cid)
        if cid == "cluster.strict-mode-primary-key" and ctx.entries("cluster.pk-ddl-blocked"):
            ran.add("cluster.pk-ddl-blocked")
    ran |= ALWAYS_PLANNED
    sev_order = ["blocker", "high", "medium", "low", "info"]
    findings.sort(key=lambda f: sev_order.index(f["severity"]))
    extra_nc = list(ctx.notes)
    missing = _missing_includes(ctx.mycnf)
    if missing:
        where = "; ".join(f"{label} line {n}: {red.text(raw)}" for label, n, raw in missing)
        extra_nc.append({"check_id": "config.included-files", "needs": ["mycnf"],
                         "reason": f"The configuration includes other files that were not provided ({where}). Pass each included file as another mycnf input."})
    for i, f in enumerate(findings, 1):
        f["id"] = f"F{i}"
        assert f["citations"], "no citation, no finding"
        assert f["category"] in CATEGORY

    plan, backup, rollback = _steps(doc, request, findings, ctx.plan)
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
