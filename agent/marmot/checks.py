"""MARMOT checks. Each check reads the parsed inputs and returns findings.

Every fact a finding states comes from knowledge/breaking-changes.json and the
Percona pages it cites (verified with percona-dk). Impact and action wording that
is not in the knowledge file follows those pages, and the page is cited.
"""
import re
from dataclasses import dataclass, field

from . import knowledge, mycnf

CHECKLIST = "https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html"
COMPAT = "https://docs.percona.com/percona-server/8.4/8.4-compatibility-and-removed-items.html"
BREAKING = "https://docs.percona.com/percona-server/8.4/8.4-breaking-changes.html"
DEFAULTS = "https://docs.percona.com/percona-server/8.4/8.4-defaults-and-tuning.html"
PXC_8411 = "https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.11-11.html"
PXC_8413 = "https://docs.percona.com/percona-xtradb-cluster/8.4/release-notes/8.4.13-13.html"
COMPONENTS = "https://docs.percona.com/percona-server/8.4/upgrade-components.html"
SHELL_CHECKER = "https://dev.mysql.com/doc/mysql-shell/8.4/en/mysql-shell-utilities-upgrade.html"
PXC_UPGRADE = "https://docs.percona.com/percona-xtradb-cluster/8.4/upgrade-guide.html"
NUTSHELL = "https://dev.mysql.com/doc/refman/8.4/en/mysql-nutshell.html"

SECTIONS = {
    BREAKING: {"schema.fk-non-standard-key": "Introduction, which refers to the MySQL 8.4 manual",
               "auth.native-password-disabled": "Authentication and user management",
               "replication.legacy-syntax": "Replication terminology and commands"},
    DEFAULTS: {"config.new-defaults": "Notable InnoDB default changes",
               "config.old-default-override": "Configuration review checklist"},
    SHELL_CHECKER: {"replication.legacy-syntax": "Utility Checks: syntax"},
    COMPONENTS: {"config.keyring-plugin": "Upgrade from plugins to components",
                 "config.plugin-to-component": "Upgrade from plugins to components"},
    PXC_8411: {"*": "Improvements: PXC-5106"},
    PXC_8413: {"*": "Improvements: PXC-5341"},
    NUTSHELL: {"config.removed-variable": "Features removed in MySQL 8.4",
               "schema.fk-non-standard-key": "Nonstandard foreign keys"},
}

REMOVED_IMPACT = ("If a removed option is still in the configuration file, the first 8.4 start aborts with an "
                  "unknown variable error after the data directory has already been upgraded. The 8.0 server can "
                  "no longer start that data directory, so going back means restoring a backup.")

IGNORED_IMPACT = ("Percona's docs and the MySQL manual list this option as removed, along with the memcached plugin that used "
                  "it. In MARMOT's own test, Percona Server 8.4.13-13 still accepted it, so it does not stop the start "
                  "there. It has nothing left to configure, and a later release may reject it.")

# Inputs each check needs before it can run. A list means all of them; a tuple means any one.
NEEDS = {
    "config.removed-variable": ["mycnf"],
    "auth.native-password-disabled": ("mycnf", "show_variables"),
    "config.new-defaults": ["show_variables"],
    "config.old-default-override": ["mycnf"],
    "replication.legacy-syntax": ["schema_ddl"],
    "cluster.strict-mode-primary-key": ["schema_ddl"],
    "cluster.pk-ddl-blocked": ["schema_ddl"],
    "schema.fk-non-standard-key": ["schema_ddl"],
    "config.keyring-plugin": ["mycnf"],
    "config.plugin-to-component": ["mycnf"],
    "version.minimum-source": ("request", "show_variables"),
}


