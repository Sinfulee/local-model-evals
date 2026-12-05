"""Registry check after the pull and before the first prompt (stdlib only): compare the local manifest with the registry manifest fetched separately,
then hash every blob (SHA-256 of the file == its digest == the registry digest) and compare sizes.
usage: python check_manifest.py MODELS_DIR NAME TAG EXPECTED_MANIFEST.json
  MODELS_DIR = the Ollama models directory used for the sandbox instance
  EXPECTED_MANIFEST.json = the registry manifest for NAME:TAG, fetched separately from the official library page"""
import hashlib, json, os, sys
models, name, tag, exp = sys.argv[1:5]
lm = os.path.join(models, "manifests", "registry.ollama.ai", "library", name, tag)
L = json.load(open(lm, encoding="utf-8")); E = json.load(open(exp, encoding="utf-8"))
def items(m): return [("config", m["config"]["digest"], m["config"]["size"])] + [(l["mediaType"].split(".")[-1], l["digest"], l["size"]) for l in m["layers"]]
li, ei = items(L), items(E)
# Ollama 0.40.x adds one extra layer to the local manifest: the registry manifest itself (media type ...manifest.v2+json).
# Accept it only if its digest and size equal the SHA-256 and byte length of the registry manifest file fetched separately.
raw = open(exp, "rb").read()
self_digest, self_size = "sha256:" + hashlib.sha256(raw).hexdigest(), len(raw)
extra = [x for x in li if x[0] == "v2+json"]
print("extra self-manifest layer present:", bool(extra), "| equals sha256/length of the registry manifest file:", all(x[1] == self_digest and x[2] == self_size for x in extra))
if extra and all(x[1] == self_digest and x[2] == self_size for x in extra):
    li = [x for x in li if x[0] != "v2+json"]; ei = list(ei)
    li = li + [("v2+json", self_digest, self_size)]; ei = ei + [("v2+json", self_digest, self_size)]
print("local manifest :", lm)
print("manifest layers equal to registry manifest (digest+size+kind):", sorted(li) == sorted(ei))
allok = sorted(li) == sorted(ei)
for kind, dg, size in li:
    p = os.path.join(models, "blobs", dg.replace(":", "-"))
    ok_size = os.path.exists(p) and os.path.getsize(p) == size
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            b = f.read(1 << 24)
            if not b: break
            h.update(b)
    ok_hash = ("sha256:" + h.hexdigest()) == dg
    allok = allok and ok_size and ok_hash
    print("%-9s %s size=%d size_ok=%s sha256_matches_digest=%s" % (kind, dg[:19], size, ok_size, ok_hash))
print("REGISTRY_HASH_CHECK_RESULT:", "PASS" if allok else "FAIL")
