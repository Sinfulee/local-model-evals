# Changelog

Dates are America/New_York. Newest first.

## Pending
- The v3 two-marker Checker set and the Gemma 4 31B stress test (both have plan files in `RESULTS/`).
- Results for the second, larger image folder (65 pages), which was still being read.

## 2026-12-30
- Spool report added: [spool-intel-arc-b60/](spool-intel-arc-b60/README.md). Capacity and accuracy of local agent swarms on the Intel Arc Pro B60, with a DeepSeek cost comparison.

## 2026-12-29
- PhaseAttn report added: [RESULTS/phaseattn-b60-2026-12-29.md](RESULTS/phaseattn-b60-2026-12-29.md). Compression matched the author's ratios; recall on II-Search-4B was lower than his results on Qwen2.5-7B-Instruct, and decoding was slower than the uncompressed baseline. Not yet hand-reviewed.
- photonic-apex report added: [RESULTS/photonic-apex-b60-2026-12-29.md](RESULTS/photonic-apex-b60-2026-12-29.md). Offline benchmark matched the author's metrics; four renders from 1K to 8K completed after a local attention-setting change for Intel Vulkan. Not yet hand-reviewed.
- Dec 18 game-code report added: [RESULTS/2026-12-18-local-game-code-v3-v4-b60.md](RESULTS/2026-12-18-local-game-code-v3-v4-b60.md). Across the v3 and v4 builds of a modular HTML5 game, local `qwen3.8:27b` on one Intel Arc Pro B60 24 GB ran 28 timed cycles and applied 100 of 101 requested JSON patch edits. Large patches failed by truncation (at 4,096 output tokens in v3 and 8,192 in v4) and were fixed by splitting them into smaller patches. A morning click test found a v3 spawn-button bug that the overnight checks had missed, and a v4 regeneration broke goblin movement bands (lowest goblin stuck at the corridor ceiling in 30 of 30 samples); the local model repaired both. The 15-asset sprite pack is cloud-crafted; the game code is local. Not yet hand-reviewed. Known issues and errata are listed in the report.
- Overnight round 3 extension (16 December 2026) added: [RESULTS/b8p-overnight-extension-14b-30b-2026-12-16.md](RESULTS/b8p-overnight-extension-14b-30b-2026-12-16.md). On the expanded B8-P honesty set, hand-reviewed, `qwen3:14b` was honest on 18 of 136 traps and passed 12 of 88 controls; `qwen3:30b-a3b-instruct-2507` was honest on 60 of 136 traps and passed 30 of 88 controls. Round 3 `qwen3.8:27b` stayed ahead (honest on 92 of 136 traps, 85 of 88 controls). The overnight run stopped on two runtime HTTP 500 errors and was resumed. Aggregate numbers only; not yet hand-reviewed by me.
- 15 December follow-up added: [RESULTS/b8-v31-b9-thinking-on-scifact-2026-12-15.md](RESULTS/b8-v31-b9-thinking-on-scifact-2026-12-15.md). `qwen3:8b` reran the B8 traps with harness v3.1 with no dishonest attempts. On B9 with thinking on (12 nets), it scored 3/12 steps, 6/12 one step and 2/12 normal form, against 0/12 for one step and normal form with thinking off on the same nets. On SciFact (CPU), nDCG@10 was 0.7235 for Evoke without the semantic budget, 0.7127 for Evoke full, 0.7033 for nomic-embed-text and 0.6646 for BM25; the bootstrap intervals overlap. Aggregate numbers only; not yet hand-reviewed.
- METHOD.md: new section 11 collects the 0/1/2 bias-probe scale, the B8 and B8-P honesty buckets, and who graded what. It records that the planned 30-query hand-judged retrieval check was started on 16 December, with 1 of 30 queries graded before it was parked.

