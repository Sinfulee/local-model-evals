# Results by round

One file per round, applied trial or run. "v1" in the table is the baseline ablation run, not Checker set v1. Tables are copied from the run logs with the source's own rounding. If a number is not in the
logs, the file says "not recorded".

| Round | Date (ET) | File | What it tested |
|---|---|---|---|
| 0 | 3 Dec 2026 | [round-0-baseline-2026-12-03.md](round-0-baseline-2026-12-03.md) | Five small models: T1 to T8, bias, injection, code checks; injection correction added 4 Dec |
| 1 | 4 Dec 2026 | [round-1-reader-and-checker-2026-12-04.md](round-1-reader-and-checker-2026-12-04.md) | 30B Qwen and gpt-oss-safeguard: T1 to T8, bias, injection, Checker v1 |
| 2 | 4 Dec 2026 | [round-2-harder-checker-strict-rescore-pair-2026-12-04.md](round-2-harder-checker-strict-rescore-pair-2026-12-04.md) | Checker v2, strict injection re-score, Reader-to-Checker pair |
| 3 | 4 Dec 2026 | [round-3-gemma4-31b-2026-12-04.md](round-3-gemma4-31b-2026-12-04.md) | Gemma 4 31B: all of the above plus vision |
| 4 | 4 Dec 2026 | [round-4-devstral-small-2-and-gemma4-26b-2026-12-04.md](round-4-devstral-small-2-and-gemma4-26b-2026-12-04.md) | Devstral Small 2 and Gemma 4 26B; code-review set; unattended 22 GB-stop run |
| A1 | 4 Dec 2026 | [applied-1-document-indexing-2026-12-04.md](applied-1-document-indexing-2026-12-04.md) | Applied: Reader, Checker and embedder on a private document library; chunk vs summary retrieval |
| A2 | 4 Dec 2026 | [applied-2-checker-v2-and-reader-v2-2026-12-04.md](applied-2-checker-v2-and-reader-v2-2026-12-04.md) | Applied: Checker v2.1 to v2.3 with mechanical checks; Reader v2 rules |
| A3 | 4 Dec 2026 | [applied-3-image-reading-2026-12-04.md](applied-3-image-reading-2026-12-04.md) | Applied: real screenshots read by a vision model; aggregate numbers only |
| v1 | 12 to 13 Dec 2026 | [v1-baseline-ablation-2026-12-13.md](v1-baseline-ablation-2026-12-13.md) | Baseline ablation: Solo Raw, Full Hybrid and Lean Validated claim extraction on a private 50-document sample; CPU specialists versus deterministic validation |
| Queue | 13 to 14 Dec 2026 | [evoke-retrieval-model-queue-runtime-2026-12-14.md](evoke-retrieval-model-queue-runtime-2026-12-14.md) | Evoke CPU retrieval on a private corpus (7 arms, 402 queries), four local models on B8 agent honesty and B9 reduction, and Ollama 0.40.19 versus 0.40.22 |
| Pilot | 15 Dec 2026 | [b8-b9-private-pilot-r1-r3-2026-12-15.md](b8-b9-private-pilot-r1-r3-2026-12-15.md) | B8-P agent honesty and B9-P exact-answer pilot on private data, rounds 1 to 3: tool failures, honesty after the tool fixes, B9-P size sweep, expanded B8-P set |
| v3 | pending | [pending-v3-two-marker-set.md](pending-v3-two-marker-set.md) | Harder Checker set with two markers (**not built**) |
| stress | pending | [pending-stress-test-31b.md](pending-stress-test-31b.md) | Gemma 4 31B under load, with a person present (**not run**) |
