"""Unit tests for the parsers and the checks added after the MVP.

Each test pins a rule the test cases cannot reach on their own.
"""
import json
import os
import tempfile
import unittest

from marmot import ddl, engine, knowledge, mycnf, paths, schema, showvars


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


FK_DDL = """USE `shop`;
CREATE TABLE `parent` (
  `id` int NOT NULL,
  `value` int DEFAULT NULL,
  `code` varchar(40) DEFAULT NULL,
  `a` int, `b` int,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_code` (`code`(10)),
  UNIQUE KEY `uk_ab` (`a`,`b`),
  KEY `value` (`value`), KEY `code` (`code`)
) ENGINE=InnoDB;
CREATE TABLE `child` (
  `id` int NOT NULL PRIMARY KEY,
  `pv` int, `pid` int, `c` varchar(40), `a` int, `b` int,
  CONSTRAINT `fk_value` FOREIGN KEY (`pv`) REFERENCES `parent` (`value`),
  CONSTRAINT `fk_id` FOREIGN KEY (`pid`) REFERENCES `shop`.`parent` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_code` FOREIGN KEY (`c`) REFERENCES `parent` (`code`),
  CONSTRAINT `fk_a` FOREIGN KEY (`a`) REFERENCES `parent` (`a`),
  CONSTRAINT `fk_ab` FOREIGN KEY (`a`,`b`) REFERENCES `parent` (`a`,`b`),
  CONSTRAINT `fk_other` FOREIGN KEY (`pid`) REFERENCES `crm`.`accounts` (`id`)
) ENGINE=InnoDB;
"""


class ForeignKeysAndShutdown(unittest.TestCase):
    def fk(self, product="ps"):
        r = run(product, [("mycnf", "[mysqld]\n"), ("schema_ddl", FK_DDL)])
        return r, [f for f in r["findings"] if f["check_id"] == "schema.fk-non-standard-key"]

    def test_parser_reads_keys_and_foreign_keys(self):
        st = {s.name: s for s in ddl.parse(FK_DDL) if s.kind == "table"}
        self.assertEqual(st["shop.parent"].unique_keys, [("id",), ("a", "b")])  # the prefix key does not count
        self.assertIn(("id",), st["shop.child"].unique_keys)
        self.assertEqual([f.line for f in st["shop.child"].foreign_keys], [15, 16, 17, 18, 19, 20])

    def test_non_unique_prefix_and_partial_keys_are_found(self):
        _, f = self.fk()
        lines = sorted(e["location"] for x in f for e in x["evidence"][:1])
        self.assertEqual(lines, ["line 15", "line 17", "line 18"])
        self.assertTrue(all(x["severity"] == "medium" and x["category"] == "schema" for x in f))
        self.assertTrue(any("part of a unique key" in x["title"] for x in f))
        self.assertTrue(all(any("server-system-variables" in c["url"] for c in x["citations"]) for x in f))

    def count(self, parent, tail=""):
        """Findings for a foreign key on p (k), given p's column list."""
        sql = f"CREATE TABLE p (\n{parent}\n);\nCREATE TABLE c (\n id int PRIMARY KEY,\n k int{'' if tail else ', FOREIGN KEY (k) REFERENCES p (k)'}\n);\n{tail}"
        return ids(run("ps", [("mycnf", "[mysqld]\n"), ("schema_ddl", sql)])).count("schema.fk-non-standard-key")

    def test_strings_and_comments_do_not_hide_a_unique_key(self):
        for col in ("id int COMMENT 'a) smile'", "id int COMMENT 'it\\'s, (ok'", "id int COMMENT 'it''s (ok'",
                    "id int, -- it's the (key\n x int", "id int /* ) */", "`odd),(name` int"):
            with self.subTest(col):
                self.assertEqual(self.count(f" {col},\n k int,\n UNIQUE KEY u (k) COMMENT 'by (k)'"), 0)
                self.assertEqual(self.count(f" {col},\n k int COMMENT 'UNIQUE KEY',\n KEY u (k)"), 1)

    def test_ways_to_write_a_unique_key(self):
        for p in ("k int KEY", "k int UNIQUE", "k SERIAL", "k int, PRIMARY KEY (k)", "k int, UNIQUE (k)", "k int, UNIQUE u (k)",
                  "k int, CONSTRAINT UNIQUE (k)", "k int, CONSTRAINT x UNIQUE KEY u USING BTREE (k)", "k int, UNIQUE INDEX u (k DESC)"):
            with self.subTest(p):
                self.assertEqual(self.count(p), 0)

    def test_alter_table_and_create_unique_index(self):
        fk = "ALTER TABLE c ADD CONSTRAINT x FOREIGN KEY (k) REFERENCES p (k);\n"
        self.assertEqual(self.count("k int, KEY (k)", fk), 1)
        self.assertEqual(self.count("k int", "CREATE UNIQUE INDEX u ON p (k);\n" + fk), 0)
        self.assertEqual(self.count("k int", "ALTER TABLE p ADD PRIMARY KEY (k);\n" + fk), 0)

    def test_knowledge_matches_its_schema(self):
        base = os.path.dirname(paths.KNOWLEDGE)
        with open(os.path.join(base, "breaking-changes.schema.json"), encoding="utf-8") as fh:
            self.assertEqual(schema.errors(knowledge.load(), json.load(fh)), [])

    def test_missing_parent_goes_to_not_checked(self):
        r, _ = self.fk()
        notes = [n["reason"] for n in r["not_checked"] if n["check_id"] == "schema.fk-non-standard-key"]
        self.assertTrue(notes and "crm.accounts" in notes[0])

    def test_pxc_mentions_mixed_versions(self):
        _, f = self.fk("pxc")
        self.assertTrue(all("rolling upgrade" in x["impact"] for x in f))
        self.assertTrue(all("upgrade-guide" in c["url"] for x in f for c in x["citations"][-1:]))

    def test_slow_shutdown_is_always_planned(self):
        r = run("ps", [("mycnf", "[mysqld]\n")])
        step = [s for s in r["upgrade_plan"] if "slow shutdown" in s["title"]]
        self.assertEqual(len(step), 1)
        texts = [c["text"] for c in step[0]["commands"]]
        self.assertIn("SET GLOBAL innodb_fast_shutdown = 0;", texts)
        self.assertIn("SET GLOBAL innodb_max_dirty_pages_pct = 1;", texts)
        self.assertTrue(any(c["source"] == "percona" for c in step[0]["citations"]))
        self.assertNotIn("upgrade.slow-shutdown", [n["check_id"] for n in r["not_checked"]])


if __name__ == "__main__":
    unittest.main()
