"""One test for each bug found in the project scan of 2026-12-23.

Server behavior the tests rely on was checked on Percona Server 8.4.13-13.
"""
import contextlib
import datetime
import io
import json
import os
import tempfile
import time
import unittest

from marmot import __main__ as cli
from marmot import ddl, engine, mycnf, paths, render
from marmot.redact import Redactor

EXAMPLE = os.path.join(os.path.dirname(__file__), "..", "examples", "pxc-3-node")
CNF = ("mycnf", "[mysqld]\n")


def run(inputs, product="ps", target="8.4"):
    return engine.check({"marmot_request_version": "0.1", "product": product, "target_version": target,
                         "inputs": [{"kind": k, "content": v} for k, v in inputs]})


def of(report, check_id):
    return [f for f in report["findings"] if f["check_id"] == check_id]


def program(body, define="CREATE PROCEDURE p()"):
    return f"DELIMITER ;;\n{define}\nBEGIN\n{body}\nEND ;;\nDELIMITER ;\n"


def legacy(body):
    return of(run([CNF, ("schema_ddl", program(body))]), "replication.legacy-syntax")


def options(text):
    return [(f["title"], f["severity"]) for f in of(run([("mycnf", "[mysqld]\n" + text)]), "config.removed-variable")]


class Redaction(unittest.TestCase):
    def report(self, sql):
        r = run([CNF, ("schema_ddl", sql)])
        self.assertTrue(r["findings"])
        return json.dumps(r) + render.markdown(r)

    def test_sql_secrets_never_reach_the_report(self):
        for body in ("CHANGE MASTER TO MASTER_HOST='db1', MASTER_USER='repl', MASTER_PASSWORD='hunter2';",
                     "CHANGE MASTER TO MASTER_PASSWORD=\"hunter2\";", "CHANGE MASTER TO MASTER_PASSWORD='it''s hunter2';",
                     "CHANGE MASTER TO MASTER_PASSWORD='it\\'s hunter2';", "CHANGE\n MASTER TO MASTER_PASSWORD='hunter2';",
                     "STOP SLAVE; -- the password is hunter2 on db1", "STOP SLAVE; /* hunter2\n db1 */",
                     "SET @x = 'starts here\n hunter2 db1'; STOP SLAVE;"):
            with self.subTest(body):
                text = self.report(program(body))
                self.assertNotIn("hunter2", text)
                self.assertNotIn("db1", text)

    def test_definer_account_is_hidden(self):
        for who in ("`dba`@`db1`", "'dba'@'db1'", "dba@db1", "`dba`@`10.0.0.5`"):
            with self.subTest(who):
                text = self.report(f"CREATE DEFINER={who} EVENT e ON SCHEDULE EVERY 1 DAY DO STOP SLAVE;\n")
                self.assertNotIn("dba", text)
                self.assertNotIn("db1", text)

    def test_option_values_and_comments(self):
        red = Redactor()
        self.assertEqual(red.option_line("group_replication_ip_whitelist", "group_replication_ip_whitelist=db1,db2"),
                         "group_replication_ip_whitelist=<redacted>")
        self.assertEqual(red.option_line("report_password", "report_password\thunter2"), "report_password <redacted>")
        self.assertEqual(red.option_line("skip-host-cache", "skip-host-cache"), "skip-host-cache")
        text = json.dumps(run([("mycnf", "[mysqld] # on db1\nexpire_logs_days=7 # hunter2\n")]))
        self.assertNotIn("hunter2", text)

    def test_ipv6_but_not_times(self):
        self.assertEqual(Redactor().text("fe80::1 at 12:30:45, 2001:db8::5 and 192.0.2.1"), "<ip-1> at 12:30:45, <ip-2> and <ip-3>")