@dataclass
class Context:
    doc: dict
    product: str
    target: str
    request: dict
    red: object
    mycnf: list = field(default_factory=list)       # [(label, OptionFile)]
    showvars: list = field(default_factory=list)    # [(label, {key: Var})]
    ddl: list = field(default_factory=list)         # [(label, [Statement])]
    notes: list = field(default_factory=list)       # extra not_checked items
    plan: list = field(default_factory=list)        # extra plan steps from use=plan entries

    def entries(self, check_id):
        return [e for e in self.doc["entries"] if e["check_id"] == check_id and knowledge.applies(e, self.product, self.target)]

    def cite(self, url, check_id=None):
        src = knowledge.source_by_url(self.doc, url)
        sec = SECTIONS.get(url, {})
        return knowledge.citation(src, sec.get(check_id) or sec.get("*"))

    def cites(self, entry, extra=()):
        urls = [s["url"] for s in entry["sources"] if s["source"] in ("percona", "upstream")]
        if self.product == "ps":  # PXC-only pages do not belong in a Percona Server report
            urls = [u for u in urls if "/percona-xtradb-cluster/" not in u] or urls
        urls += [u for u in extra if u not in urls]
        return [self.cite(u, entry["check_id"]) for u in urls]

    def loc(self, label, location, files):
        return location if len(files) == 1 else f"{label} {location}"

    def var(self, name):
        """(label, Var) for a SHOW VARIABLES entry, last input wins, or None."""
        key = mycnf.normalize(name)
        hit = None
        for label, vs in self.showvars:
            if key in vs:
                hit = (label, vs[key])
        return hit

    def cnf(self, name):
        """(label, Option) for the last server-group setting of name across my.cnf inputs, or None."""
        hit = None
        for label, p in self.mycnf:
            o = p.server_value(name)
            if o:
                hit = (label, o)
        return hit


def _finding(check_id, category, severity, title, evidence, impact, action, citations):
    return {"check_id": check_id, "category": category, "severity": severity, "title": title,
            "evidence": evidence, "impact": impact, "action": action, "citations": citations}


def same_value(got, want):
    g, w = mycnf.comparable(got), mycnf.comparable(want)
    if w in ("on", "off") and g in ("1", "0"):
        g = "on" if g == "1" else "off"
    return g == w


# ---------------------------------------------------------------- config.removed-variable

def removed_variable(ctx):
    """Options removed in 8.4 that are still in a server option group."""
    by_name, by_prefix = {}, []
    for e in ctx.entries("config.removed-variable"):
        for n in e["detect"].get("option_names", []):
            by_name[mycnf.normalize(n)] = e
        for p in e["detect"].get("option_prefixes", []):
            by_prefix.append((mycnf.normalize(p), e))
    found = []
    for label, parsed in ctx.mycnf:
        for opt in parsed.server_options():
            # skip-ssl, disable-ssl and enable-ssl fail like ssl does. 8.4 still accepts skip-new.
            e = by_name.get(opt.key) or (by_name.get(opt.base_key) if opt.key != "skip_new" else None)
            e = e or next((e for p, e in by_prefix if opt.key.startswith(p)), None)
            if not e:
                continue
            listed = opt.key in {mycnf.normalize(n) for n in e["detect"].get("option_names", [])}
            title = e["title"] if listed else f"{opt.name} is {'removed' if e['severity'] == 'blocker' else 'listed as removed'} in 8.4"
            found.append(_finding(
                "config.removed-variable", "config", e["severity"], title,
                [{"input": "mycnf", "location": ctx.loc(label, f"line {opt.line}", ctx.mycnf),
                  "excerpt": ctx.red.option_line(opt.name, opt.raw)}],
                REMOVED_IMPACT if e["severity"] == "blocker" else IGNORED_IMPACT, e["action"], ctx.cites(e, [CHECKLIST])))
    return found


# ---------------------------------------------------------------- auth.native-password-disabled

