"""Unit tests. Run from agent/: python3 -m unittest discover -s tests -t ."""
import json
import unittest

from marmot import cases, engine, knowledge, mycnf, paths, schema
from marmot.redact import Redactor, is_secret_option


def req(*mycnfs, product="ps", target="8.4"):
    return {"marmot_request_version": "0.1", "product": product, "target_version": target,
            "inputs": [{"kind": "mycnf", "content": c} for c in mycnfs]}


def flagged(report):
    return [f["evidence"][0]["excerpt"] for f in report["findings"]]


class MyCnf(unittest.TestCase):
    def test_groups_comments_and_includes(self):
        p = mycnf.parse("# c\n; c\nskip=1\n[client]\nold=1\n[mysqld]\nlog-bin\n!include /x.cnf\n[mysqld-8.4]\na=1\n[mysqld2]\nb=2\n[mysqld_safe]\nc=3\n")
        self.assertEqual([o.name for o in p.server_options()], ["log-bin", "a", "b"])
        self.assertEqual(p.includes, [(8, "!include /x.cnf")])
        self.assertIsNone(p.options[1].value)

    def test_normalize(self):
        self.assertEqual(mycnf.normalize("Expire-Logs-Days"), "expire_logs_days")


class RemovedVariable(unittest.TestCase):
    def test_client_group_not_flagged(self):
        self.assertEqual(flagged(engine.check(req("[client]\nold=1\n[mysqld]\nport=3306\n"))), [])

    def test_dashed_prefix_and_bare_options(self):
        r = engine.check(req("[mysqld]\nexpire-logs-days=1\ninnodb_api_enable_binlog=1\nold\n"))
        self.assertEqual(flagged(r), ["expire-logs-days=1", "old", "innodb_api_enable_binlog=1"])  # by severity
        self.assertEqual(r["overall_risk"], "blocker")

    def test_every_finding_cites_the_checklist(self):
        r = engine.check(req("[mysqld]\nhave_ssl=1\n"))
        urls = {c["url"] for c in r["findings"][0]["citations"]}
        self.assertIn("https://docs.percona.com/percona-server/8.4/upgrade-checklist-8.4.html", urls)

    def test_no_mycnf_means_not_checked(self):
        r = engine.check({"marmot_request_version": "0.1", "product": "pxc",
                          "inputs": [{"kind": "show_variables", "content": "expire_logs_days\t0\n"}]})
        self.assertEqual(r["findings"], [])
        self.assertEqual(r["overall_risk"], "none_found")
        nc = {n["check_id"]: n for n in r["not_checked"]}
        self.assertEqual(nc["config.removed-variable"]["needs"], ["mycnf"])


class Gating(unittest.TestCase):
    def test_target_range(self):
        e = {"products": ["pxc"], "applies_to_target": {"from": "8.4.11", "before": "8.4.13"}}
        self.assertTrue(knowledge.applies(e, "pxc", "8.4.11"))
        self.assertTrue(knowledge.applies(e, "pxc", "8.4.12-12"))
        self.assertFalse(knowledge.applies(e, "pxc", "8.4.13"))
        self.assertFalse(knowledge.applies(e, "pxc", "8.4"))  # bare 8.4 means latest
        self.assertFalse(knowledge.applies(e, "ps", "8.4.11"))

    def test_pk_ddl_listed_only_for_affected_targets(self):
        ids = lambda t: {n["check_id"] for n in engine.check(req("[mysqld]\n", product="pxc", target=t))["not_checked"]}
        self.assertIn("cluster.pk-ddl-blocked", ids("8.4.11"))
        self.assertNotIn("cluster.pk-ddl-blocked", ids("8.4"))


class Redaction(unittest.TestCase):
    def test_secret_segments(self):
        self.assertTrue(is_secret_option("wsrep_sst_auth"))
        self.assertTrue(is_secret_option("ssl-key"))
        self.assertFalse(is_secret_option("default_authentication_plugin"))
        self.assertFalse(is_secret_option("keyring_file_data"))

    def test_hosts_and_ips_stable(self):
        self.assertEqual(Redactor().text("db1.example.com 192.0.2.1 192.0.2.1 my.cnf"), "<host-1> <ip-1> <ip-1> my.cnf")


class Inputs(unittest.TestCase):
    def test_rejects_insert(self):
        with self.assertRaises(engine.RequestError):
            engine.check({"marmot_request_version": "0.1", "product": "ps",
                          "inputs": [{"kind": "mycnf", "content": "[mysqld]\n"}, {"kind": "schema_ddl", "content": "INSERT INTO t VALUES (1);"}]})


class Reports(unittest.TestCase):
    def test_reports_match_schema_and_cases_pass(self):
        with open(paths.REPORT_SCHEMA, encoding="utf-8") as fh:
            rep_schema = json.load(fh)
        r = engine.check(req("[mysqld]\nexpire_logs_days=1\n"))
        self.assertEqual(schema.errors(r, rep_schema), [])
        import io, contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(cases.run())


if __name__ == "__main__":
    unittest.main()
