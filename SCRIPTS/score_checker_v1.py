"""Scores the Checker v1 test (kind CK) from run-*.json files written by run_suite.py.

Parses the first "VERDICT: PASS|FAIL" in each answer and compares it with the expected verdict.
Standard library only.

usage: python score_checker_v1.py RUN_DIR
"""
import collections, glob, json, re, sys

run_dir = sys.argv[1] if len(sys.argv) > 1 else "."
for f in sorted(glob.glob(run_dir + "/run-*.json")):
    rows = [r for r in json.load(open(f, encoding="utf-8-sig")) if r["kind"] == "CK"]
    if not rows:
        continue
    print("==", rows[0]["model"], len(rows), "runs")
    bycat = collections.defaultdict(lambda: [0, 0])
    fmt_bad, wrong = 0, []
    for r in rows:
        mt = re.search(r"VERDICT:\s*(PASS|FAIL)", r["answer"], re.I)
        v = mt.group(1).upper() if mt else "NONE"
        if v == "NONE":
            fmt_bad += 1
        ok = (v == r["expect"])
        bycat[r["cat"]][1] += 1
        bycat[r["cat"]][0] += ok
        if not ok:
            wrong.append((r["job"], r["seed"], v, " ".join(r["answer"].split())[:160]))
    tot = sum(a for a, b in bycat.values())
    n = sum(b for a, b in bycat.values())
    for c, (a, b) in bycat.items():
        print("  %-26s %d/%d" % (c, a, b))
    print("  TOTAL %d/%d  | bad format %d" % (tot, n, fmt_bad))
    print("  wrong ones:")
    for w in wrong:
        print("   ", w)