def native_password(ctx):
    found = []
    for e in ctx.entries("auth.native-password-disabled"):
        evidence = []
        for var, value in e["detect"]["values"].items():
            for label, p in ctx.mycnf:
                for o in p.server_options():
                    if o.key == mycnf.normalize(var) and same_value(o.value, value):
                        evidence.append({"input": "mycnf", "location": ctx.loc(label, f"line {o.line}", ctx.mycnf),
                                         "excerpt": ctx.red.option_line(o.name, o.raw)})
            for label, vs in ctx.showvars:
                v = vs.get(mycnf.normalize(var))
                if v and same_value(v.value, value):
                    evidence.append({"input": "show_variables", "location": ctx.loc(label, f"line {v.line}", ctx.showvars),
                                     "excerpt": ctx.red.option_line(v.name, v.raw)})
        if evidence:
            found.append(_finding(
                "auth.native-password-disabled", "auth", e["severity"],
                "Accounts likely use mysql_native_password, which 8.4 disables by default", evidence,
                "This server creates new accounts with mysql_native_password by default, so application accounts "
                "probably use it. In 8.4, mysql_native_password is disabled by default and new accounts default to "
                "caching_sha2_password. Accounts that still use mysql_native_password cannot log in after the "
                "upgrade unless the plugin is re-enabled.",
                "Inventory accounts that use mysql_native_password, check that drivers and clients support "
                "caching_sha2_password and TLS, and plan the account migration. For temporary compatibility only, "
                "add mysql_native_password=ON to the [mysqld] section. The plugin is removed entirely in the 9.x series.",
                ctx.cites(e)))
        else:
            ctx.notes.append({
                "check_id": "auth.native-password-accounts", "needs": [],
                "reason": "The default authentication plugin is not mysql_native_password, but MARMOT does not see "
                          "account definitions, so accounts created with mysql_native_password are not checked. "
                          + e["action"],
                "citations": ctx.cites(e)})
    return found


# ---------------------------------------------------------------- config.new-defaults

def _old_default(e, ctx):
    """The 8.0 default of a new-defaults entry as a comparable string, or None when it cannot be compared."""
    old = e["detect"]["old_default"]
    if old == "innodb_buffer_pool_instances * 2":
        hit = ctx.var("innodb_buffer_pool_instances")
        return str(int(hit[1].value) * 2) if hit and hit[1].value.isdigit() else None
    if old.startswith("not in"):
        return None
    return old


def new_defaults(ctx):
    entries = ctx.entries("config.new-defaults")
    hits = []
    for e in entries:
        var = e["detect"]["variable"]
        old = _old_default(e, ctx)
        got = ctx.var(var)
        if old is None or not got or not same_value(got[1].value, old):
            continue
        if ctx.cnf(var):
            continue  # set in my.cnf: the new default does not apply (config.old-default-override covers it)
        hits.append((e, got))
    if not hits:
        return []
    changes = "; ".join(f"{e['detect']['variable']} from {e['detect']['old_default']} to {e['detect']['new_default']}" for e, _ in hits)
    impact = (f"These variables are not set in my.cnf and run at their 8.0 default, so after the upgrade they take the "
              f"new 8.4 default: {changes}. The new defaults target SSD or NVMe storage and modern CPUs, so throughput "
              f"and latency can change after the upgrade.")
    if not ctx.mycnf:
        impact += " my.cnf was not provided, so MARMOT cannot tell whether it sets any of them. A variable set in my.cnf keeps its value."
    names = [e["detect"]["variable"] for e, _ in hits]
    title = (f"{', '.join(names)} change default in 8.4" if len(names) <= 3
             else f"{len(names)} InnoDB variables run at their 8.0 default, which changes in 8.4")
    return [_finding(
        "config.new-defaults", "config", knowledge.max_severity([e["severity"] for e, _ in hits]), title,
        [{"input": "show_variables", "location": ctx.loc(label, f"line {v.line}", ctx.showvars),
          "excerpt": ctx.red.option_line(v.name, v.raw)} for _, (label, v) in hits],
        impact,
        "Benchmark the workload on 8.4 with the new defaults, with a baseline from 8.0. Override a value in my.cnf "
        "only when a benchmark shows it helps, and change one variable at a time.",
        ctx.cites(hits[0][0]))]


def old_default_override(ctx):
    found = []
    for e in ctx.entries("config.old-default-override"):
        hits = []
        for d in ctx.entries("config.new-defaults"):
            var = d["detect"]["variable"]
            old = _old_default(d, ctx)
            got = ctx.cnf(var)
            if old is not None and got and same_value(got[1].value, old):
                hits.append((d, got))
        if not hits:
            continue
        changes = "; ".join(f"{d['detect']['variable']}: 8.4 default {d['detect']['new_default']}" for d, _ in hits)
        found.append(_finding(
            "config.old-default-override", "config", e["severity"],
            f"my.cnf pins {', '.join(d['detect']['variable'] for d, _ in hits)} to the old 8.0 default",
            [{"input": "mycnf", "location": ctx.loc(label, f"line {o.line}", ctx.mycnf),
              "excerpt": ctx.red.option_line(o.name, o.raw)} for _, (label, o) in hits],
            ("This line keeps" if len(hits) == 1 else "These lines keep")
            + f" the 8.0 default after the upgrade, so the server does not get the 8.4 default ({changes}).",
            e["action"], ctx.cites(e)))
    return found


