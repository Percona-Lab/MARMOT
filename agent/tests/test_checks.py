"""Unit tests for the parsers and the checks added after the MVP.

Each test pins a rule the test cases cannot reach on their own.
"""
import unittest

from marmot import ddl, engine, mycnf, showvars


def run(product, inputs, target="8.4"):
    req = {"marmot_request_version": "0.1", "product": product, "target_version": target,
           "inputs": [{"kind": k, "content": v} for k, v in inputs]}
    return engine.check(req)


def ids(report):
    return [f["check_id"] for f in report["findings"]]


NO_PK = "CREATE TABLE t1 (\n  a INT,\n  UNIQUE KEY (a)\n) ENGINE=InnoDB;\n"


class Parsers(unittest.TestCase):
    def test_showvars_boxed_and_tsv(self):
        boxed = "+-----+\n| Variable_name | Value |\n+-----+\n| version | 8.0.40-31 |\n"
        self.assertEqual(showvars.parse(boxed)["version"].value, "8.0.40-31")
        self.assertEqual(showvars.parse(boxed)["version"].line, 4)
        self.assertEqual(showvars.parse("innodb_io_capacity\t200\n")["innodb_io_capacity"].value, "200")

    def test_comparable_values(self):
        self.assertEqual(mycnf.comparable("16M"), "16777216")
        self.assertEqual(mycnf.comparable("On"), "on")
        self.assertEqual(mycnf.comparable(None), "on")

    def test_ddl_tables_and_programs(self):
        sql = ("USE `shop`;\nCREATE TABLE `a` (\n id INT PRIMARY KEY\n);\nCREATE TABLE b LIKE a;\n"
               "DELIMITER ;;\n/*!50003 CREATE*/ /*!50017 DEFINER=`x`@`%`*/ /*!50003 TRIGGER `t` BEFORE INSERT ON `a` FOR EACH ROW SET NEW.id = 1 */;;\nDELIMITER ;\n")
        st = {s.name: s for s in ddl.parse(sql) if s.kind != "use"}
        self.assertTrue(st["shop.a"].has_primary_key)
        self.assertTrue(st["shop.b"].table_like)
        self.assertEqual(st["shop.t"].kind, "trigger")


class Rules(unittest.TestCase):
    def test_strict_mode_permissive_has_no_pk_findings(self):
        r = run("pxc", [("mycnf", "[mysqld]\npxc_strict_mode=PERMISSIVE\n"), ("schema_ddl", NO_PK)], target="8.4.11")
        self.assertNotIn("cluster.strict-mode-primary-key", ids(r))
        self.assertNotIn("cluster.pk-ddl-blocked", ids(r))

    def test_strict_mode_from_show_variables_without_mycnf(self):
        r = run("pxc", [("show_variables", "pxc_strict_mode\tMASTER\n"), ("schema_ddl", NO_PK)])
        f = [f for f in r["findings"] if f["check_id"] == "cluster.strict-mode-primary-key"]
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0]["evidence"][1]["input"], "show_variables")

    def test_mycnf_strict_mode_wins_over_running_value(self):
        # The upgrade restarts the server, so my.cnf decides the mode afterwards.
        r = run("pxc", [("mycnf", "[mysqld]\npxc_strict_mode=ENFORCING\n"),
                        ("show_variables", "pxc_strict_mode\tPERMISSIVE\n"), ("schema_ddl", NO_PK)])
        self.assertIn("cluster.strict-mode-primary-key", ids(r))

    def test_ps_has_no_pxc_findings(self):
        r = run("ps", [("mycnf", "[mysqld]\n"), ("schema_ddl", NO_PK)])
        self.assertEqual(ids(r), [])

    def test_like_table_is_not_judged(self):
        r = run("pxc", [("mycnf", "[mysqld]\n"), ("schema_ddl", "CREATE TABLE b LIKE a;\n")])
        self.assertEqual(ids(r), [])

    def test_new_defaults_without_mycnf_says_so(self):
        r = run("ps", [("show_variables", "innodb_change_buffering\tall\n")])
        f = [f for f in r["findings"] if f["check_id"] == "config.new-defaults"]
        self.assertEqual(len(f), 1)
        self.assertIn("my.cnf was not provided", f[0]["impact"])

    def test_new_defaults_needs_show_variables(self):
        r = run("ps", [("mycnf", "[mysqld]\n")])
        self.assertIn("config.new-defaults", [n["check_id"] for n in r["not_checked"]])

    def test_doublewrite_files_old_default_is_computed(self):
        sv = "innodb_buffer_pool_instances\t8\ninnodb_doublewrite_files\t16\n"
        r = run("ps", [("show_variables", sv)])
        ev = [e["excerpt"] for f in r["findings"] if f["check_id"] == "config.new-defaults" for e in f["evidence"]]
        self.assertTrue(any("innodb_doublewrite_files" in x for x in ev))

    def test_override_in_size_units(self):
        r = run("ps", [("mycnf", "[mysqld]\ninnodb_log_buffer_size=16M\n")])
        self.assertIn("config.old-default-override", ids(r))

    def test_auth_clean_server_notes_unseen_accounts(self):
        r = run("ps", [("show_variables", "default_authentication_plugin\tcaching_sha2_password\n")])
        self.assertNotIn("auth.native-password-disabled", ids(r))
        self.assertIn("auth.native-password-accounts", [n["check_id"] for n in r["not_checked"]])

    def test_insert_in_routine_is_accepted_but_row_data_is_not(self):
        routine = "DELIMITER ;;\nCREATE PROCEDURE p()\nBEGIN\n  INSERT INTO t VALUES (1);\nEND ;;\nDELIMITER ;\n"
        run("ps", [("mycnf", "[mysqld]\n"), ("schema_ddl", routine)])
        with self.assertRaises(engine.RequestError):
            run("ps", [("mycnf", "[mysqld]\n"), ("schema_ddl", "CREATE TABLE t (a INT PRIMARY KEY);\nINSERT INTO t VALUES (1);\n")])

    def test_findings_sorted_by_severity(self):
        r = run("ps", [("mycnf", "[mysqld]\ninnodb_io_capacity=200\nexpire_logs_days=7\n")])
        sev = [f["severity"] for f in r["findings"]]
        self.assertEqual(sev, ["blocker", "info"])
        self.assertEqual([f["id"] for f in r["findings"]], ["F1", "F2"])


if __name__ == "__main__":
    unittest.main()
