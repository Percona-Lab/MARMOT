"""Unit tests for the parsers and the checks added after the MVP.

Each test pins a rule the test cases cannot reach on their own.
"""
import json
import os
import tempfile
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


class Plugins(unittest.TestCase):
    def test_loose_prefix_and_plugin_list(self):
        cnf = "[mysqld]\nplugin_load=\"keyring=keyring_file.so;udf=keyring_udf.so\"\nloose-keyring_file_data=/k\n"
        r = run("ps", [("mycnf", cnf)])
        f = [f for f in r["findings"] if f["check_id"] == "config.keyring-plugin"]
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0]["severity"], "blocker")
        self.assertEqual([e["location"] for e in f[0]["evidence"]], ["line 3"])

    def test_early_plugin_load_list(self):
        r = run("ps", [("mycnf", "[mysqld]\nearly-plugin-load=keyring_udf.so;keyring_file.so\n")])
        self.assertIn("config.keyring-plugin", ids(r))

    def test_keyring_udf_alone_is_not_keyring_file(self):
        r = run("ps", [("mycnf", "[mysqld]\nearly-plugin-load=keyring_udf.so\n")])
        self.assertNotIn("config.keyring-plugin", ids(r))

    def test_keyring_vault_is_high_with_post_step(self):
        r = run("pxc", [("mycnf", "[mysqld]\nearly-plugin-load=keyring_vault.so\nkeyring_vault_config=/etc/vault.conf\n")])
        f = [f for f in r["findings"] if f["check_id"] == "config.keyring-plugin"]
        self.assertEqual([x["severity"] for x in f], ["high"])
        self.assertTrue(any(s["phase"] == "post" and "keyring_vault" in s["title"] for s in r["upgrade_plan"]))

    def test_client_group_is_ignored(self):
        r = run("ps", [("mycnf", "[client]\nearly-plugin-load=keyring_file.so\n[mysqld]\n")])
        self.assertNotIn("config.keyring-plugin", ids(r))

    def test_ps_report_does_not_cite_pxc_pages(self):
        r = run("ps", [("mycnf", "[mysqld]\nearly-plugin-load=keyring_file.so\n")])
        urls = [c["url"] for f in r["findings"] for c in f["citations"]]
        self.assertTrue(urls and not any("percona-xtradb-cluster" in u for u in urls))


class Version(unittest.TestCase):
    def test_request_version_wins(self):
        req = {"marmot_request_version": "0.1", "product": "pxc", "source_version": "8.0.36-28",
               "inputs": [{"kind": "show_variables", "content": "version\t8.0.32-24.2\n"}]}
        f = [f for f in engine.check(req)["findings"] if f["check_id"] == "version.minimum-source"]
        self.assertEqual(f[0]["evidence"][0]["input"], "request")
        self.assertIn("8.0.36-28", f[0]["impact"])

    def test_unknown_version_is_not_checked(self):
        r = run("pxc", [("mycnf", "[mysqld]\n")])
        self.assertNotIn("version.minimum-source", ids(r))
        self.assertIn("version.minimum-source", [n["check_id"] for n in r["not_checked"]])

    def test_ps_has_no_version_finding(self):
        r = run("ps", [("show_variables", "version\t8.0.32-24\n")])
        self.assertNotIn("version.minimum-source", ids(r))


