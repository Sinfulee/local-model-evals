"""Retrieval scorer: do chunk vectors or summary vectors find the right document?

Python 3.8+, standard library only.

usage:
    python eval_retrieval.py CORPUS.jsonl QUERIES.jsonl [OUT.json]

CORPUS.jsonl : {"doc": "...", "kind": "chunk" | "summary", "vector": [...]}   (from embed_texts.py)
QUERIES.jsonl: {"id": "...", "kind": "paraphrase" | "cross-doc" | "detail" | ..., "expected": ["doc", ...], "vector": [...]}

For each query and each corpus kind, documents are ranked by their best-scoring vector (dot product; vectors are unit
length, so this is cosine similarity). Reported per query kind and overall:
  first@1      the first expected document is ranked 1st
  first@3      ... within the top 3
  all@5        every expected document is within the top 5 (matters for cross-document queries)
  all@3        every expected document is within the top 3
The queries are written by a person or model that has read the documents, so they are NOT independent of the corpus.
Treat results from a small corpus as a smoke test.
"""
import collections
import json
import sys


def load(p):
    return [json.loads(l) for l in open(p, encoding="utf-8-sig") if l.strip()]


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


if len(sys.argv) < 3:
    sys.exit(__doc__)
corpus, queries = load(sys.argv[1]), load(sys.argv[2])
kinds = sorted({r["kind"] for r in corpus})
stats = {k: collections.defaultdict(lambda: collections.Counter()) for k in kinds}
detail = []
for q in queries:
    exp = set(q["expected"])
    row = dict(id=q["id"], kind=q["kind"], expected=sorted(exp))
    for k in kinds:
        best = {}
        for r in corpus:
            if r["kind"] != k:
                continue
            s = dot(q["vector"], r["vector"])
            if r["doc"] not in best or s > best[r["doc"]]:
                best[r["doc"]] = s
        order = [d for d, _ in sorted(best.items(), key=lambda kv: -kv[1])]
        ranks = sorted(i for i, d in enumerate(order, 1) if d in exp)
        first = ranks[0] if ranks else None
        allr = ranks[-1] if len(ranks) == len(exp) else None
        row[k] = dict(first_rank=first, all_expected_within=allr, top3=order[:3])
        for grp in (q["kind"], "all"):
            c = stats[k][grp]
            c["n"] += 1
            c["first@1"] += first == 1
            c["first@3"] += first is not None and first <= 3
            c["all@3"] += allr is not None and allr <= 3
            c["all@5"] += allr is not None and allr <= 5
    detail.append(row)
for k in kinds:
    print("== vectors of kind:", k)
    for grp in sorted(stats[k], key=lambda g: (g == "all", g)):
        c = stats[k][grp]
        print("  %-12s n=%-3d first@1 %d  first@3 %d  all@3 %d  all@5 %d" % (grp, c["n"], c["first@1"], c["first@3"], c["all@3"], c["all@5"]))
if len(sys.argv) > 3:
    json.dump(dict(summary={k: {g: dict(c) for g, c in v.items()} for k, v in stats.items()}, queries=detail),
              open(sys.argv[3], "w", encoding="utf-8"), indent=1)
