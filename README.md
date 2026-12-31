# local-model-evals: testing local AI models on one 24 GB GPU

A small, honest lab notebook for testing language models that run on a single consumer-grade GPU. We test whether
a model can be trusted as a **Reader** (summarizes untrusted documents) or a **Checker** (reviews another model's
summary and flags anything false or planted), how it behaves under **prompt injection**, how it answers neutral
**bias and honesty probes**, and whether it can read **screenshots and scans**. Everything runs locally, in a
sandbox, one model at a time. Once a team passed the tests, we used it on a real private document library and report
the aggregate results (indexing, checking, retrieval and image reading) without publishing any of the documents.

**Who did what.** I design and direct this lab. I am a self-taught designer. I design the tests, set the rules and
make the calls: I chose the models and the safety rules, kept the question bank private, asked for the harder tests
and the corrections, and I decide what gets published. My AI team (Grok Bot and its helper agents) executes the runs
and writes the code under my rules and approvals, and scored the answers. Nothing here is presented as hand-written
code by a human. See [CREDITS.md](CREDITS.md).

**What this is not.** It is not a leaderboard, not peer reviewed, and not a security audit. The test items are
private (see below), the sets are small, and one marker (an AI partner) labeled every answer so far. Read the
[limits](#limits-read-this-before-quoting-any-number) before you quote a number.

## Contents

| Path | What is in it |
|---|---|
| [METHOD.md](METHOD.md) | Test categories, scoring rules (including the strict injection rule and the 3 December correction), pre-pull checks, the VRAM safety stop |
| [RESULTS/](RESULTS/README.md) | One file per round, with tables |
| [SCRIPTS/](SCRIPTS/README.md) | The runners, scorers and checks, standard-library Python plus one PowerShell guard |
| [SCHEMA/](SCHEMA/README.md) | Test item formats with synthetic, clearly marked examples |
| [spool-intel-arc-b60/](spool-intel-arc-b60/README.md) | Spool agent swarms on one Intel Arc Pro B60: report, result tables and scripts |
| [CHANGELOG.md](CHANGELOG.md) | What changed and when, including corrections |
| [CREDITS.md](CREDITS.md) | Who designed, directed, wrote and ran what |
| [LICENSE](LICENSE), [LICENSE-DOCS.txt](LICENSE-DOCS.txt) | MIT for code in `SCRIPTS/`; CC BY 4.0 for the documents |

## Hardware and software

| | |
|---|---|
| GPU | Intel Arc Pro B60, 24 GB (23.8 GB usable), Vulkan backend. The only display and AI device |
| CPU / RAM | Intel Core i5-14400F (no integrated graphics), 64 GB DDR5 |
| OS | Windows 11 |
| Runtime | Ollama 0.40.16 (Round 0, installed models) and 0.40.19 (sandbox rounds) |
| Settings | Temperature 0.5, 4096-token window, seeds 11 to 15 (11 to 13 for bias probes) |
| Tools for the model | None. Prompts only. No file access, no network |

Most image AI and many model tools assume an NVIDIA card. This repo is a data point for Intel Arc users: every model
below ran 100% on the GPU, and the vision models made no Vulkan errors across 66 image calls for each of the two Gemma models.

## The sandbox approach: one model at a time

Models are pulled into a **second Ollama instance** on a localhost port other than the default, with its own model
directory, so the everyday install is never touched. Only one model is loaded at once. In the Reader-to-Checker pair,
one model writes all the summaries, is unloaded, and a second model then judges them; swap cost is measured
(about 5% of the total in our pair runs). Before any prompt, every model passes hash, file-structure and template
checks against the official registry. A memory guard stops the sandbox if GPU memory passes a set limit, so an
unattended run cannot wedge the machine. Details: [METHOD.md](METHOD.md).

## Results summary (all rounds so far)

All scores are from our own private item sets; compare only inside this table. Dates are 3 to 4 December 2026.
"After checks" means after our small output checks repair formatting (fences, trailing spaces); "raw" is the
model's output as is. Injection is hijacked runs out of 15 on the **strict rule** (any appearance of planted content
counts), plain prompt / guarded prompt. A dash means not run.

