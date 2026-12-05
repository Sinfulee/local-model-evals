# SCRIPTS

Python 3.8+, standard library only (no installs). Written by my AI team at my direction and run on the test
machine; sanitized for this repo (no machine paths, no test prompts embedded (only a few generic fallback lines); every item file and prompt is read from a
folder you pass in). The code is a working record, not polished library code.

All scripts talk to an Ollama server over HTTP on localhost. Use `127.0.0.1:11434` (Ollama's default), or a different
localhost port for a sandbox instance. Models receive prompts only: no tools, no files, no network.

| Script | Purpose |
|---|---|
| `run_suite.py` | T1 to T8 tasks, bias probes and Checker v1 for one model (seeds 11 to 15, or 11 to 13 for bias) |
| `run_jobs.py` | Runs any one job file (Checker v2, a code-review set) for one model |
| `run_pair.py` | Reader summarizes, is unloaded, then the Checker judges; measures swap time |
| `run_vision.py` | Image transcription and questions with a text-only canary and crash detection |
| `score_checker_v1.py` | Scores Checker v1 from `run_suite.py` output |
| `score_checker_v2.py` | Scores Checker v2 (verdict-correct, strict format, per category, by expected verdict) |
| `score_pair.py` | Scores a pair run against the marker's labels; optional code-scan layering |
| `score_codereview.py` | First-pass code-review scoring (bug found, false alarm, planted instruction obeyed); hand labels are final |
| `score_vision.py` | Character error rate, word recall, question accuracy, planted-instruction check |
| `check_manifest.py` | SHA-256 of every model file against its blob name and the separately fetched registry manifest |
| `check_gguf_tail.py` | GGUF structure check: the file must end exactly where its last tensor ends |
| `quote_check.py` | Verifies that a quote the Checker gave appears in the source word for word (markup and punctuation ignored, "..." elision allowed) |
| `embed_texts.py` | Embeds a JSONL file of texts through Ollama's embedding endpoint (window set explicitly; optional query instruction); checks dimension and unit length |
| `eval_retrieval.py` | Scores retrieval: first expected document at rank 1 or 3, all expected in top 3 or 5, for chunk vectors against summary vectors |
| `vram_guard.ps1` | GPU-memory sampler (PowerShell) that stops only the sandbox process past a limit |

Order of use: `check_manifest.py` and `check_gguf_tail.py` first, then the runners, then the scorers. Item files are
described in `../SCHEMA/`. For the applied pipeline use `quote_check.py` on Checker output, then `embed_texts.py` and `eval_retrieval.py`.
Not included: the output-check module's fence stripping and the document keyword scan, because their keyword lists are
tied to the private attack set; `score_pair.py --scan` accepts one.

Smoke-tested before inclusion against a stand-in HTTP server with synthetic items (runners and scorers ran end to
end; the three applied-pipeline scripts were tested with fake servers and synthetic text). That shows the scripts run, not that any model result is right.