class Includes(unittest.TestCase):
    def nc(self, inputs):
        with tempfile.TemporaryDirectory() as d:
            for name, text in inputs:
                with open(os.path.join(d, name), "w", encoding="utf-8") as fh:
                    fh.write(text)
            req = {"marmot_request_version": "0.1", "product": "ps",
                   "inputs": [{"kind": "mycnf", "path": name} for name, _ in inputs]}
            report = engine.check(req, d)
        return [n for n in report["not_checked"] if n["check_id"] == "config.included-files"]

    def test_content_inputs_keep_the_note_for_include_file(self):
        r = run("ps", [("mycnf", "!include /etc/mysql/extra.cnf\n"), ("mycnf", "[mysqld]\n")])
        self.assertIn("config.included-files", [n["check_id"] for n in r["not_checked"]])

    def test_includedir_alone_is_reported(self):
        n = self.nc([("my.cnf", "!includedir /etc/mysql/conf.d/\n[mysqld]\n")])
        self.assertEqual(len(n), 1)
        self.assertIn("line 1", n[0]["reason"])

    def test_includedir_with_other_files_is_covered(self):
        self.assertEqual(self.nc([("my.cnf", "!includedir /etc/mysql/mysql.conf.d/\n"),
                                  ("mysqld.cnf", "[mysqld]\nexpire_logs_days=7\n")]), [])

    def test_include_file_matched_by_name(self):
        self.assertEqual(self.nc([("my.cnf", "!include /etc/mysql/extra.cnf\n"), ("extra.cnf", "[mysqld]\n")]), [])

    def test_include_file_not_given_is_reported(self):
        n = self.nc([("my.cnf", "!include /etc/mysql/extra.cnf\n!includedir /etc/mysql/conf.d/\n"),
                     ("other.cnf", "[mysqld]\n")])
        self.assertEqual(len(n), 1)
        self.assertIn("extra.cnf", n[0]["reason"])
        self.assertNotIn("conf.d", n[0]["reason"])


class LegacySyntaxSeverity(unittest.TestCase):
    def sev(self, body):
        r = run("ps", [("mycnf", "[mysqld]\n"), ("schema_ddl", "DELIMITER ;;\nCREATE PROCEDURE p() BEGIN " + body + " END ;;\nDELIMITER ;\n")])
        return [f["severity"] for f in r["findings"] if f["check_id"] == "replication.legacy-syntax"]

    def test_statement_is_blocker(self):
        self.assertEqual(self.sev("SHOW SLAVE STATUS;"), ["blocker"])

    def test_function_is_high(self):
        self.assertEqual(self.sev("SELECT WAIT_UNTIL_SQL_THREAD_AFTER_GTIDS('x', 1);"), ["high"])

    def test_event_is_blocker(self):
        r = run("ps", [("mycnf", "[mysqld]\n"), ("schema_ddl", "CREATE EVENT e ON SCHEDULE EVERY 1 DAY DISABLE DO STOP SLAVE;\n")])
        self.assertEqual([f["severity"] for f in r["findings"] if f["check_id"] == "replication.legacy-syntax"], ["blocker"])

    def test_blocker_cites_the_shell_syntax_check(self):
        r = run("ps", [("mycnf", "[mysqld]\n"), ("schema_ddl", "CREATE EVENT e ON SCHEDULE EVERY 1 DAY DISABLE DO STOP SLAVE;\n")])
        urls = [c["url"] for f in r["findings"] for c in f["citations"]]
        self.assertTrue(any("mysql-shell-utilities-upgrade" in u for u in urls))


class AuditAndRemovedOptions(unittest.TestCase):
    def test_more_removed_options_are_blockers(self):
        names = ["relay_log_info_repository", "relay-log-info-file", "master_info_file",
                 "slave_rows_search_algorithms", "show_old_temporals"]
        cnf = "[mysqld]\n" + "".join(f"{n}=x\n" for n in names)
        f = [x for x in run("ps", [("mycnf", cnf)])["findings"] if x["check_id"] == "config.removed-variable"]
        self.assertEqual(len(f), 5)
        self.assertTrue(all(x["severity"] == "blocker" for x in f))

    def test_audit_plugins_get_no_advice(self):
        cnf = "[mysqld]\nplugin-load-add=audit_log.so\nplugin-load-add=audit_log_filter.so\n"
        r = run("ps", [("mycnf", cnf)])
        self.assertNotIn("audit_log", json.dumps(r))


if __name__ == "__main__":
    unittest.main()