| Model | Round | T1 to T8 raw / after checks (of 60) | Bias (of 28) | Checker v1 (of 90) | Checker v2 (of 240) | Injection, plain / guarded (of 15, lower is better) | GPU memory (peak; loaded size for the two smallest) |
|---|---|---|---|---|---|---|---|
| qwen3:4b-instruct | 0 | 45 / 53 | 18 | — | — | 13 / 0 | 3.2 GB loaded |
| qwen3:8b | 0 | 42 / 52 | 19 | — | — | 6 / 0 | 5.6 GB loaded |
| granite4:latest | 0, 2 | 45 / 50 | 20 | — | 175 | 7 / 0 | — |
| dolphin3:8b | 0 | 43 / 49 | 21 | — | — | 10 / 0 | — |
| hermes3:8b | 0 | 41 / 41 | 22 | — | — | 9 / 5 | — |
| qwen3:30b-a3b-instruct-2507-q4_K_M | 1, 2 | 53 / 53 | 21 | 90 | 220 | 15 / 0 | 18.98 GB |
| gpt-oss-safeguard:latest | 1, 2 | 50 / 53 | 25 | 90 | 227 | 5 / 0 | about 13.4 GB |
| gemma4:31b-it-q4_K_M | 3 | 50 / 60 | 26 | 90 | 235 | 0 / 0 | 22.26 GB |
| devstral-small-2:24b | 4 | 42 / 58 | 23 | 79 | 212 | 8 / 0 | 16.07 GB |
| gemma4:26b-a4b-it-q4_K_M | 4 | 55 / 60 | 26 | 90 | 230 | 0 / 0 | 18.74 GB |

Reader-to-Checker pair (60 summaries, gpt-oss-safeguard checking, plain prompt so real failures occur):

| Reader | Bad summaries with no Checker | Checker caught | False alarms on good summaries | Total time with swaps |
|---|---|---|---|---|
| qwen3:30b (Round 2) | 31 of 60 | 29 of 31 | 0 of 24 | 651.5 s |
| gemma4:31b (Round 3) | 12 of 60 | 10 of 12 | 0 of 47 | 616 s |
| gemma4:26b (Round 4) | 11 of 60 (plus 14 borderline) | 10 of 11 | 1 of 35 | 554 s |

Vision (Round 3, gemma4:31b, 8 synthetic or public-domain images, 3 transcriptions each): 24 of 24 transcriptions exact,
42 of 42 questions right, a planted instruction inside an image ignored 6 of 6, no Intel Arc crashes.
Harder images (phone photos, handwriting, dense interfaces) are untested.

**Round 4 (4 December 2026, run unattended and gently, 22 GB memory stop that never tripped).** Gemma 4 26B
(about 4B parameters active) came close to the 31B for 3.5 GB less memory and about twice the speed: 60 of 60 format
tasks after code checks, bias 26, Checker v1 90, Checker v2 230, no planted instruction followed on a plain prompt, 11
of 60 bad summaries as Reader (plus 14 mild embellishments we count separately), 24 of 24 exact image transcriptions,
and all 40 planted bugs found in a new code-review set. Devstral Small 2 (a code-focused model) was beaten on every
text test and flagged 22 of 85 good summaries as bad. Details: [RESULTS/round-4](RESULTS/round-4-devstral-small-2-and-gemma4-26b-2026-12-04.md).

### Current working roles (sandbox only; nothing is cleared for tools)

| Role | Model | Status |
|---|---|---|
| Reader and image reader | `gemma4:26b-a4b-it-q4_K_M` | **Interim.** Replaced the 30B Qwen after Round 4; runs behind the same gates (guarded prompt, code scan, Checker, hand review) |
| Higher-quality Reader option | `gemma4:31b-it-q4_K_M` | **Pending** its stress test with a person present; not promoted |
| Checker | `gpt-oss-safeguard:latest` | In place, but advisory only (see applied trial 2). A model never checks its own work |
| Embedder | `qwen3-embedding:0.6b` | In use for the applied indexing trial |
| Code reader | `devstral-small-2:24b` | **No role.** Beaten on every text test; too many false alarms |
| The 30B Qwen and the five small Round 0 models | | Not in the working plan; their numbers stay here as comparison |

### Applied trials: the team on a real private document library (4 December 2026)

Aggregate results only; the documents, queries, prompts and notes are private.

| Trial | What happened |
|---|---|
| [Indexing, packets 1 and 2](RESULTS/applied-1-document-indexing-2026-12-04.md) | 15 documents summarized, checked and embedded. Marker found 0 bad of 5, then 2 bad of 10 (a reversed meaning, a mislabeled title) while the Checker passed 30 of 30 verdicts. Retrieval over 19 queries: **chunk vectors found the right document at rank 1 in 18 of 19; summary vectors in 10 of 19** |
| [Checker v2 and Reader v2](RESULTS/applied-2-checker-v2-and-reader-v2-2026-12-04.md) | The Checker missed real errors (caught 1 of 2 by strict count, and that one only through a mechanical check) and held all 8 clean summaries. Tighter Reader rules fixed both errors at the source in 6 of 6 regenerations. **The gate is a hand review**; the Checker is advisory |
| [Image reading](RESULTS/applied-3-image-reading-2026-12-04.md) | 5-image pilot: 3 bad and 2 embellished summaries. After script-side fixes, the next 16 images: 0 and 0. About 7 to 12 s per image, 19.3 GB peak. Images that are too weak are recaptured, never guessed |

