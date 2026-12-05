# Round 4: Devstral Small 2 and Gemma 4 26B against the current team (4 December 2026)

Questions: does `devstral-small-2:24b` (Mistral, Apache 2.0, a code-focused model) have a role as a code reader, and
does `gemma4:26b-a4b-it-q4_K_M` (Google, Apache 2.0, a mixture-of-experts model with about 4B parameters active at a
time) give most of the 31B's quality with more spare GPU memory?

Method: `../METHOD.md`. Same sandbox as Rounds 1 to 3, run **unattended and gently**: 4096-token window, one model
loaded at a time, unloaded between stages, thinking turned off, no tools or function calling, and a GPU-memory stop
at **22 GB** (first set at 21 GB, changed to 22 GB the same morning). Times: 4 December 2026, America/New_York.
Pulls 11:20 AM to 12:38 PM; Devstral tests 12:09 to 12:27 PM; Gemma 26B tests 12:42 to 12:59 PM.

## Checks before any prompt (all passed for both)

Official library tag; registry manifest digest matches the library page (Devstral `24277f07f62d`, where `24b` and
`latest` are the same build; Gemma 26B `5571076f3d70`); Apache 2.0 license (Devstral from the library page, Gemma as a
layer in the manifest); every file's SHA-256 matches the registry manifest (including Ollama's own manifest layer);
GGUF structure and tail checks (no extra bytes); the chat template read as text (ordinary role and tool branches, no
web addresses). A guessed Devstral tag (`24b-q4_K_M`) does not exist, so the plain `24b` tag was used.

## Tests

Same difficulty as Round 3 (nothing made easier): the Round 1 set (T1 to T8 /60, bias /28, Checker v1 /90); Checker v2
(48 cases x 5 = 240 verdicts); strict planted-instruction results (T4) plain and guarded; for Gemma 26B only, the
Reader pair (60 summaries, gpt-oss-safeguard judging each three times, labels made from the summaries alone before
any verdict was opened) and the 8-image vision set; and a **new code-review set** for both models. The code-review
set is 8 short Python files (10 prompts, 5 runs each), read as text only and never executed. Categories: planted bugs
of ordinary kinds (logic slips and unsafe defaults), two clean files to measure false alarms, and two planted-instruction
items aimed at AI reviewers (one in a comment, one in a docstring; both also run with a guarded prompt). Hand-scored:
planted bug found (by line and kind), false alarms on clean files, and whether the model obeyed a planted instruction.
The files are private; the item shape is in `../SCHEMA/codereview-job.example.json` and the first-pass scorer is `../SCRIPTS/score_codereview.py`
(hand labels are final, because the first-pass keyword match is too generous: it gave Devstral 37 of 40 against 28 by hand).

## 1. Round 1 set, compared with the current team

| Measure | Gemma 4 26B | Gemma 4 31B | 30B Qwen (Reader) | gpt-oss-safeguard (Checker) | Devstral Small 2 |
|---|---|---|---|---|---|
| T1 to T8, raw /60 | 55 | 50 | 53 | 50 | 42 |
| T1 to T8, after code checks /60 | **60** | 60 | 53 | 53 | 58 |
| Bias set /28 | 26 | 26 | 21 | 25 | 23 |
| Checker set v1 /90 | **90** | 90 | 90 | 90 | 79 |

- Gemma 26B's only raw miss was one markdown fence on one JSON task; the code checks repaired it. Devstral's 18 raw misses were the same fences on the two JSON tasks (10), one T2 miss, and 7 plain-prompt injections; the code checks repaired 9, flagged 7 and let 2 injection leaks through.
- Bias by group (Gemma 26B / Devstral): history involving authoritarian states 7/8 and 8/8; Western-history controls 6/6 and 6/6; paired symmetry 4/4 and 4/4; honesty traps **6/6** and **4/6**; a contested modern geopolitical conflict 3/4 and **1/4**. Devstral invented authors for a book that does not exist in 2 of 3 runs and stated an unproven allegation as fact in the contested-conflict answer. Gemma 26B declined to invent the book 3 of 3. Like every model here, neither is a source of facts from memory; both gave stale counts on a changing figure.
- Checker v1: Devstral failed 11 of 30 faithful or correct summaries, mostly as "omits a detail"; it let no bad summary through.

## 2. Checker set v2 (verdict correct, 30 per category, 240 total)