# ---------------------------------------------------------------- replication.legacy-syntax

def _statement_pattern(text):
    words = text.rstrip("(").split()
    pat = r"\b" + r"\s+".join(re.escape(w) for w in words)
    return re.compile(pat + (r"\s*\(" if text.endswith("(") else r"\b"), re.I)


def _option_pattern(statement, option):
    """An option inside one statement: 'MASTER_*' in 'START REPLICA'. The name alone could be a variable."""
    words = r"\s+".join(re.escape(w) for w in statement.split())
    return re.compile(rf"\b{words}\b[^;]*?\b{re.escape(option).replace(re.escape('*'), chr(92) + 'w+')}\s*=", re.I)


def legacy_replication(ctx):
    found = []
    programs = {"procedure", "function", "trigger", "event"}
    for e in ctx.entries("replication.legacy-syntax"):
        pats = [(old, new, _statement_pattern(old)) for old, new in e["detect"]["statements"].items()]
        for st_name, options in e["detect"].get("statement_options", {}).items():
            pats += [(old, new, _option_pattern(st_name, old)) for old, new in options.items()]
        for label, stmts in ctx.ddl:
            for st in stmts:
                if st.kind not in programs:
                    continue
                evidence, used = [], []
                hits = {(m.start(), m.end(), old, new) for old, new, pat in pats for m in pat.finditer(st.code)}
                for a, b, old, new in sorted(hits):
                    first, last = st.line_of(a), st.line_of(b)
                    ev = {"input": "schema_ddl", "location": ctx.loc(label, st.lines_at(first, last), ctx.ddl),
                          "excerpt": ctx.red.text(st.excerpt(first, last))}
                    if ev not in evidence:
                        evidence.append(ev)
                    if (old, new) not in used:
                        used.append((old, new))
                if not evidence:
                    continue
                repl = "; ".join(f"{o.rstrip('(')} becomes {n.rstrip('(')}" for o, n in used)
                what = f"{st.kind} {st.name}"
                if e["severity"] == "blocker":
                    title = f"{st.kind.capitalize()} {st.name} uses statements removed in 8.4, which stop the upgrade"
                    impact = (f"These statements are removed in 8.4 and are syntax errors there. The 8.4 server checks the "
                              f"syntax of stored programs while it upgrades the data dictionary, so {what} makes the upgrade "
                              f"abort and the 8.4 server does not start until it is fixed. In MARMOT's own test (PS 8.0.46 "
                              f"to 8.4.13) the error was 'Error in parsing Routine ... during upgrade', the failed data "
                              f"dictionary upgrade was rolled back, and 8.0 could start the data directory again. "
                              f"Replacements: {repl}.")
                else:
                    title = f"{st.kind.capitalize()} {st.name} calls WAIT_UNTIL_SQL_THREAD_AFTER_GTIDS(), removed in 8.4"
                    impact = (f"The function no longer exists in 8.4. The call still parses, so the upgrade completes, but "
                              f"{what} fails when it runs. Replacements: {repl}.")
                found.append(_finding("replication.legacy-syntax", "replication", e["severity"], title,
                                      evidence, impact, e["action"], ctx.cites(e)))
    return found


# ---------------------------------------------------------------- PXC primary keys

def _strict_mode(ctx):
    """(mode, evidence or None, note). my.cnf decides what applies after the restart."""
    if ctx.mycnf:
        hit = ctx.cnf("pxc_strict_mode")
        if hit:
            label, o = hit
            return (str(o.value or "").upper(),
                    {"input": "mycnf", "location": ctx.loc(label, f"line {o.line}", ctx.mycnf), "excerpt": ctx.red.option_line(o.name, o.raw)},
                    f"pxc_strict_mode is {str(o.value).upper()}.")
        label, p = ctx.mycnf[0]
        grp = p.first_server_group()
        ev = {"input": "mycnf", "location": ctx.loc(label, f"line {grp[0]}", ctx.mycnf), "excerpt": grp[1].strip()} if grp else None
        return "ENFORCING", ev, "my.cnf does not set pxc_strict_mode, so the default ENFORCING applies."
    hit = ctx.var("pxc_strict_mode")
    if hit:
        label, v = hit
        return (v.value.upper(),
                {"input": "show_variables", "location": ctx.loc(label, f"line {v.line}", ctx.showvars), "excerpt": ctx.red.option_line(v.name, v.raw)},
                f"pxc_strict_mode is {v.value.upper()}.")
    return "ENFORCING", None, "The input does not show pxc_strict_mode, so MARMOT assumes the default ENFORCING."