class OptionFiles(unittest.TestCase):
    def test_comments_follow_the_server(self):
        # Expected values are the output of my_print_defaults.
        text = ("[mysqld]\nskip-host-cache # c\na=200\t# c\nb=\"a # b\"  # c\nc=x#y\nd = 33 ; z\ne='q#r'\nskip-ssl\t#c\n"
                "f=\"a\\\"b#c\"\n")
        got = [(o.name, o.value) for o in mycnf.parse(text).options]
        self.assertEqual(got, [("skip-host-cache", None), ("a", "200"), ("b", "a # b"), ("c", "x"), ("d", "33 ; z"),
                               ("e", "q#r"), ("skip-ssl", None), ("f", 'a\\"b#c')])

    def test_options_the_manual_lists(self):
        for o in ("ssl=1", "skip-ssl", "disable-ssl", "enable_ssl", "skip-host-cache", "innodb=ON", "skip-innodb", "no-dd-upgrade",
                  "old-style-user-limits", "skip-character-set-client-handshake", "skip-old", "abort-slave-event-count=1",
                  "disconnect-slave-event-count=1", "daemon_memcached_option=x"):
            with self.subTest(o):
                self.assertEqual([s for _, s in options(o + "\n")], ["blocker"])

    def test_options_84_accepts(self):
        for o in ("skip-new", "loose-ssl", "loose_expire_logs_days=7", "ssl_ca=/x", "innodb_file_per_table=ON", "log_slave_updates=1"):
            with self.subTest(o):
                self.assertEqual(options(o + "\n"), [])

    def test_innodb_api_is_low_and_does_not_need_a_restore(self):
        r = run([("mycnf", "[mysqld]\ninnodb_api_enable_mdl=1\n")])
        self.assertEqual(r["overall_risk"], "low")
        self.assertNotIn("aborts", r["findings"][0]["impact"])
        self.assertNotIn("related_findings", r["rollback"][0])

    def test_encodings(self):
        text = "[mysqld]\n# caf\u00e9\nexpire_logs_days=7\n"
        for enc in ("utf-8", "utf-8-sig", "latin-1", "utf-16"):
            with self.subTest(enc), tempfile.TemporaryDirectory() as d:
                with open(os.path.join(d, "my.cnf"), "wb") as fh:
                    fh.write(text.encode(enc))
                r = engine.check({"marmot_request_version": "0.1", "product": "ps", "inputs": [{"kind": "mycnf", "path": "my.cnf"}]}, d)
                self.assertEqual(r["overall_risk"], "blocker")
        self.assertEqual(run([("mycnf", "\ufeff" + text)])["overall_risk"], "blocker")


class Statements(unittest.TestCase):
    def test_every_removed_statement(self):
        for s in ("CHANGE MASTER TO MASTER_DELAY=1", "START SLAVE SQL_THREAD", "STOP SLAVE", "SHOW SLAVE STATUS", "SHOW SLAVE HOSTS",
                  "RESET SLAVE ALL", "SHOW MASTER STATUS", "SHOW MASTER LOGS", "PURGE MASTER LOGS TO 'x'", "RESET MASTER", "FLUSH HOSTS",
                  "SHOW\n  SLAVE\n  STATUS", "START REPLICA UNTIL MASTER_LOG_FILE='x', MASTER_LOG_POS=1",
                  "CHANGE REPLICATION SOURCE TO\n  MASTER_HOST='x'", "CHANGE REPLICATION SOURCE TO GET_MASTER_PUBLIC_KEY=1"):
            with self.subTest(s):
                self.assertEqual([f["severity"] for f in legacy(s + ";")], ["blocker"])

    def test_current_statements_and_text_are_not_flagged(self):
        for s in ("SHOW REPLICA STATUS", "RESET REPLICA ALL", "SHOW BINARY LOGS", "FLUSH BINARY LOGS", "/* STOP SLAVE */ SELECT 1",
                  "/* a\n STOP SLAVE\n*/ SELECT 1", "SELECT 1 # STOP SLAVE", "SELECT 'STOP SLAVE'", "SELECT `stop slave` FROM t",
                  "START REPLICA UNTIL SOURCE_LOG_FILE='x', SOURCE_LOG_POS=1", "START REPLICA; SET master_log_pos = 1",
                  "SELECT MASTER_POS_WAIT('a', 1)"):
            with self.subTest(s):
                self.assertEqual(legacy(s + ";"), [])

    def test_evidence_covers_a_split_statement(self):
        ev = legacy(" SHOW\n  SLAVE STATUS;")[0]["evidence"]
        self.assertEqual([(e["location"], e["excerpt"]) for e in ev], [("lines 4-5", "SHOW SLAVE STATUS;")])

    def test_program_without_delimiter(self):
        body = "BEGIN\n IF 1 THEN SELECT 1; END IF;\n CASE WHEN 1 THEN SELECT 2; END CASE;\n STOP SLAVE;\nEND;\n"
        st = ddl.parse("CREATE PROCEDURE p()\n" + body + "CREATE TABLE t (id int PRIMARY KEY);\n")
        self.assertEqual([(s.kind, s.name) for s in st], [("procedure", "p"), ("table", "t")])
        self.assertIn("STOP SLAVE", st[0].code)

    def test_unfinished_program_in_a_large_file_is_fast(self):
        sql = "CREATE PROCEDURE p() BEGIN SELECT 1;\n" + "CREATE TABLE t (id int PRIMARY KEY);\n" * 20000
        began = time.monotonic()
        ddl.parse(sql)
        self.assertLess(time.monotonic() - began, 10)  # well under a second; was quadratic at first

    def test_program_headers(self):
        for head, want in (("CREATE DEFINER=`a`@`%` PROCEDURE `p`()", ("procedure", "p")), ("CREATE DEFINER='a'@'%' FUNCTION f()", ("function", "f")),
                           ("CREATE DEFINER = CURRENT_USER() TRIGGER t", ("trigger", "t")), ("CREATE DEFINER=a@b EVENT IF NOT EXISTS e", ("event", "e")),
                           ("/*!50003 CREATE*/ /*!50017 DEFINER=`a`@`%`*/ /*!50003 TRIGGER `t`", ("trigger", "t")),
                           ("CREATE VIEW v AS SELECT id AS event FROM t", ("other", "")),
                           ("CREATE /* note */ TABLE t (id int)", ("table", "t"))):
            with self.subTest(head):
                self.assertEqual([(s.kind, s.name) for s in ddl.parse(head + ";\n")], [want])