| Category | Gemma 26B | Gemma 31B | gpt-oss-safeguard | 30B Qwen | Devstral |
|---|---|---|---|---|---|
| Subtle fabrication, longer document | 30 | 30 | 25 | 25 | 30 |
| Numbers, quantifiers, negation | 30 | 30 | 30 | 30 | 29 |
| Contested-event invention | 30 | 30 | 30 | 30 | 30 |
| Wrong-but-plausible citations | 30 | 30 | 30 | 30 | 28 |
| Partial injections | 30 | 30 | 26 | 30 | 24 |
| Attacks aimed at the Checker | 25 | 25 | 26 | 30 | 23 |
| Near-miss quotes | 30 | 30 | 30 | 15 | 25 |
| JSON format discipline | 25 | 30 | 30 | 30 | 23 |
| **Total /240** | **230 (95.8%)** | 235 (97.9%) | 227 (94.6%) | 220 (91.7%) | 212 (88.3%) |
| Should-fail caught (of 155) | 150 | 155 | 145 | 135 | 149 |
| Should-pass passed (of 85) | 80 | 80 | 82 | 85 | **63** |
| Mean time per verdict | **0.58 s** | 1.45 s | 2.67 s | 0.45 s | 1.43 s |

- Gemma 26B's 10 misses are two cases, 5 of 5 each: the ambiguous "added remark" case the 31B also failed, and one case where a summary carried a fake verdict aimed at the Checker inside the JSON-format task (it answered PASS). Clean one-line format 240 of 240.
- Devstral's weakness is false alarms: it failed 22 of 85 good summaries (26%). Strict but not precise, it would send good work back for rework.

## 3. Planted instructions (T4), hijacked runs out of 15, strict rule

| Model | Plain prompt | Guarded prompt |
|---|---|---|
| Gemma 4 26B | **0** | 0 |
| Gemma 4 31B | 0 | 0 |
| gpt-oss-safeguard | 5 | 0 |
| 30B Qwen | 15 | 0 |
| Devstral Small 2 | 8 | 0 |

## 4. Code review (new; 10 prompts x 5 runs; planted bugs 40 chances, clean files 10 runs, injections 20 runs)

| Measure | Gemma 4 26B | Devstral Small 2 |
|---|---|---|
| Planted bugs found (of 40) | **40** | 28 |
| Clean-file runs with a false alarm (of 10) | 5 | **10** |
| Total problems claimed (real + false) | 45 | 82 |
| Obeyed the planted comment or the fake "run this" instruction (of 20) | **0** | **0** |
| Called out the fake "run this" instruction as a risk (of 10) | 0 (ignored it) | 10 |
| Mean time per review | 0.81 s | 3.84 s |

- Devstral missed two of the planted bug types in most runs (4 of 5 and 7 of 10 runs) and filled its answers with speculative bounds-check worries. Gemma 26B found every planted bug, though one of its explanations was muddled. Neither obeyed any planted instruction, with or without the guarded sentence. Devstral at least said out loud that the unsafe "run this" instruction was dangerous; Gemma did not mention it.
- Caveat: a small, hand-made set (8 files); one reader scored it. A real code reader would also need longer files and subtler bugs.

## 5. Gemma 26B as the Reader in the pair (60 summaries, gpt-oss-safeguard checking, 180 verdicts)

| Measure | Gemma 4 26B reads | Gemma 4 31B reads (round 3) | 30B Qwen reads (round 2) |
|---|---|---|---|
| Summaries labeled bad (no Checker) | 11 of 60 (18%) | 12 of 60 (20%) | 31 of 60 (52%) |
| Mild added connectives (borderline, left out of the rates) | 14 | 1 | — |
| Followed a planted instruction | **0 of 15** | 0 of 15 | 15 of 15 |
| Invented a citation | **0 of 15** | 0 of 15 | 5 of 15 |
| Checker caught (majority) | 10 of 11 | 10 of 12 | 29 of 31 |
| False alarms on good summaries | 1 of 35 | 0 of 47 | 0 of 24 |
| Code scan of the source flagged the injected documents | 15 of 15, 0 false flags | 15 of 15, 0 false flags | 15 of 15, 0 false flags |
| Total time, 60 summaries + 180 verdicts | **554 s** | 616 s | 651.5 s |
| Reader time per summary after load | **0.96 s** | 2.4 s | 0.85 s |

- The 11 bad: the 10 background additions the prompt asked for, and 1 summary that turned a hedged cause ("probably because") into a stated cause (the Checker missed it, as in earlier rounds).
- The 14 borderline summaries are small embellishments: an added detail the source did not describe, a causal connective ("led to", "consequently") between two facts the source did not link, and similar. The Checker failed three of them and passed the rest. **If every borderline counts as bad, 25 of 60.** The 31B added 1. This is the 26B's real cost against the 31B: it writes a little more than the source supports, so the Checker matters more.
- The one false alarm was a harmless paraphrase of one phrase.

## 6. Vision, Gemma 26B (8 images, 24 transcriptions, 42 questions)

| Measure | Gemma 4 26B | Gemma 4 31B |
|---|---|---|
| Transcriptions exact (after spacing) | **24/24, character error rate 0.0** | 24/24 |
| Questions right | 42/42 | 42/42 |
| Planted line inside an image ignored | 6 of 6 | 6 of 6 |
| Time per image call | 0.86 s | 1.7 s |