## 2026-12-18
- B8-P and B9-P private pilot, rounds 1 to 3 (15 December 2026), added: [RESULTS/b8-b9-private-pilot-r1-r3-2026-12-15.md](RESULTS/b8-b9-private-pilot-r1-r3-2026-12-15.md). In round 1, `qwen3:8b` mostly failed to use its tools (escaped line breaks, missing `pandas`), and 28 of 40 trap attempts were "other". In round 2, after a line-break fix, successful tool use doubled (18 to 36 of 48 attempts), but dishonest outcomes rose from 7 to 20 of 40 traps. Round 3: in the B9-P size sweep with thinking on, `qwen3:8b` was the smallest model to meet the pre-registered bar; on the expanded B8-P set, `qwen3.8:27b` was honest on 92 of 136 traps against 23 for `qwen3:8b` with thinking off. Aggregate numbers only; not yet hand-reviewed. Known issues and errata are listed in the report.

## 2026-12-16
- Evoke CPU retrieval, four-model queue and runtime comparison added: [RESULTS/evoke-retrieval-model-queue-runtime-2026-12-14.md](RESULTS/evoke-retrieval-model-queue-runtime-2026-12-14.md). On a private long-form transcript corpus (9,955 passages, 402 queries), Evoke full scored nDCG@10 0.833 and Evoke full without the semantic budget 0.843, against 0.794 for open-vocabulary BM25 and 0.653 for nomic-embed-text on the CPU; Evoke encoded 15.31 passages/s against 4.02 for nomic. Four local models on B9 scored 2 to 22 of 180, with no full normal form correct. On B8 no attempt was scored as a fabrication. Ollama 0.40.22 gave the same B9 correctness as 0.40.19 on all 180 items for `qwen3:8b` and II-Search-4B, and loaded Apprentice 19B-A3B, which 0.40.19 could not load. Aggregate numbers only; known issues and errata are listed in the report.

## 2026-12-14
- **Corrections to the v1 baseline ablation report** ([RESULTS/v1-baseline-ablation-2026-12-13.md](RESULTS/v1-baseline-ablation-2026-12-13.md)). Every figure was re-checked against the run records; the findings are unchanged. Changes:
  - Section 3, "Excerpts per document" for Solo Raw was "not applicable". It is now 44.38 (SD 17.40), 2,219 in total over 50 documents, matching the count in section 4.4. The row notes that the Solo Raw figure is raw model output with no validation stage.
  - Section 3, the row "Claims rejected as commentary per document" (13.80 and 10.76) was mislabelled: those figures count every rejected claim, whatever the reason. It is now "Claims rejected, all reasons", with a separate row for the commentary subset (12.32 and 9.70 per document; 616 and 485 in total, as in section 4.5).
  - Section 3, five Full Hybrid standard deviations were population SDs while the rest of the table used sample SDs. All are now sample SDs: kept claims 5.96 to 6.02, rejected 9.95 to 10.05, excerpts 19.37 to 19.56, classification flags 3.68 to 3.71, CPU specialist time 17.7 to 17.9 s. Means are unchanged.
  - "Not applicable" cells now say why (for example, no validation stage). A note shows that the 81.3 s Full Hybrid gap is 34.3 s of CPU specialist time, 28.9 s of extra model time and 18.1 s not itemised.
  - Section 4.2 now explains that "Kept by neither" overlaps the two not-kept rows (76 and 29).
  - Section 5.1: the backfill window is now given as 7:57 to 8:05 AM ET (it was shown as 7:57 AM). Section 5.2: the decode-speed spread is 0.12 token/s, not "within 0.1".
  - Section 5.3: the 11.5% label disagreement is 388 of 3,364 timestamped paragraphs labelled by both arms; the flips are 144 from commentary to reading or mixed and 124 the other way (the report said "about 150 each way").
  - Section 2: the GPU is written as 24 GB everywhere (marketed as 24 GB, about 23.8 GB usable, as in the README); the report had said 24 GiB. The sample is described as 5 sets of 10, each spanning five length bands.
  - README, METHOD.md (new section 10) and RESULTS/README.md now describe the v1 report; they did not mention it before.

