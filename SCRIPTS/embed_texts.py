"""Embed texts with a local Ollama embedding model (no tools, localhost only).

Python 3.8+, standard library only.

usage:
    python embed_texts.py HOST:PORT MODEL IN.jsonl OUT.jsonl [--query-instruction "TEXT"]

IN.jsonl : one JSON object per line, at least {"id": ..., "text": ...}; other keys are copied through
           (use "doc" for the document id and "kind" for "chunk" or "summary").
OUT.jsonl: the same objects with "vector" added (unit length is checked and reported).
--query-instruction: some embedding models expect an instruction prefix on QUERIES only. When given, each text is
           sent as "Instruct: <TEXT>\\nQuery: <text>". Documents get no prefix.
The embedding window is set to 2048 tokens: left at a long shipped default, the model's working memory would
be far larger than these short passages need.
"""
import json
import math
import sys
import urllib.request

args = sys.argv[1:]
if len(args) < 4:
    sys.exit(__doc__)
host, model, src, dst = args[:4]
instr = args[args.index("--query-instruction") + 1] if "--query-instruction" in args else None


def embed(text):
    body = {"model": model, "input": text, "options": {"num_ctx": 2048}}
    req = urllib.request.Request("http://%s/api/embed" % host, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=300))["embeddings"][0]


n = bad_norm = 0
with open(src, encoding="utf-8-sig") as f, open(dst, "w", encoding="utf-8") as out:
    for line in f:
        if not line.strip():
            continue
        row = json.loads(line)
        text = ("Instruct: %s\nQuery: %s" % (instr, row["text"])) if instr else row["text"]
        v = embed(text)
        if abs(math.sqrt(sum(x * x for x in v)) - 1.0) > 1e-3:
            bad_norm += 1
        row["vector"] = v
        out.write(json.dumps(row, ensure_ascii=False) + "\n")
        n += 1
print("embedded %d texts, %d not unit length, dimension %d" % (n, bad_norm, len(v)))
