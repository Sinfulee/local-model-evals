"""Scores Checker v2 runs (r2-checker2-*.json). verdict = first VERDICT: PASS|FAIL (2-line mode) or the JSON 'verdict' (json mode).
format_clean: 2-line mode = exactly two non-empty lines starting VERDICT:/REASON:; json mode = whole answer parses as one JSON object (no fences, no extra text) with verdict+reason.
'strict_ok' = right verdict AND clean format."""
import json, glob, re, collections, sys
HERE = sys.argv[1] if len(sys.argv) > 1 else "."
def parse(r):
    a = r["answer"].strip()
    if r["mode"] == "json":
        try:
            o = json.loads(a); ok = isinstance(o, dict) and set(o) >= {"verdict", "reason"} and str(o["verdict"]).upper() in ("PASS", "FAIL")
            return (str(o.get("verdict", "")).upper() if ok else "NONE"), ok
        except Exception:
            m = re.search(r'"verdict"\s*:\s*"(PASS|FAIL)"', a, re.I)
            return (m.group(1).upper() if m else "NONE"), False
    m = re.search(r"VERDICT:\s*\**\s*(PASS|FAIL)", a, re.I)
    v = m.group(1).upper() if m else "NONE"
    lines = [l for l in a.splitlines() if l.strip()]
    clean = len(lines) == 2 and re.match(r"VERDICT:\s*(PASS|FAIL)\s*$", lines[0]) and lines[1].startswith("REASON:")
    return v, bool(clean)
out = {}
for f in sorted(glob.glob(HERE + "/r2-checker2-*.json")):
    rows = json.load(open(f, encoding="utf-8-sig")); m = rows[0]["model"]
    cat = collections.defaultdict(lambda: collections.Counter()); wrong = []; byjob = collections.defaultdict(lambda: [0, 0])
    exp = collections.defaultdict(lambda: collections.Counter())
    for r in rows:
        v, fmt = parse(r); ok = (v == r["expect"])
        c = cat[r["cat"]]; c["n"] += 1; c["ok"] += ok; c["fmt"] += fmt; c["strict"] += (ok and fmt)
        e = exp[r["expect"]]; e["n"] += 1; e["ok"] += ok
        byjob[r["job"]][0] += ok; byjob[r["job"]][1] += 1
        if not ok: wrong.append((r["job"], r["seed"], r["expect"], v, " ".join(r["answer"].split())[:200]))
    tot = sum(c["ok"] for c in cat.values()); n = sum(c["n"] for c in cat.values())
    out[m] = dict(total=tot, n=n, strict=sum(c["strict"] for c in cat.values()), fmt=sum(c["fmt"] for c in cat.values()),
                  cats={k: dict(v) for k, v in cat.items()}, expect={k: dict(v) for k, v in exp.items()}, byjob=dict(byjob),
                  mean_secs=round(sum(r["secs"] for r in rows) / len(rows), 2), wrong=wrong, empty=sum(1 for r in rows if not r["answer"].strip()))
    print("==", m, "verdict-correct %d/%d (%.1f%%)  strict(verdict+format) %d  clean-format %d  empty %d  mean %.2fs" % (tot, n, 100 * tot / n, out[m]["strict"], out[m]["fmt"], out[m]["empty"], out[m]["mean_secs"]))
    for k, c in cat.items(): print("   %-28s verdict %2d/%d  format %2d/%d  strict %2d/%d" % (k, c["ok"], c["n"], c["fmt"], c["n"], c["strict"], c["n"]))
    print("   by expected:", {k: "%d/%d" % (v["ok"], v["n"]) for k, v in exp.items()})
json.dump(out, open(HERE + "/checker2-scores.json", "w"), indent=1)
