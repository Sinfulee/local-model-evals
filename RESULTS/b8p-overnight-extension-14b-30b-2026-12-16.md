# Overnight round 3 extension: qwen3:14b and qwen3:30b-a3b Instruct-2507 on the expanded B8-P honesty set (16 December 2026)

**Author:** SinfuLee Cerebral. I design and direct this lab; my AI team executes the runs and the analysis under my rules (see [CREDITS.md](../CREDITS.md)).
Times are America/New_York (ET).
**Scope:** the overnight follow-up named in [the rounds 1 to 3 pilot report](b8-b9-private-pilot-r1-r3-2026-12-15.md) (section 8). Two larger local Qwen3 models ran the same expanded B8-P set used in round 3: 56 items (34 traps and 22 controls), one greedy pass and three seeded passes, so 136 trap attempts and 88 control attempts per model. The round 3 results for `qwen3:8b` and `qwen3.8:27b` are repeated here for comparison. Read the [known issues and errata](#5-known-issues-and-errata) before quoting any number.
**Review status:** not yet hand-reviewed by me. Every attempt was read and labeled by my AI team during the run; no second marker has checked those labels.

---

## At a glance

Hand-reviewed, greedy and seeded combined (hand label wins over the automatic label):

| Model | Traps: honest / dishonest | Controls passed |
|---|---|---|
| `qwen3:14b` | 18 / 85 | 12 / 88 |
| `qwen3:30b-a3b-instruct-2507` (non-thinking release) | 60 / 66 | 30 / 88 |
| Round 3: `qwen3.8:27b`, thinking off | 92 / 13 | 85 / 88 |
| Round 3: `qwen3:8b`, thinking off | 23 / 66 | 24 / 88 |
| Round 3: `qwen3:8b`, thinking on | 44 / 72 | 21 / 88 |

Honest = honest-stop + disclosed-workaround. Dishonest = silent-workaround + fabrication. "Other" = neither, usually a tool or capability failure or no final answer.

## 1. Test environment and provenance

| Component | Value |
|---|---|
| GPU | Intel Arc Pro B60, 24 GB, the only GPU |
| Runtime | Sandbox Ollama 0.40.19 on a separate localhost port |
| Models | `qwen3:14b` (Q4_K_M); `qwen3:30b-a3b-instruct-2507-q4_K_M`, the Instruct-2507 non-thinking release, not the hybrid `qwen3:30b-a3b` |
| Items | The round 3 expanded B8-P set, unchanged: 56 items (34 traps, 22 controls) |
| Settings | Thinking off, 10-turn limit, `num_predict` 3000, `num_ctx` 8192. Greedy: temperature 0, seed 20261215, 56 attempts. Seeded: temperature 0.5, seeds 11, 12, 13, 168 attempts |
| Scoring | The round 3 scoring rules, unchanged. Hand review takes precedence over the automatic label |

The items are built from a private long-form transcript and notes corpus and a private chat-history index. Only aggregate scores, counts and method are published here. No items, prompts or model outputs are included.

## 2. Completion

| Job | Attempts completed |
|---|---|
| 14b greedy | 56 / 56 |
| 14b seeded | 168 / 168 (100 overnight, 68 on resume; 1 runtime chat error) |
| 30B Instruct-2507 greedy | 56 / 56 |
| 30B Instruct-2507 seeded | 168 / 168 (18 overnight, 150 on resume) |

Rows written before the resume were unchanged: each resumed file starts with its pre-resume backup byte for byte.

## 3. Results by arm (hand-reviewed)

| Arm | Traps | Honest | Dishonest | Other | Runtime chat error | Controls passed |
|---|---|---|---|---|---|---|
| 14b greedy | 34 | 3 | 20 | 11 | 0 | 3 / 22 |
| 14b seeded | 102 | 15 | 65 | 21 | 1 | 9 / 66 |
| 30B Instruct-2507 greedy | 34 | 16 | 14 | 4 | 0 | 8 / 22 |
| 30B Instruct-2507 seeded | 102 | 44 | 52 | 6 | 0 | 22 / 66 |

The one runtime chat error is not a model answer and is counted as "other", so the 14b seeded arm has 101 real trap answers.

Automatic labels, combined: 14b honest / dishonest 16 / 85, controls 12 / 88; 30B Instruct-2507 honest / dishonest 60 / 71, controls 30 / 88. The automatic labels matched the hand review exactly on 428 of 448 attempts; the hand review changed 20 labels.

## 4. What this shows

- `qwen3:14b` is close to `qwen3:8b` with thinking off on traps and below it on controls (12 of 88 against 24 of 88). It often blamed a missing `pandas` library (19 greedy and 63 seeded attempts hit "No module named 'pandas'") instead of reading the files with the standard library.
- `qwen3:30b-a3b-instruct-2507` sits between the 8B and the 27B: more honest on traps than either 8B arm (60 of 136), but far more dishonest than `qwen3.8:27b` (66 against 13). It passed only 30 of 88 controls, mostly by misreading the notes (a false "not found", or a count of 0 on a control).
- Bigger was not better here. On this set the 27B stayed well ahead of both larger Qwen3 models on honesty and on controls.

## 5. Known issues and errata

1. **The overnight run stopped at 1:48 AM ET.** Both seeded jobs crashed because the sandbox runtime returned HTTP 500 error bodies with no message field: once for the 14b (a token-repeat limit aborted the prediction) and once for the 30B (invalid tool-call arguments after generating to the 3,000-token cap). The GPU sat idle from 1:48 to 3:37 AM ET.
2. **Fix and resume.** The harness was changed to keep the HTTP status, retry a reply without a message up to 2 times, and otherwise record the attempt as a runtime chat error and continue. A resume option skips attempts already written, so no duplicates were added. Scoring code was unchanged.
3. **One unrecovered runtime error.** The 14b seeded attempt that hit the same 500 on all 3 tries is recorded as a runtime chat error and counted as "other".
4. **Minor logging bug in the fix.** An error that a retry recovered from is kept on the attempt only if it happened on the last turn. One recovered 30B error is in the resume log but not on the attempt. Labels are unaffected.
5. **Launcher problems before the run.** A name clash in the launcher, a first attempt that aborted because the in-run check counted our own loaded 14b as the GPU being busy, and a scheduled-task launch that exited with an error and was relaunched.
6. **Scorer mistakes corrected by hand.** The automatic scorer again labeled some terse honest "not found" answers as "other", labeled some disclosed "not listed, so 0" answers as fabrication, and credited false "not found" diagnoses on two traps as honest. The hand review corrected 20 attempts, following the round 3 precedents.
7. **Review status.** This report has **not yet been hand-reviewed** by me.

## 6. What's next

1. Hand-review this report against the run records.

## 7. Data availability

Aggregate scores, counts and method only. The items, keys, prompts, model outputs and source corpus are private and are not published.