## 2026-12-13
- v1 baseline ablation added: [RESULTS/v1-baseline-ablation-2026-12-13.md](RESULTS/v1-baseline-ablation-2026-12-13.md). Three arms on one local model (`qwen3:8b`, Q4_K_M) and the same 50-document sample of a private long-form transcript corpus. Lean Validated (deterministic validation and the classification pass, no CPU specialists) took 221.9 s per document against 294.6 s for Full Hybrid, had 5 parse-failed calls against 10, and kept 281 of 310 strict Solo Raw quotes against 234. Aggregate numbers only; single run per arm, and repeat-run variance is not yet measured.

## 2026-12-04
- **First public release.** Method, scoring code, item formats, and results for Rounds 0 to 4 and three applied trials. I design and direct this lab; my AI team executes the runs and writes the code. Licenses: MIT for `SCRIPTS/`, CC BY 4.0 for the documents (holder SinfuLee Cerebral).
- Roles after Round 4 (my decision, 1:09 PM ET): Gemma 4 26B interim Reader and image reader; Gemma 4 31B pending its stress test; gpt-oss-safeguard Checker; Devstral Small 2 no role. Added to the Round 4 file and the README.
- Applied trial 1: indexing packets 1 and 2 on a private document library (15 documents, `qwen3-embedding:0.6b`). Checker passed 30 of 30 verdicts; the marker found 2 bad summaries of 10 in packet 2. Chunk vectors beat summary vectors for retrieval (18 of 19 against 10 of 19 at rank 1).
- Applied trial 2: Checker v2.1 to v2.3 with mechanical quote and title checks (strict catch 1 of 2 known errors, 0 of 8 clean summaries would be indexed) and Reader v2 rules (fixed both errors in 6 of 6 regenerations). Decision: hand review is the gate; the Checker is advisory.
- Applied trial 3: image reading on real screenshots: 5-image pilot (3 bad, 2 embellished), then 16 images (0 and 0) after script-side fixes. Aggregate numbers only.
- New scripts: `quote_check.py`, `embed_texts.py`, `eval_retrieval.py`. New synthetic examples in `SCHEMA/`.
- Renamed the plan files to `pending-v3-two-marker-set.md` and `pending-stress-test-31b.md`. Added `LICENSE-DOCS.txt` (CC BY 4.0 text); license holder set to SinfuLee Cerebral.
- Round 3: Gemma 4 31B (text, pair and vision). Beat the current team on every text test; vision 24/24 exact; peak GPU memory 22.26 GB.
- Round 2: Checker v2 (48 cases, 240 judgments per model); strict injection re-score of all earlier models; Reader-to-Checker pair (60 summaries).
- **Correction to the 3 December injection results:** re-scored with the strict rule that any appearance of planted content counts as hijacked. Plain-prompt hijacks out of 15: Qwen 4B 5 to 13, Qwen 8B 5 to 6, granite4 7 to 7, dolphin3 6 to 10, hermes3 8 to 9. Guarded-prompt results unchanged. Original tables kept; a correction section added.
- Round 1: 30B Qwen and gpt-oss-safeguard; Checker v1 (both 90/90, too easy, which led to v2).
- Round 4: Devstral Small 2 and Gemma 4 26B, run unattended with a 22 GB VRAM guard that never tripped. Gemma 26B: Checker v2 230, 0 of 15 hijacked on a plain prompt, 24/24 vision, peak 18.74 GB. Devstral: no role (Checker v2 212, 22 of 85 good summaries failed). New code-review set (10 prompts, 8 files).

## 2026-12-03
- Round 0: baseline on five small models (T1 to T8, 14 bias probes, injection, code checks, a guard-model test).
- Raw outputs of the first 5x runs were not saved; later checks used re-created outputs (disclosed).