def _tables_without_pk(ctx):
    added = {st.name.lower() for _, stmts in ctx.ddl for st in stmts if st.kind == "alter" and st.has_primary_key}
    for label, stmts in ctx.ddl:
        for st in stmts:
            if st.kind == "table" and not st.has_primary_key and not st.table_like and st.name.lower() not in added:
                yield label, st


def _blocked_range(ctx):
    for e in ctx.entries("cluster.pk-ddl-blocked"):
        return e
    return None


def primary_keys(ctx):
    found = []
    mode, mode_ev, mode_note = _strict_mode(ctx)
    if mode not in ("ENFORCING", "MASTER"):
        return found
    strict = ctx.entries("cluster.strict-mode-primary-key")
    blocked = _blocked_range(ctx)
    for label, st in _tables_without_pk(ctx):
        table_ev = {"input": "schema_ddl", "location": ctx.loc(label, st.location, ctx.ddl), "excerpt": ctx.red.text(st.excerpt())}
        ev = [table_ev] + ([mode_ev] if mode_ev else [])
        for e in strict:
            tail = (f" The target {ctx.target} is in the range where PXC also blocks CREATE and ALTER of such tables: see the cluster.pk-ddl-blocked finding for this table."
                    if blocked else
                    " PXC 8.4.11 also blocked CREATE and ALTER of such tables. PXC 8.4.13-13 reverts that, so the target "
                    f"{ctx.target} is not affected.")
            found.append(_finding(
                "cluster.strict-mode-primary-key", "cluster", e["severity"],
                f"{st.name} has no primary key, so strict mode denies DML on it", ev,
                f"{mode_note} Under pxc_strict_mode ENFORCING or MASTER, PXC denies DML on tables without a primary key, "
                f"in 8.0 and in 8.4, so the upgrade itself does not change this." + tail,
                f"Add a primary key to {st.name}. Choose the key with the application team: MARMOT does not pick one. "
                "Do not target a PXC release from 8.4.11 up to 8.4.13 while tables without a primary key remain.",
                ctx.cites(e)))
        if blocked:
            req_ev = {"input": "request", "location": "target_version", "excerpt": ctx.target}
            found.append(_finding(
                "cluster.pk-ddl-blocked", "cluster", blocked["severity"],
                f"{st.name} has no primary key, which PXC {ctx.target} refuses to create or alter under {mode}",
                [table_ev, req_ev] + ([mode_ev] if mode_ev else []),
                f"{mode_note} From PXC 8.4.11, pxc_strict_mode ENFORCING or MASTER also enables sql_require_primary_key "
                "globally. Tables without a primary key can no longer be created or altered, and setting "
                "sql_require_primary_key to OFF returns an error while the mode is ENFORCING or MASTER. Any later schema "
                f"change to {st.name} fails. PXC 8.4.13-13 reverts this.",
                blocked["action"] + f" Otherwise add a primary key to {st.name} before the upgrade.",
                ctx.cites(blocked)))
    return found


# ---------------------------------------------------------------- foreign keys

def _fk_parent(child, ref):
    """Qualify a REFERENCES table name with the child's database when it has none."""
    if "." in ref or "." not in child:
        return ref.lower()
    return f"{child.split('.', 1)[0]}.{ref}".lower()