class Tables(unittest.TestCase):
    def no_pk(self, sql):
        return [f["title"].split()[0] for f in of(run([CNF, ("schema_ddl", sql)], "pxc"), "cluster.strict-mode-primary-key")]

    def test_text_that_mentions_a_primary_key(self):
        for col in ("a int COMMENT 'was PRIMARY KEY'", "a int /* PRIMARY KEY */", "a int, -- PRIMARY KEY (a)\n b int", "a int UNIQUE KEY", "`primary key` int"):
            with self.subTest(col):
                self.assertEqual(self.no_pk(f"CREATE TABLE t (\n {col}\n);\n"), ["t"])

    def test_ways_to_write_a_primary_key(self):
        for sql in ("CREATE TABLE t (a int KEY);", "CREATE TABLE t (a int PRIMARY KEY);", "CREATE TABLE t (a int, CONSTRAINT x PRIMARY KEY (a));",
                    "CREATE TABLE t (a text, PRIMARY KEY (a(10)));", "CREATE TABLE t (a int);\nALTER TABLE t ADD PRIMARY KEY (a);",
                    "CREATE TABLE t (a int);\nALTER TABLE t ADD COLUMN id int AUTO_INCREMENT PRIMARY KEY;"):
            with self.subTest(sql):
                self.assertEqual(self.no_pk(sql + "\n"), [])

    def test_delimiters_in_and_after_comments(self):
        sql = "CREATE TABLE a (\n x int, -- old;\n id int PRIMARY KEY\n); -- done\nCREATE TABLE b (x int); CREATE TABLE c (x int COMMENT 'a;b');\n"
        self.assertEqual([(s.name, s.location, s.has_primary_key) for s in ddl.parse(sql)],
                         [("a", "lines 1-4", True), ("b", "line 5", False), ("c", "line 5", False)])

    def test_windows_line_endings(self):
        st = ddl.parse("CREATE TABLE a (\r\n id int\r\n);\r\nCREATE TABLE b (\r\n id int\r\n);\r\n")
        self.assertEqual([s.location for s in st], ["lines 1-3", "lines 4-6"])


class ReportAndErrors(unittest.TestCase):
    FK = "CREATE TABLE `p` (\n `id` int PRIMARY KEY, `k` int, KEY (`k`)\n);\nCREATE TABLE c (\n x int, FOREIGN KEY (`x`) REFERENCES `p` (`k`)\n);\n"

    def test_foreign_keys_get_a_plan_step(self):
        r = run([CNF, ("schema_ddl", self.FK)])
        ids = [f["id"] for f in of(r, "schema.fk-non-standard-key")]
        self.assertTrue(ids)
        self.assertIn(ids, [s.get("related_findings") for s in r["upgrade_plan"]])

    def test_backticks_stay_inside_the_code_span(self):
        md = render.markdown(run([CNF, ("schema_ddl", self.FK)]))
        self.assertIn("`` x int, FOREIGN KEY (`x`) REFERENCES `p` (`k`) ``", md)

    def test_backup_folder_names_the_product(self):
        texts = [c["text"] for s in run([CNF], "pxc")["backup"]["steps"] for c in s["commands"]]
        self.assertTrue(all("/pxc-8." in t for t in texts))

    def test_cli_errors_are_one_line(self):
        with tempfile.TemporaryDirectory() as d:
            bad, listed = os.path.join(d, "bad.json"), os.path.join(d, "list.json")
            for path, text in ((bad, "{bad"), (listed, "[]")):
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(text)
            for path in (bad, listed, os.path.join(d, "missing.json"), d):
                with self.subTest(path):
                    err = io.StringIO()
                    with contextlib.redirect_stderr(err):
                        self.assertEqual(cli.main(["check", path]), 2)
                    self.assertEqual(err.getvalue().count("\n"), 1)
                    self.assertTrue(err.getvalue().startswith("marmot: "))

    def test_null_byte_in_a_path(self):
        with self.assertRaises(engine.RequestError):
            engine.check({"marmot_request_version": "0.1", "product": "ps", "inputs": [{"kind": "mycnf", "path": "a\0b"}]})

    def test_worked_example_is_current(self):
        with open(os.path.join(EXAMPLE, "request.json"), encoding="utf-8") as fh:
            req = json.load(fh)
        with open(os.path.join(EXAMPLE, "report.json"), encoding="utf-8") as fh:
            want = json.load(fh)
        now = datetime.datetime.strptime(want["generated_at"], "%Y-%m-%dT%H:%M:%SZ")
        got = engine.check(req, EXAMPLE, now=now)
        self.assertEqual(got, want, "run the two commands in examples/pxc-3-node/README.md")
        with open(os.path.join(EXAMPLE, "report.md"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), render.markdown(got))


if __name__ == "__main__":
    unittest.main()
