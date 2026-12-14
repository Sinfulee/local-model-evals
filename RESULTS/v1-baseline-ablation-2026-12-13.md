# v1 Baseline Ablation: deterministic validation versus a CPU specialist stack for LLM-based claim extraction (12 to 13 December 2026)

**Author:** SinfuLee Cerebral. I design and direct this lab; my AI team executes the runs and the analysis under my rules (see [CREDITS.md](../CREDITS.md)).
Times are America/New_York (ET). Method and settings: [METHOD.md](../METHOD.md), section 10.
**Scope:** one local model, one GPU, one private corpus, one fixed seed, 50 documents, three arms, one run of each arm. Read the [caveats](#5-methodology-and-caveats) before quoting any number.

---

## At a glance

| Measure (50 documents, `qwen3:8b`, seed 20261212) | Solo Raw | Full Hybrid | Lean Validated (Arm 3) |
|---|---|---|---|
| Wall time per document, s | 213.2 | 294.6 | **221.9** |
| Parse-failed calls, total | 6 | 10 | **5** |
| Kept claims per document | not applicable (no validation stage) | 8.82 | **8.96** |
| Strict Solo Raw quotes kept (of 310) | not applicable (the set is built from Solo Raw's own quotes) | 234 (75%) | **281 (91%)** |
| Genuine Full Hybrid misses recovered (of 27) | not applicable (the 27 are defined as Full Hybrid's misses) | not applicable (the 27 are defined as Full Hybrid's misses) | **22** |

## 1. Executive summary

A pipeline that extracts quoted claims and labelled excerpts from long-form spoken transcripts can be built three ways on one consumer GPU. This report compares them on the same 50 documents with the same model:

- **Solo Raw:** the 8B model alone on raw text, with no CPU specialists, no deterministic validation and no classification pass.
- **Full Hybrid:** three small CPU specialist models (`punctuators`, `wtpsplit`, `GLiNER`), then the 8B model on the GPU for two passes (a classification pass and an extraction pass), then deterministic validation.
- **Lean Validated (Arm 3):** the same as Full Hybrid with **the three CPU specialists removed**. It keeps the deterministic validation rules, the glossary hints and the classification pass.

**Headline finding: the CPU specialist stack was the expensive part and did not buy quality.** Compared with Full Hybrid, Lean Validated:

- cut wall time per document by **25%** (221.9 s against 294.6 s), landing within 9 s of Solo Raw (213.2 s);
- halved parse failures (5 against 10 failed calls);
- kept the same precision guardrails: 0 non-verbatim kept claims, 0 unresolved source references, and 0 kept claims governed by a commentary label, for both arms;
- **improved quote recall**: on the 310 strict, verbatim, non-commentary quotes that Solo Raw proposed, Lean Validated kept **281 (91%)** against Full Hybrid's **234 (75%)**, and it recovered **22 of the 27** genuine quotes that Full Hybrid missed.

Decode speed was the same for all three arms (about 57.8 tokens per second), so the time differences come from extra work (CPU specialists, extra tokens), not from slower generation.

Solo Raw is not usable unguarded: of its 935 raw claims, 517 (55%) fail the deterministic rules, and 476 of those sit on commentary paragraphs.

This is a single-run result. The run-to-run variance of any one arm was not measured, so small differences should not be read as findings. The recall gap is large and shows up in several independent counts, but it needs the repeat-run check planned for v2.

## 2. Test environment and provenance

| Component | Value |
|---|---|
| CPU | Intel Core i5-14400F (10 cores / 16 threads) |
| System RAM | 64 GB |
| GPU used for the LLM | Intel Arc Pro B60, 24 GB (marketed as 24 GB; about 23.8 GB usable, as in the [README](../README.md#hardware-and-software)), Vulkan backend (all 37 of 37 layers offloaded to the GPU), driver 32.0.101.8976 |
| OS | Windows 11 Home |
| Runtime | Ollama 0.40.19 |
| Model | `qwen3:8b`, 8.2B parameters, Q4_K_M, digest `500a1f067a9f` |
| Generation options | `think: false`, temperature 0, `num_ctx 8192`, `num_predict` 4000 (1500 for the classification pass), `repeat_penalty 1.1`, strict JSON-schema output |
| Residency | `keep_alive=0` before each arm and each document, so every document starts from a cold model |
| Seed | `20261212` |
| CPU specialists (Full Hybrid only) | `punctuators` 0.0.7 (ONNX punctuation and casing), `wtpsplit` 2.2.3 with `sat-3l-sm` (sentence and paragraph segmentation), `GLiNER` 0.2.30 with `gliner_small-v2.1` (zero-shot entity tagging) |
| Python | 3.12 |
| Script fingerprints (first 16 hex of SHA-256) | pipeline `b3484692ace195c9`, batch runner `ad6ee0729d9e7386`, corpus loader `c7b083ad532ee443`, orchestrator `53ef73a82e04e1cc`, Arm 3 runner `d303a09abd612542` |

**Corpus.** A private 211-document long-form transcript corpus (timestamped markdown, timestamped plain text and untimed text extracted from PDFs). The test set is a **50-document stratified sample: 5 sets of 10 documents, each set spanning five length bands (2 documents per band), fixed seed 20261212**. The documents, titles, speakers and excerpts are not published.

**Design.** Solo Raw and Full Hybrid ran paired on every document, with arm order randomized and balanced within each set. Lean Validated ran afterwards on the same 50 documents in the same order, under the same cold-start rule.

## 3. Arm comparison (50 documents, same model, same seed)

Means per document, with the sample standard deviation (n − 1) in parentheses where recorded. "Not applicable" means the arm has no such stage or the measure is defined against another arm; the reason is given in the cell.

| Metric | Solo Raw | Full Hybrid | Lean Validated (Arm 3) |
|---|---|---|---|
| Wall time per document, s | 213.2 (84.4) | 294.6 (120.1) | **221.9 (91.0)** |
| Decode speed, tokens/s | 57.90 (1.15) | 57.70 (1.21) | 57.82 (0.88) |
| Generated (eval) tokens per document | 11,582 (4,747) | 13,160 (5,889) | 12,033 (5,106) |
| LLM calls, total over 50 documents | 774 | 826 | 817 |
| CPU specialist time per document, s | none | 34.3 (17.9) | none |
| Raw claims proposed per document | 18.70 (12.76) | not applicable (not recorded as a separate count; see the candidate pool in 4.4) | not applicable (not recorded as a separate count; see the candidate pool in 4.4) |
| **Kept claims per document** | not applicable (no validation stage) | 8.82 (6.02) | **8.96 (6.28)** |
| Kept claims, total | not applicable | 441 | 448 |
| Claims rejected, all reasons, per document | not applicable (no validation stage) | 13.80 (10.05) | 10.76 (9.29) |
| of which rejected as commentary, per document | not applicable (no validation stage) | 12.32 (616 in total) | 9.70 (485 in total) |
| Classification (primacy) flags per document | not applicable (no classification pass) | 2.82 (3.71) | 2.82 (3.71) |
| Excerpts per document | 44.38 (17.40); 2,219 in total, raw model output with no validation stage | 47.18 (19.56); 2,359 in total | 45.16 (17.95); 2,258 in total |
| Transcription-fix candidates per document: auto-accepted / needs review / blocked | not applicable (no transcription-fix stage) | 3.92 / 8.24 / 17.76 | 3.86 / 8.06 / 16.52 |
| **Parse-failed calls, total** | 6 | 10 | **5** |
| Input segments lost | 0 | 0 | 0 |
| Document errors in the final data | 0 | 0 (after backfill, see 5.1) | 0 |

Notes:

- Excerpt counts are not like-for-like in kind: the Solo Raw figure is the raw count of excerpts the model proposed. In the other two arms the excerpts are counted after the validation stage, which flags excerpts that are not verbatim (5 and 13) rather than dropping them. The "rejected" rows count every claim the validation rules removed, not only commentary; the commentary subset is shown on its own row and matches the totals in 4.5.
- Full Hybrid minus Solo Raw: 81.3 s per document on average (paired SD 58.2 s), where CPU specialist time averages 34.3 s per document and model time averages 28.9 s more (extra calls and tokens). The remaining 18.1 s is not itemised in the run records. Lean Validated minus Solo Raw: 8.7 s.
- Wall time rises with document length in every arm. Mean wall time by length quintile (10 documents each), Solo Raw against Full Hybrid: 118 against 146 s, 184 against 297 s, 236 against 307 s, 248 against 331 s, 280 against 393 s.
- Order effect (Solo Raw and Full Hybrid only): the arm that ran first was slower for Full Hybrid (306 s first, 283 s second) and faster for Solo Raw (205 s first, 221 s second). The two effects point in opposite directions, so there is no consistent order bias, but differences under about 25 s per document are inside the noise of this design.

## 4. Quote recall and precision audit

All matching between arms used text normalisation plus containment, 5-gram overlap of at least 0.5, and a sequence-similarity ratio above 0.8. Document labels are shortened to set and position; no source identifiers are used.

### 4.1 Where Solo Raw's 935 claims go

| Category | Count | Share of 935 |
|---|---|---|
| Fail the deterministic rules by Solo's own labels | 517 | 55% |
| of which on commentary paragraphs | 476 | 51% |
| of which too short / no named outside source / framing / not verbatim | 19 / 11 / 6 / 5 | 4% |
| Pass all rules and verbatim | 418 | 45% |
| of which on paragraphs Full Hybrid labelled commentary (disputed labels) | 108 | 12% |
| **Strict set: pass all rules, verbatim, and not on a Full Hybrid commentary paragraph** | **310** | 33% |

### 4.2 Recall on the strict set (310 quotes)

| Outcome | Full Hybrid | Lean Validated |
|---|---|---|
| Kept | 234 (75%) | **281 (91%)** |
| Kept by both | 224 | 224 |
| Kept by this arm only | 10 | 57 |
| Kept by neither | 19 | 19 |
| Not kept, never proposed by the arm | 68 | 21 |
| Not kept, proposed then rejected | 8 | 8 |

"Kept by neither" overlaps the two not-kept rows: Full Hybrid did not keep 76 (68 never proposed + 8 rejected) and Lean Validated did not keep 29 (21 + 8). The 19 quotes in the "neither" row are inside both of those groups.

### 4.3 The 27 genuine quotes that Full Hybrid missed

After removing candidates that fail the rules (52), over-tagged duplicates (41) and similar, 27 of Solo Raw's unmatched claims were genuine recall losses of Full Hybrid.

| Lean Validated outcome | Count |
|---|---|
| Kept | **22** (81%) |
| Rejected (the matching record sits on a neighbouring timestamp labelled commentary) | 1 |
| Absent from the output | 4 |

### 4.4 Excerpt overlap and kept-claim agreement

| Measure | Full Hybrid | Lean Validated |
|---|---|---|
| Solo Raw's canonical-provenance excerpts (845) also found in this arm | 577 (68%) | **778 (92%)** |
| All of Solo Raw's excerpts (2,219) also found in this arm | 1,529 (69%) | 2,065 (93%) |
| Candidate claim pool (kept plus rejected) | 1,131 | 986 |
| Solo Raw claims found in this arm's proposals (of 935) | 683 | 853 |

Kept claims overlap only partly: of 441 and 448 kept claims, 250 pair one-to-one (198 Lean Validated and 191 Full Hybrid claims stay unpaired). Lean Validated kept more claims on 18 documents, Full Hybrid on 22, and they tied on 10. Part of this churn is labelling and sampling variance (see 5.3).

### 4.5 Quality and leakage checks (kept output)

| Check | Full Hybrid | Lean Validated |
|---|---|---|
| Kept claims with an unresolved source reference | 0 | 0 |
| Kept claims not verbatim | 0 | 0 |
| Kept claims whose governing paragraph label is commentary or filler | 0 | 0 |
| Kept claims: exact / near-verbatim | 384 / 57 | 383 / 65 |
| Excerpts not verbatim | 5 of 2,359 | 13 of 2,258 |
| Excerpts flagged needs-review | 5 | 13 |
| Claims rejected, total (of which commentary) | 690 (616) | 538 (485) |

Lean Validated is slightly worse on near-verbatim claims and on flagged excerpts. Both arms have timestamps that carry conflicting duplicate labels (36 and 54 summed over documents); the pipeline uses the last label.

## 5. Methodology and caveats

### 5.1 Backfilled Full Hybrid rows
Five Full Hybrid documents failed in the paired run before any model call, because their identifiers contain a colon and were used as Windows folder names (`WinError 267`). The runner was fixed to make names filesystem-safe, and those five documents were re-run for Full Hybrid only, cold, in isolation, after the main run finished (about 6:54 AM ET; the five backfill runs took 7:57 to 8:05 AM ET on 13 December). The rows are flagged `backfilled=true`; the original error rows and the pre-backfill files are retained. Their timing therefore comes from a run with no Solo Raw neighbour on the GPU. The Full Hybrid time and token means above include these five rows. Without these rows the comparison would not be 50 against 50.

### 5.2 Arm 3 was not part of the randomised pairing
Lean Validated ran as a separate batch (8:06 AM to 11:12 AM ET on 13 December) after the paired run, on the same documents, order and options. Its wall times were not interleaved with the other arms, so clock, thermal and background-load differences are not controlled. The Arm 3 decode speed (57.82 token/s) matches the other arms to within 0.12 token/s (57.90 for Solo Raw, 57.70 for Full Hybrid), which argues against a large hardware effect.

### 5.3 Variance and label disagreement
- Paragraph-role labels (reading, commentary, mixed, filler) disagree on **11.5%** (388) of the 3,364 timestamped paragraphs that both arms labelled; 144 flip from commentary (Full Hybrid) to reading or mixed (Lean Validated) and 124 flip the other way. Much of the roughly 190-claim churn on each side is labelling and sampling variance.
- Same model, seed, documents and options do not make the arms deterministic-identical, and **no arm was run twice**. A repeat-run variance floor is **not measured**. The recall gain is more likely systematic than variance, because Lean Validated's proposals overlap Solo Raw's far more (853 against 683 of 935), and because Solo Raw and Lean Validated read the same raw text (Full Hybrid restored punctuation on 4 documents and added entity hints). This is an argument, not a measurement.

### 5.4 What the recall numbers do and do not show
- The strict set is built from **Solo Raw's proposals**. It measures how many of those real quotes each arm kept; it is not an independent gold standard, and it can favour arms whose input matches Solo's. This report uses no independent human gold labels.
- The classification of the 27 as "genuine" comes from automated rules and matching, not from a blind human review.
- Both pipelines share the same deterministic rules and glossary hints, so the comparison isolates the CPU specialists (and the sentence splitter and entity hints that depend on them), not the whole pipeline. Arm 3 uses a regex and word-window sentence splitter in place of `wtpsplit` for classification candidates.
- One model, one corpus type, one GPU, one seed. No claim is made about other models or corpora.

## 6. What's next (v2)

1. **Repeat-run variance:** run Lean Validated twice more on the identical locked 50-document harness to put a floor under run-to-run noise before comparing any new arm.
2. **Prompt and recall tightening** on the same harness, aimed at the 5 of 27 quotes still missed, the 13 needs-review excerpts, and the 11.5% label disagreement.
3. **Smaller local models** in the same lean arm (for example `qwen3:4b-instruct` and `qwen3:0.6b`), measured on the same locked sample.
4. **Alternative telemetry-free runtimes** compared with Ollama on the same hardware, separating prefill from decode speed and auditing outbound network traffic.
5. A small **independently labelled gold subset** so recall can be scored without reference to any arm's output.

## 7. Data availability

Aggregate numbers only. The corpus, per-document outputs and extracted quotes are private and are not published. Item shapes will be described under `SCHEMA/` with synthetic examples, in line with earlier rounds.