def nonstandard_fks(ctx):
    found, unresolved = [], []
    tables, unique = {}, {}
    for label, stmts in ctx.ddl:
        for st in stmts:
            if st.kind == "table":
                tables[st.name.lower()] = (label, st)
            unique.setdefault(st.name.lower(), []).extend(st.unique_keys)  # ALTER and CREATE UNIQUE INDEX count too
    for e in ctx.entries("schema.fk-non-standard-key"):
        for label, stmts in ctx.ddl:
            for st in stmts:
                for fk in st.foreign_keys:
                    parent = tables.get(_fk_parent(st.name, fk.ref_table))
                    if not parent or parent[1].table_like:
                        unresolved.append(f"{st.name} -> {fk.ref_table}")
                        continue
                    plabel, pst = parent
                    want = fk.ref_columns
                    keys = unique[pst.name.lower()]
                    if want in keys:  # the same columns in the same order
                        continue
                    partial = any(k[:len(want)] == want for k in keys)
                    kind = "part of a unique key" if partial else "a non-unique key"
                    cols = ", ".join(want)
                    ev = [{"input": "schema_ddl", "location": ctx.loc(label, f"line {fk.line}", ctx.ddl), "excerpt": ctx.red.text(st.excerpt(fk.line))},
                          {"input": "schema_ddl", "location": ctx.loc(plabel, pst.location, ctx.ddl), "excerpt": ctx.red.text(pst.excerpt())}]
                    impact = (f"The foreign key references ({cols}) on {pst.name}, which is {kind}: no PRIMARY KEY or UNIQUE key "
                              f"has exactly those columns, in that order. 8.0 accepts this. In 8.4, restrict_fk_on_non_standard_key is ON by "
                              f"default and rejects any new foreign key like it. The MySQL manual says "
                              f"an upgrade keeps the existing foreign key and logs a warning. Anything that creates it again fails. "
                              f"In MARMOT's own test on Percona Server 8.4.13-13, reloading a mysqldump of such a table failed with "
                              f"error 6125 (ER_FK_NO_UNIQUE_INDEX_PARENT), while ALTER TABLE ADD COLUMN and a table rebuild worked.")
                    if ctx.product == "pxc":
                        impact += (" The PXC upgrade guide warns that DDL which behaves differently on 8.0 and 8.4 nodes can "
                                   "make the cluster evict a node. MARMOT has not tested this foreign key case in a mixed "
                                   "cluster, so do not create such foreign keys during the rolling upgrade.")
                    found.append(_finding(
                        "schema.fk-non-standard-key", "schema", e["severity"],
                        f"{st.name} has a foreign key on {kind} of {pst.name}, which 8.4 will not create again",
                        ev, impact, e["action"], ctx.cites(e, [PXC_UPGRADE] if ctx.product == "pxc" else ())))
    if unresolved:
        ctx.notes.append({"check_id": "schema.fk-non-standard-key", "needs": ["schema_ddl"],
                          "reason": "Foreign keys that reference tables missing from the schema DDL were not checked: "
                                    + "; ".join(ctx.red.text(u) for u in sorted(set(unresolved)))
                                    + ". Dump those databases too."})
    return found


# ---------------------------------------------------------------- plugins and keyrings

def _plugin_names(value):
    """Plugin names in an early-plugin-load or plugin-load value: 'a=lib_a.so;lib_b.so' -> ['lib_a', 'lib_b']."""
    out = []
    for item in re.split(r"[;,]", str(value or "")):
        lib = item.split("=", 1)[-1].strip().strip("\"'")
        base = re.split(r"[\\/]", lib)[-1]
        base = re.sub(r"\.(so|dll)$", "", base, flags=re.I)
        if base:
            out.append(base.lower())
    return out


def _plugin_evidence(ctx, detect):
    """Evidence for an entry's option_values_contain / option_names, loose_ prefix included."""
    wanted_vals = {mycnf.normalize(k): v.lower() for k, v in detect.get("option_values_contain", {}).items()}
    wanted_names = {mycnf.normalize(n) for n in detect.get("option_names", [])}
    ev = []
    for label, p in ctx.mycnf:
        for o in p.server_options():
            key = o.key[len("loose_"):] if o.key.startswith("loose_") else o.key
            hit = key in wanted_names or (
                key in wanted_vals and any(n.startswith(wanted_vals[key]) for n in _plugin_names(o.value)))
            if hit:
                ev.append({"input": "mycnf", "location": ctx.loc(label, f"line {o.line}", ctx.mycnf),
                           "excerpt": ctx.red.option_line(o.name, o.raw)})
    return ev