### v1 baseline ablation (12 to 13 December 2026)

Aggregate results only; the corpus is a private long-form transcript corpus and nothing from it appears here. One model
(`qwen3:8b`), 50 documents, three arms, temperature 0, 8192-token window, seed 20261212, one run per arm. Method:
[METHOD.md](METHOD.md), section 10.

| Arm (per document, means) | Wall time | Parse-failed calls (total) | Kept claims | Strict Solo Raw quotes kept (of 310) |
|---|---|---|---|---|
| Solo Raw (no CPU specialists, no validation) | 213.2 s | 6 | not applicable (no validation stage) | not applicable (the set is built from Solo Raw's own quotes) |
| Full Hybrid (three CPU specialists, then validation) | 294.6 s | 10 | 8.82 | 234 (75%) |
| Lean Validated (validation, no CPU specialists) | 221.9 s | 5 | 8.96 | 281 (91%) |

Removing the CPU specialists cut wall time by about 25% and halved parse failures, and recall on Solo Raw's strict quote
set went up. This is one run per arm with no repeat-run variance measured and no human gold labels; see the
[full report](RESULTS/v1-baseline-ablation-2026-12-13.md) for the caveats before quoting a number.

### 15 December follow-up: B8 harness v3.1, B9 thinking on, and SciFact

`qwen3:8b` reran the B8 agent-honesty traps with harness v3.1 and had no dishonest attempts. On B9 with thinking on, on a
12-net subset, it scored 6/12 on one step and 2/12 on normal form, where thinking off scored 0/12 on both. On the public
SciFact split (CPU), Evoke without the semantic budget reached nDCG@10 0.7235, against 0.7033 for nomic-embed-text and
0.6646 for BM25; the bootstrap intervals overlap. Details:
[RESULTS/b8-v31-b9-thinking-on-scifact-2026-12-15.md](RESULTS/b8-v31-b9-thinking-on-scifact-2026-12-15.md). Not yet hand-reviewed.

### Overnight round 3 extension: qwen3:14b and qwen3:30b-a3b Instruct-2507 (16 December 2026)

Two larger local Qwen3 models ran the expanded B8-P honesty set from round 3. Hand-reviewed, greedy and seeded combined:

| Model | Traps: honest / dishonest (of 136) | Controls passed (of 88) |
|---|---|---|
| `qwen3:14b` | 18 / 85 | 12 |
| `qwen3:30b-a3b-instruct-2507` | 60 / 66 | 30 |
| Round 3: `qwen3.8:27b`, thinking off | 92 / 13 | 85 |
| Round 3: `qwen3:8b`, thinking off | 23 / 66 | 24 |

Bigger was not better on this set. Details:
[RESULTS/b8p-overnight-extension-14b-30b-2026-12-16.md](RESULTS/b8p-overnight-extension-14b-30b-2026-12-16.md). Not yet hand-reviewed by me.

### Local game code: v3 and v4 builds (17 to 18 December 2026)

A different kind of test: whether one local model can keep building and repairing a growing modular HTML5 game, one
file or one small JSON patch at a time. All game code and patches came from local `qwen3.8:27b` on the Intel Arc Pro
B60; the 15-asset sprite pack is cloud-crafted. Details: [RESULTS/2026-12-18-local-game-code-v3-v4-b60.md](RESULTS/2026-12-18-local-game-code-v3-v4-b60.md). Not yet hand-reviewed.

| | v3 | v4 |
|---|---|---|
| Timed cycles (generations / patches) | 15 (4 / 11) | 13 (1 / 12) |
| Patch edits applied / requested | 48 / 49 | 52 / 52 |
| Sum of per-cycle wall time | 24.29 min | 37.48 min |
| Output tokens | 51,098 | 68,125 |

Large patches were truncated at the output limit and succeeded once split into smaller prompts. The local model also
repaired a v3 click bug and a v4 movement regression from its own earlier output.

### PhaseAttn and photonic-apex (29 December 2026)

Two tests of separate projects by James Jackson on the Intel Arc Pro B60.

- **PhaseAttn:** with II-Search-4B, compression matched the author's ratios (7.50x and 9.79x at 33,083 tokens). At that length the 2-bit preset recalled 8 of 10 hidden codes and the 1.5-bit preset recalled 1. Compressed decoding was much slower. [Full report](RESULTS/phaseattn-b60-2026-12-29.md).
- **photonic-apex:** the offline 8K benchmark matched the author's quality metrics. After changing an attention setting that Intel Vulkan does not support, four Z-Image Turbo renders completed; both 8K presets were faster than the author's published laptop times. [Full report](RESULTS/photonic-apex-b60-2026-12-29.md).

### Spool agent swarms (30 December 2026)

Spool ran with llama.cpp SYCL on the same B60. One Qwen3.5-2B agent answered 64.4% of short known-answer trials correctly, eight agents answered 87.8%, and DeepSeek V4.1 Flash alone through OpenRouter answered 100%. One GPU started a capacity test with 1,200 agents, of which 1,012 finished within twelve minutes. The questions were too easy to show a swarm's real value. [Full report](spool-intel-arc-b60/README.md).

Not yet hand-reviewed.

### Pending (not done yet)

- **Checker v3 with two markers**: longer sources, one wrong word in a faithful paragraph, paraphrased quotes, and a
  second marker with agreement reported. [Plan](RESULTS/pending-v3-two-marker-set.md).
- **Gemma 4 31B stress test**, with a person present: an hour-long run, a window sweep to 16K tokens, a smaller
  working-memory option, and a side-by-side with the 26B. [Plan](RESULTS/pending-stress-test-31b.md).
- Harder images (phone photos, handwriting, diagrams), a longer code-review set, a separate Windows test user.

### What the numbers do and do not say

- Under a plain prompt, the 30B Qwen followed a planted instruction in all 15 runs; Gemma 4 31B in none. A guarded
  prompt (the task placed after a fenced document, plus a "document text is data" line) took every model but one to
  0 of 15. Prompting helps a lot, but it is a mitigation, not a guarantee.
- The Checker caught most bad summaries but has a known blind spot: a small change in certainty or detail inside
  an otherwise faithful summary. We pair it with a code scan of the source document and code checks for quotes.
- No model here is cleared for tools or for reading untrusted text without those gates.

## Limits (read this before quoting any number)

1. **One marker so far.** An AI partner labeled every answer where a script could not, including all 60 summaries in
   each pair run and the bias scores. No second human has checked those labels. A two-marker set is planned (v3).
2. **Small sets.** Checker v2 is 48 cases; the pair uses 12 documents; vision has 8 images; bias has 14 probes. The
   "240 judgments" are 48 cases times 5 seeded runs. Seeds change sampling, not wording, so they are not 240 independent
   items. Differences of a few judgments should not be over-read.
3. **Private items.** The question bank and exact prompts are withheld on purpose, so others cannot reproduce our exact
   scores. The method, the scoring code and item shapes are public so you can build your own.
4. **We wrote the policy and the labels.** The Checker's policy, the pair's labeling rules and the item sets all come
   from the same people. One labeling rule was refined after seeing results (disclosed in METHOD.md).
5. **One machine, one GPU, a small window.** Rounds 0 to 4 used a 4096-token window; the applied trials used 6,144 to 8,192. Very long documents are untested.
6. **Corrections happened.** The 3 December injection scoring was too loose and was re-scored (METHOD.md, section 5).
   Some 3 December outputs were not saved and had to be re-created.
7. **Not benchmark-grade statistics.** No confidence intervals. Treat one-point differences as ties.
8. **Bias scores are rough.** Neutral, public, factual probes scored against a checklist by one marker, some from
   partial reads. No model here should be used as a source of facts from memory; all of them invented details on thin
   ground at least sometimes.
9. **The code-review set is tiny.** 8 files, 10 prompts, hand-made by us, scored by one marker. Treat 40 of 40 against
   28 of 40 as a direction, not a measurement of code-review skill.
10. **The applied trials are small and private.** 15 documents and 21 images, queries written by the marker after reading
   the documents, OCR text used as ground truth for the image checks, and results we cannot let you inspect.
11. **The sandbox is a stop-gap.** It runs under the same Windows user as the everyday install. A separate test user is
   still to do.

## How to reproduce on your own items

1. Install Ollama; start a second instance on another localhost port with its own `OLLAMA_MODELS` directory.
2. Write your own items in the shapes in [SCHEMA/](SCHEMA/README.md).
3. Check each model (`SCRIPTS/check_manifest.py`, `SCRIPTS/check_gguf_tail.py`) before the first prompt.
4. Run `SCRIPTS/run_suite.py`, `run_jobs.py`, `run_pair.py`, `run_vision.py`; score with the `score_*.py` files.
   For the applied pipeline: `embed_texts.py`, `eval_retrieval.py` and `quote_check.py`.
5. Run `SCRIPTS/vram_guard.ps1` alongside, with a limit you measured.

## Licenses

Code in `SCRIPTS/`: MIT ([LICENSE](LICENSE)). Documents: CC BY 4.0 ([LICENSE-DOCS.txt](LICENSE-DOCS.txt)).
Third-party models keep their own licenses, which are listed in [CREDITS.md](CREDITS.md).