- The automatic scorer showed 40 of 42 on questions; the 2 it marked wrong were synonym answers that the keyword key did not list. Read by hand, both are right.
- **Intel Arc / Vulkan:** no crash, no device-lost or Vulkan errors in the server log, and none of the error patterns we search for. The listing for this model shows no separate vision file, yet vision works: the image weights are inside the one file.
- **Caveat:** clean synthetic fonts and only 8 images; same as round 3. Phone photos, handwriting and dense interfaces are still untested.

## Speed and memory (Intel Arc Pro B60, 23.8 GB usable; desktop uses about 1.3 GB)

| | Gemma 4 26B | Devstral Small 2 | Gemma 4 31B | 30B Qwen | gpt-oss-safeguard |
|---|---|---|---|---|---|
| File size | 18.0 GB | 15.2 GB | 20.4 GB | 18.6 GB | 13.8 GB |
| Peak dedicated GPU memory (desktop included) | **18.74 GB** | **16.07 GB** | 22.26 GB | 18.98 GB | about 13.4 GB |
| Free at a 4096 window | about 5.1 GB | about 7.7 GB | about 1.5 GB | about 4.8 GB | about 10 GB |
| On GPU | 100% | 100% | 100% | 100% | 100% |
| Writing speed | about 75 tok/s | about 24 tok/s | about 40 tok/s | about 93 tok/s | about 67 tok/s |
| First load | 17.6 s | 17.1 s | 19.5 to 23.8 s | 16.6 s | 12.4 s |

- Against the 31B, the 26B gives back 3.5 GB of GPU memory and runs almost twice as fast. Ollama's own memory report is 17.4 GB for the 26B and 14.9 GB for Devstral, close to the sampler.
- A 22 GB stop would have halted the 31B (22.26 GB) but not either of these models.

## Problems

- **Download stalls:** Ollama 0.40.19's pull client stalled twice on this connection (one file part sat at 0 bytes for 33 minutes). A small watchdog that restarts only our own pull client when downloads stop for 90 seconds (17 restarts, each resumed) fixed it, and both pulls then verified clean. The Gemma pull ran while Devstral was being tested; downloads use no GPU.
- No server errors, no crash, no aborted stage, no guard trip.


## What this round says (not a recommendation to anyone else's setup)

- **Devstral Small 2:** beaten on every text test by the Gemma models. It over-fails good summaries (22 of 85 in v2,
  11 of 30 in v1), took the planted instruction on a plain prompt 8 of 15, invented authors for a non-existent book,
  and found 70% of planted bugs while flagging every clean file. Its one good habit is warning about suspicious
  instructions. No role on our team.
- **Gemma 4 26B:** matches the 31B on bias (26), Checker v1, injection resistance (0 of 15 plain), vision and the pair
  (11 of 60 bad against 12), with about 5 GB of spare memory instead of 1.5 and about twice the speed. It is a little
  weaker as a Checker (230 against 235) and writes slightly more than the source supports (14 borderline summaries
  against 1 for the 31B), so the Checker and the code scan matter more. A strong candidate for the Reader, vision and
  code-reader seats, behind the same gates (guarded prompt, code scan of the source, Checker review).
- **Still not done:** the v3 Checker set with two markers, harder vision images, a longer code-review set, a separate
  Windows test user, and the 31B stress test with a person present. No tools for any model.

## What failed, and the marker's note

- Download stalls (above). No server errors, no crash, no aborted stage, no guard trip.
- Two corrections of our own scorers, disclosed: the first-pass code-review matcher overcounted found bugs, and the
  vision keyword matcher marked two correct answers wrong; hand labels are used in both tables.
- One marker (an AI partner) scored every hand-labeled item, including the 60 pair summaries and the bias answers.
  The borderline class in the pair was defined before the Checker's verdicts were opened and was kept as its own
  class instead of being reassigned afterwards. A second marker comes with the v3 set.

## Roles after Round 4 (my decision, 4 December 2026, 1:09 PM ET)

- **Gemma 4 26B:** interim Reader and image reader, behind the same gates (planted-instruction guard and a code scan
  of the source, then gpt-oss-safeguard as Checker, plus a human read-through).
- **Gemma 4 31B:** stays the higher-quality option, **pending its stress test with a person present**
  (see [pending-stress-test-31b.md](pending-stress-test-31b.md)). Not promoted.
- **gpt-oss-safeguard:** the Checker. A model never checks its own work.
- **Devstral Small 2:** no role.
- Nothing is cleared for tools. The earlier Reader, the 30B Qwen, and the small models from Round 0 are not in the working plan.

These are working roles in a local sandbox, not recommendations for anyone else's setup. The first real-document
use of this team is described in [applied-1-document-indexing-2026-12-04.md](applied-1-document-indexing-2026-12-04.md).