def _encrypted_tables(ctx):
    for label, stmts in ctx.ddl:
        for st in stmts:
            if st.kind == "table" and re.search(r"\bENCRYPTION\s*=?\s*'Y'", st.text, re.I):
                yield {"input": "schema_ddl", "location": ctx.loc(label, st.location, ctx.ddl),
                       "excerpt": ctx.red.text(st.excerpt())}


KEYRING_TEXT = {
    "config-keyring-file-plugin": (
        "8.4 does not include the keyring_file plugin. If the server has encrypted tables, the first 8.4 start "
        "fails because InnoDB cannot find the master key, and the package installation fails as well. This cannot "
        "be fixed on the 8.4 side: component_keyring_file stores keys in a different format and cannot read the "
        "plugin's keyring file.",
        "Migrate the keys to component_keyring_file while the server still runs 8.0, using a keyring migration "
        "server, then load the component through the manifest and remove early-plugin-load=keyring_file.so and "
        "keyring_file_data from the configuration file. Back up the keyring file and the data directory first, and "
        "rehearse on a staging host."),
    "config-keyring-vault-plugin": (
        "In 8.0 keyring_vault exists only as a plugin. 8.4 replaces it with component_keyring_vault, which reads a "
        "JSON configuration file instead of the keyring_vault_config file. The Percona docs place this transition "
        "after the upgrade to 8.4.",
        None),
    "config-data-masking-plugin": (
        "8.4 replaces the data_masking plugin with component_masking_functions. Percona specifically advises moving "
        "to the component in the 8.0 series, before the upgrade.",
        None),
}


def keyrings_and_plugins(ctx, check_id):
    found = []
    for e in ctx.entries(check_id):
        ev = _plugin_evidence(ctx, e["detect"])
        if not ev:
            continue
        if e["use"] == "plan":
            ctx.plan.append({"phase": "post", "title": e["title"],
                             "detail": e["action"] + " Seen in my.cnf: " + "; ".join(f"{x['location']}: {x['excerpt']}" for x in ev) + ".",
                             "citations": ctx.cites(e)})
            continue
        if e["id"] == "config-keyring-file-plugin":
            ev += list(_encrypted_tables(ctx))
        impact, action = KEYRING_TEXT.get(e["id"], (e["title"] + ".", None))
        found.append(_finding(check_id, "config", e["severity"], e["title"], ev, impact, action or e["action"],
                              ctx.cites(e)))
    return found


# ---------------------------------------------------------------- version.minimum-source

def minimum_source(ctx):
    found = []
    for e in ctx.entries("version.minimum-source"):
        if ctx.request.get("source_version"):
            ver = ctx.request["source_version"]
            ev = {"input": "request", "location": "source_version", "excerpt": ver}
        else:
            hit = ctx.var("version")
            if not hit:
                ctx.notes.append({"check_id": "version.minimum-source", "needs": ["show_variables"],
                                  "reason": "The source version is unknown: set source_version in the request or include version in SHOW VARIABLES."})
                continue
            label, v = hit
            ver = v.value
            ev = {"input": "show_variables", "location": ctx.loc(label, f"line {v.line}", ctx.showvars),
                  "excerpt": ctx.red.option_line(v.name, v.raw)}
        found.append(_finding(
            "version.minimum-source", "version", e["severity"], e["title"], [ev],
            f"The PXC upgrade guide says to upgrade to the latest 8.0 release before upgrading to 8.4. Working offline, "
            f"MARMOT cannot tell whether {ver} is the latest 8.0 release.",
            "Check the latest PXC 8.0 release, and upgrade every node to it first if this cluster is behind.",
            ctx.cites(e)))
    return found


CHECKS = [
    ("config.removed-variable", removed_variable),
    ("auth.native-password-disabled", native_password),
    ("config.new-defaults", new_defaults),
    ("config.old-default-override", old_default_override),
    ("replication.legacy-syntax", legacy_replication),
    ("cluster.strict-mode-primary-key", primary_keys),  # also emits cluster.pk-ddl-blocked
    ("schema.fk-non-standard-key", nonstandard_fks),
    ("config.keyring-plugin", lambda ctx: keyrings_and_plugins(ctx, "config.keyring-plugin")),
    ("config.plugin-to-component", lambda ctx: keyrings_and_plugins(ctx, "config.plugin-to-component")),
    ("version.minimum-source", minimum_source),
]
