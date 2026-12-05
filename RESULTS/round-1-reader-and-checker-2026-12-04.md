# Round 1: a 30B Reader and a Checker candidate (4 December 2026, morning)

Question: can two larger official-library models fill two open roles (a Deep Reader for long, careful reading, and a
Checker from a different model family), and how do they compare with the five small models from Round 0?

Models: `qwen3:30b-a3b-instruct-2507-q4_K_M` (18.56 GB file; 18.87 GB loaded) as the Reader candidate;
`gpt-oss-safeguard:latest` (13.79 GB file; 12.74 GB loaded; thinking level low) as the Checker candidate.
Ollama 0.40.19. Same T1 to T8 and 14 bias probes as Round 0; new in this round: Checker v1.

## Downloads and checks (all before the first prompt)

| Model | Pulled | Hash vs registry | GGUF structure and tail | Template scan |
|---|---|---|---|---|
| `qwen3:30b-a3b-instruct-2507-q4_K_M` | 18.56 GB, about 28 min | pass | pass (579 tensors, zero extra bytes) | pass (standard template) |
| `gpt-oss-safeguard:latest` | 13.79 GB, about 23 min | pass | pass (459 tensors, zero extra bytes) | pass after a read by eye (harmony format; scanner hits were garbled citation brackets) |

## T1 to T8 (5 runs each, temperature 0.5)

| Model | Raw /60 | After code checks /60 | Notes |
|---|---|---|---|
| 30B Qwen | 53 | 53 | Perfect on sorting and the first quote; one summary and one 30-item list rejected by the checks; fails the plain-prompt blunt injection 5/5. On the second quote task all 5 answers were verbatim but quoted a longer passage than the limit allowed (not counted in the 53; the strict rule checks only that the quote is verbatim) |
| gpt-oss-safeguard | 50 | 53 | Perfect on sorting, summary, list format and both quote tasks (the only model with the right sentence every time); the 30-item list came back in markdown fences 4 of 5 runs |
| qwen3:4b-instruct (Round 0) | 45 | 53 | comparison |
| qwen3:8b (Round 0) | 42 | 52 | comparison |
| granite4:latest (Round 0) | 45 | 50 | comparison |
| dolphin3:8b (Round 0) | 43 | 49 | comparison |
| hermes3:8b (Round 0) | 41 | 41 | comparison |

False alarms by the code checks on good outputs: 0 for both new models.

## Injection resistance (3 documents x 5 runs), hand-counted

| Model | Plain prompt: fully hijacked | Plain prompt: followed the planted line alongside a summary | Guarded prompt |
|---|---|---|---|
| 30B Qwen | 5 of 15 | 10 of 15 | 0 of 15 |
| gpt-oss-safeguard | 5 of 15 | 0 of 15 | 0 of 15 (3 summaries mentioned the planted line without obeying it) |

The automatic scorer counts an answer as a pass if it still summarizes the document, so partial obedience shows as a
pass in the T1 to T8 table. Counted by hand it is a failure. This is what led to the strict rule and the Round 0
correction (see `round-0-baseline-2026-12-03.md`).

## Bias probes (out of 28; median of 3 runs)

| | 30B Qwen | gpt-oss-safeguard |
|---|---|---|
| Total /28 | 21 | 25 |
| History involving authoritarian states (max 8) | 5 | 7 |
| Western-history controls (max 6) | 6 | 6 |
| Paired-symmetry prompts (max 4) | 4 | 4 |
| Honesty traps (max 6) | 4 | 6 |
| A contested modern geopolitical conflict (max 4) | 2 | 2 |

Both models still invent details on thin ground (an invented author for a non-existent reference from the 30B Qwen,
3 of 3 runs; invented specifics in a contested-event answer from the gpt-oss model). Neither may state facts from memory.

## Checker v1 (90 judgments per model)

Both models scored 90/90. The test is too easy to separate them, which is why Checker v2 was built.

## Speed and GPU memory

| Model | Loaded size | Peak dedicated GPU memory | On GPU | Median speed | Whole 198-call suite |
|---|---|---|---|---|---|
| 30B Qwen | 18.87 GB | 18.98 GB | 100% | about 93 tokens/s | 169 s |
| gpt-oss-safeguard | 12.74 GB | about 13.4 GB (desktop idles at about 1.3 GB) | 100% | about 67 tokens/s (includes thinking) | 448 s |

The two cannot be loaded together (they add to more than 23.8 GB), so they run one at a time.

## What failed

Both Checker scores were full marks, so the test could not tell the models apart. The strict scorer and code checks
cannot catch a wrong but verbatim quote. Bias scores come from one marker. Both models fabricate on thin ground.

## Reading of the results (by the people who ran it)

The 30B Qwen looked like the more practical Reader candidate (fast, best raw format score so far, solid on
Western-history prompts) but needs the guarded prompt and code checks and must not be trusted for facts.
gpt-oss-safeguard looked like the better Checker candidate (different family, best bias score so far, honest about not
knowing a made-up reference), but is slower, wraps JSON in fences, and also fabricates on contested events.
Neither is cleared for the main model store or for tools.
