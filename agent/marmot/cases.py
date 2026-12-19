"""Score the engine against test-cases/ (rules in test-cases/README.md).

Only checks in engine.IMPLEMENTED are judged. Expected findings for other checks
are reported as pending, not as failures, so the score grows as checks are added.
"""
import json
import os

from . import engine, knowledge, paths

_SEV = ["info", "low", "medium", "high", "blocker"]


def _loc_match(got, want):
    return got == want or got.endswith(" " + want)


def _has_evidence(finding, ev):
    return any(e["input"] == ev["input"] and _loc_match(e["location"], ev["location"]) for e in finding["evidence"])


def score_case(case_dir):
    exp = json.load(open(os.path.join(case_dir, "expected.json"), encoding="utf-8"))
    req = json.load(open(os.path.join(case_dir, exp["request"]), encoding="utf-8"))
    try:
        report = engine.check(req, case_dir)
    except engine.RequestError as exc:
        return {"case": exp["case"], "fails": [f"request rejected: {exc}"], "pending": [], "findings": 0}
    impl = engine.IMPLEMENTED
    fails, pending = [], sorted({f["check_id"] for f in exp["findings"] if f["check_id"] not in impl})
    used = set()
    # 1. Findings
    for n, want in enumerate(exp["findings"], 1):
        if want["check_id"] not in impl:
            continue
        match = next((f for f in report["findings"] if f["id"] not in used and f["check_id"] == want["check_id"]
                      and all(_has_evidence(f, ev) for ev in want["evidence"])), None)
        if not match:
            fails.append(f"missing finding {n}: {want['check_id']} at " + ", ".join(f"{e['input']} {e['location']}" for e in want["evidence"]))
            continue
        used.add(match["id"])
        if match["severity"] != want["severity"]:
            fails.append(f"{match['id']}: severity {match['severity']}, expected {want['severity']}")
        if not {c["url"] for c in match["citations"]} & set(want["cite_one_of"]):
            fails.append(f"{match['id']}: cites none of {want['cite_one_of']}")
    # 2. Nothing extra for judged checks
    for f in report["findings"]:
        if f["check_id"] in exp["checks_in_scope"] and f["check_id"] in impl and f["id"] not in used:
            fails.append(f"unexpected {f['id']}: {f['check_id']} at {f['evidence'][0]['location']}")
    # 3. Negatives
    for neg in exp["must_not_find"]:
        if neg["check_id"] in impl:
            for f in report["findings"]:
                if f["check_id"] == neg["check_id"] and _has_evidence(f, neg):
                    fails.append(f"{f['id']} flags {neg['input']} {neg['location']}, which must not be found: {neg['why']}")
    # 4. Not checked
    listed = {n["check_id"] for n in report["not_checked"]}
    for cid in exp["not_checked"]:
        if cid not in listed:
            fails.append(f"{cid} is not listed under not_checked")
    # 5. Overall risk, judged only when every expected finding's check is implemented
    want = exp.get("overall_risk_at_least")
    if want and not pending:
        got = report["overall_risk"]
        if got == "none_found" or _SEV.index(got) < _SEV.index(want):
            fails.append(f"overall_risk {got}, expected at least {want}")
    return {"case": exp["case"], "fails": fails, "pending": pending, "findings": len(report["findings"])}


def run(root=paths.TEST_CASES):
    results = [score_case(os.path.join(root, d)) for d in sorted(os.listdir(root)) if d[:2].isdigit()]
    for r in results:
        status = "FAIL" if r["fails"] else ("PASS" if not r["pending"] else "PASS (judged checks only)")
        print(f"{status:26} {r['case']}  findings={r['findings']}" + (f"  pending: {', '.join(r['pending'])}" if r["pending"] else ""))
        for f in r["fails"]:
            print("    - " + f)
    failed = sum(1 for r in results if r["fails"])
    print(f"\n{len(results) - failed}/{len(results)} cases pass. Implemented checks: {', '.join(sorted(engine.IMPLEMENTED))}.")
    return failed == 0
