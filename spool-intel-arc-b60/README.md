# Spool agent swarms on an Intel Arc Pro B60 (30 December 2026)

**Author:** SinfuLee Cerebral. I design and direct this lab; my AI team executes the runs and the analysis under my rules (see [CREDITS.md](../CREDITS.md)).

**Date:** 30 December 2026.

## Summary

[Spool](https://github.com/matt-quant-heads-io/spool), an MIT-licensed project by Matthew Siper, ran on a single Intel Arc Pro B60 24 GB. We served the models with llama.cpp b13774 using the SYCL backend on Windows, and ran Spool itself in WSL2.

- Qwen3.5-2B completed 300 agents per six-minute cycle at every tested server size from 4 to 128 parallel slots. One server completed 520 agents in under six minutes. With 1,200 agents spread over three server processes on the same GPU, 1,012 finished within twelve minutes.
- On 30 short questions with known answers, one Qwen3.5-2B agent scored 64.4%. A team of eight scored 87.8%, and the best mixture, twelve 2B agents plus four 0.6B agents, scored 92.2%.
- Qwen3.5-9B scored lower than the smaller models. It often filled in its short answer before writing its reasoning, and as a leader it sometimes replaced a correct majority answer with a wrong one.
- DeepSeek V4.1 Flash, used alone through OpenRouter, scored 100% at $0.048 per 1,000 answers.

The questions were too easy to show what a swarm adds on harder work. Treat the results below as a first test of one GPU and one small question set.

## Setup

| Item | Details |
|---|---|
| Computer | Windows 11, Intel Core i5-14400F, 64 GB RAM |
| GPU | Intel Arc Pro B60 24 GB |
| Local models | Qwen3-0.6B, Qwen3.5-2B and Qwen3.5-9B, all GGUF Q4_K_M |
| Local runtime | llama.cpp b13774, SYCL. All layers offloaded to the GPU. 2,048 tokens of context per parallel slot. Thinking off. |
| Agent software | Spool commit [7ca885a](https://github.com/matt-quant-heads-io/spool/tree/7ca885a56ba408444b84cdc7463a742425912a55), running in Ubuntu under WSL2 |
| Cloud comparison | `deepseek/deepseek-v4.1-flash-1214` and `deepseek/deepseek-v4-pro` through OpenRouter, reasoning off |
| Safety limits | Stop above 22 GB dedicated GPU memory or on a new display-driver event. The follow-up also stopped if free system RAM fell below 4 GB. |

Spool uses Python to control agents and a Rust process to route their messages. A small bridge passed requests between WSL2 and Windows through standard input and output. Every model server and bridge port listened only on localhost (127.0.0.1). Setting `SPOOL_BACKEND=llama` made Spool send requests in llama.cpp's format.

We did two runs on the same day. The main run was entirely local. The follow-up used Qwen3.5-2B for larger capacity tests and parallel teams, then compared DeepSeek and mixed cloud/local teams.

## Method

**Built-in protocols.** We first ran Spool's default peer-to-peer, hierarchical and debate protocols on its recorded market snapshot and checked that the message logs were valid.

**Capacity.** Each capacity cycle used Spool's built-in benchmark, in which every agent writes an initial and a final answer. In the main run, a group size passed if three consecutive cycles each finished within six minutes. The initial sweep had a limit of 300 agents. The follow-up ran each size once and allowed up to twelve minutes. These tests measure how many agents can finish in time; they do not measure answer accuracy.

**Accuracy.** We used 30 invented questions: ten arithmetic, ten about facts given in the question, and ten logic questions. Each main configuration answered all 30 questions three times, for 90 trials. The questions are withheld, as with the other test sets in this repository.

Spool's built-in peer protocol needs at least 16 agents and produces market forecasts. For the known-answer questions, we therefore wrote a separate procedure that still sends messages through Spool's router. Each agent first answered independently. Agents then read the vote counts and a selection of other answers and revised their own. The single agent also reviewed its own answer. The final answer was the most common answer in the router's message log, with ties going to the earliest of the tied answers. In the debate version, an extra round had agents challenge the opposing answer before the review.

In leader-based teams, the leader wrote an opening plan, the other members answered, and the leader gave the final answer. Leader counts are included in the team size. Models returned JSON containing brief working (up to 180 characters) and an answer (up to 32 characters), at temperature 0.65 and up to 160 generated tokens per local call. Answers were normalized and compared automatically with the known correct answer. A correct explanation with a malformed final answer was scored as wrong.

## Built-in protocols

| Protocol | Agents | Calls/s | p95 latency | Message log |
| --- | ---: | ---: | ---: | ---: |
| Peer to peer | 16 | 3.62 | 3.0 s | Verified |
| Hierarchical | 11 | 1.24 | 4.2 s | Verified |
| Debate | 8 | 2.07 | 4.2 s | Verified |

## Capacity

### First capacity sweep

| Model | Parallel slots | Highest passing agents/cycle | Calls/s | p95 latency | Peak GPU memory |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen3-0.6B | 4 | 96 | 4.13 | 26.3 s | 1.72 GB |
| Qwen3-0.6B | 8 | 192 | 4.60 | 33.7 s | 2.60 GB |
| Qwen3-0.6B | 16 | 48 | 3.88 | 13.7 s | 4.35 GB |
| Qwen3-0.6B | 32 | 192 | 4.08 | 38.5 s | 7.85 GB |
| Qwen3-0.6B | 64 | 216 | 2.94 | 79.2 s | 14.85 GB |
| Qwen3-0.6B | 128 | Did not start | — | — | — |
| Qwen3.5-2B | 4 | 300 | 2.61 | 60.2 s | 2.01 GB |
| Qwen3.5-2B | 8 | 300 | 2.77 | 58.1 s | 2.18 GB |
| Qwen3.5-2B | 16 | 300 | 2.87 | 56.4 s | 2.53 GB |
| Qwen3.5-2B | 32 | 300 | 2.97 | 56.5 s | 3.22 GB |
| Qwen3.5-2B | 64 | 300 | 2.70 | 73.3 s | 4.60 GB |
| Qwen3.5-2B | 128 | 300 | 1.87 | 172.4 s | 9.22 GB |

The p95 latency is the highest per-cycle 95th-percentile call latency among the passing cycles at that group size.

Qwen3.5-2B stopped at 300 in this sweep only because 300 was the maximum. Qwen3-0.6B uses standard attention in every layer, whereas Qwen3.5-2B has a hybrid design that needs less memory for context. That is why the smaller model used more GPU memory. At 128 slots, the 0.6B server could not allocate a 5 GB cache buffer and exited during startup.

GPU memory peaked at **14.85 GB** in the main run and **9.55 GB** in the follow-up. The large capacity tests did not crash the GPU or the computer. There were smaller failures: the 0.6B startup failure above, one Spool process stop during the model-mixture tests that affected three trials, and two more Spool process stops during the parallel-team tests.

### Larger capacity tests with Qwen3.5-2B

| Servers | Agents | Finished within 6 min | Finished within 12 min | Calls/s |
| --- | ---: | ---: | ---: | ---: |
| 1 | 450 | 450 | 450 | 3.07 |
| 1 | 520 | 520 | 520 | 3.09 |
| 1 | 560 | 542 | 560 | 3.1 |
| 2 | 600 | 526 | 600 | 3.19 |
| 3 | 900 | 316 | 900 | 3.09 |
| 3 | 1,200 | 180 | 1,012 | 3.08 |

The single-server six-minute limit was between 520 and 560 agents. Each of these sizes ran once, so that limit is approximate. Adding server processes on the same GPU did not raise throughput much: every test stayed close to 3.1 calls per second.

## Accuracy versus team size

All rows in this section used Qwen3.5-2B.

| Configuration | Trials | Accuracy (correct/trials) | Accuracy by repetition |
| --- | ---: | ---: | ---: |
| Single agent | 90 | 64.4% (58/90) | 63.3%, 70.0%, 60.0% |
| 2 agents, peer review | 90 | 63.3% (57/90) | 70.0%, 53.3%, 66.7% |
| 4 agents, peer review | 90 | 76.7% (69/90) | 83.3%, 63.3%, 83.3% |
| 8 agents, peer review | 90 | 87.8% (79/90) | 86.7%, 80.0%, 96.7% |
| 16 agents, peer review | 90 | 88.9% (80/90) | 93.3%, 90.0%, 83.3% |
| 32 agents, peer review | 90 | 91.1% (82/90) | 93.3%, 86.7%, 93.3% |
| 64 agents, peer review | 90 | 88.9% (80/90) | 86.7%, 90.0%, 90.0% |
| 128 agents, peer review | 90 | 88.9% (80/90) | 86.7%, 90.0%, 90.0% |
| 8 agents, debate | 90 | 85.6% (77/90) | 86.7%, 83.3%, 86.7% |

Most of the gain came by eight agents. We defined a clear improvement as at least 10 percentage points above the single agent, a higher score in at least two of the three repetitions, and a difference larger than the sum of the two groups' standard deviations across repetitions. Eight agents was the smallest team that met this rule. Two agents did not improve on one.

## Mixing local models

Each team had 16 agents, including any leader, except the default hierarchy, which had 11: one 9B leader, two 2B managers and eight 0.6B workers. The 9B server had four parallel slots in these tests.

| Composition | Trials | Accuracy | Time |
| --- | ---: | ---: | ---: |
| 12 × 2B + 4 × 0.6B | 90 | 92.2% | 13.6 min |
| 16 × 2B | 90 | 88.9% | 15.3 min |
| 8 × 2B + 8 × 0.6B | 90 | 87.8% | 11.8 min |
| 4 × 2B + 12 × 0.6B | 90 | 75.6% | 9.8 min |
| 16 × 0.6B | 90 | 72.2% | 6.6 min |
| Default hierarchy (11 agents) | 90 | 67.8% | 7.8 min |
| 9B leading 15 × 2B | 90 | 66.7% | 21.0 min |
| 16 × 9B | 90 | 61.1% | 42.3 min |
| 9B leading 15 × 0.6B | 90 | 61.1% | 12.5 min |

Twelve 2B agents and four 0.6B agents gave the highest local score and took slightly less time than sixteen 2B agents. The difference is three trials out of 90.

### Why the 9B teams scored lower

The 9B model often wrote the `answer` field before the `work` field, even though the schema listed `work` first. The answer field holds only 32 characters. For example, one 9B response gave an invalid answer while its working correctly calculated `45 × 3 = 135` and then `135 − 46 = 89`. The 2B model did this on 37.7% of its first answers as well, but usually recovered during review.

The team of sixteen 9B agents got 8 of 30 arithmetic trials right, compared with 24 of 30 for sixteen 2B agents. On fact questions the scores were 23 and 28 out of 30, and on logic questions 24 and 28.

When a 9B leader worked with 2B agents, the 2B majority was correct in 78 trials. The leader changed 23 of those to a wrong answer. When the 2B majority was wrong, the leader fixed 5 trials. With 0.6B agents, the 9B leader overrode 28 of 81 correct majorities and fixed 2 of 9 wrong ones.

There were no timeouts in these 9B tests, no truncated prompts and no thinking output. The next retest should force the model to write its reasoning first and allow longer answers. That retest has not been run.

## Parallel teams

Each team had 16 Qwen3.5-2B agents. Each server process had 32 parallel slots, and all servers shared the same GPU.

| Servers | Teams | Total agents | Questions | Accuracy | Team answers/hour | Mean latency | Errors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 2 | 32 | 30 | 90.0% | 304.8 | 23.2 s | 0 |
| 1 | 4 | 64 | 30 | 83.3% | 360.8 | 38.4 s | 0 |
| 1 | 8 | 128 | 30 | 86.7% | 355.7 | 73.1 s | 1 |
| 1 | 12 | 192 | 30 | 93.3% | 382.8 | 99.1 s | 0 |
| 1 | 18 | 288 | 36 | 94.4% | 380.7 | 148.2 s | 0 |
| 1 | 24 | 384 | 48 | 79.2% | 374.6 | 199.3 s | 0 |
| 2 | 8 | 128 | 30 | 96.7% | 444.5 | 59.5 s | 0 |
| 3 | 8 | 128 | 30 | 93.3% | 385.7 | 66.2 s | 1 |
| 3 | 24 | 384 | 48 | 83.3% | 428.0 | 177.6 s | 0 |

Throughput counts completed team answers divided by the full time of that test, including the time when the last questions were finishing. Two servers running eight teams gave the highest throughput, 444.5 answers per hour, and 96.7% accuracy. Three servers were not consistently faster. Adding teams increased the wait for each answer.

## DeepSeek and mixed cloud/local teams

| Configuration | Total agents | Trials | Accuracy | Cost per 1,000 answers | Mean latency |
| --- | ---: | ---: | ---: | ---: | ---: |
| Flash alone | 1 | 90 | 100.0% | $0.048 | 1.0 s |
| 4 × Flash | 4 | 90 | 100.0% | $0.228 | 1.9 s |
| 8 × Flash | 8 | 90 | 100.0% | $0.568 | 2.2 s |
| 16 × Flash | 16 | 90 | 100.0% | $1.480 | 3.3 s |
| Flash leading 7 × 2B | 8 | 90 | 96.7% | $0.087 | 22.5 s |
| Flash leading 15 × 2B | 16 | 60 | 100.0% | $0.087 | 29.6 s |
| Flash leading 31 × 2B | 32 | 30 | 90.0% | $0.096 | 38.8 s |
| Flash leading 63 × 2B | 64 | 30 | 90.0% | $0.083 | 73.8 s |
| Flash leading 127 × 2B | 128 | 15 | 93.3% | $0.082 | 83.2 s |
| V4 Pro leading 31 × 2B | 32 | 30 | 100.0% | $1.344 | 39.3 s |
| V4 Pro leading 63 × 2B | 64 | 15 | 93.3% | $1.368 | 73.3 s |
| 2 × Flash | 2 | 90 | 100.0% | $0.102 | 1.4 s |
| V4 Pro alone | 1 | 90 | 96.7% | $0.764 | 2.3 s |
| 4 × V4 Pro | 4 | 90 | 96.7% | $3.814 | 2.8 s |

In rows such as "Flash leading 15 × 2B", DeepSeek wrote the opening plan and the final answer, and the remaining agents were local Qwen3.5-2B. The 15-trial tests used every other question once.

The DeepSeek calls for the configurations reported here, plus two startup checks, cost **$0.71** in total across 7,111 paid API calls. These costs exclude electricity.

DeepSeek Flash alone got every trial right and was cheaper than any tested cloud or mixed team. Adding local agents did not improve on that score.

### Estimated cost of continuous use

These are projections, not measured bills. Mixed teams share one GPU, so their projections are capped at the throughput measured for that configuration.

| Configuration | One team, 24 hours | Eight teams, 24 hours |
|---|---:|---:|
| Flash alone | $4.17 | $33.36 |
| 16 × Flash | $38.75 | $310.00 |
| Flash leading 15 × 2B | $0.25 | $0.76 |
| V4 Pro alone | $28.70 | $229.60 |

## Limits

- **The questions were too easy to show a swarm's real value.** They are short and self-contained, and DeepSeek Flash alone already scored 100%. Harder problems, long documents and tasks that need several steps remain untested.
- **The samples are small.** The mixed local/DeepSeek tests with 32 or more agents used only 15 to 30 trials each. The parallel-team tests used 30 to 48 questions per row. Repeated runs used the same questions, so the trials are not independent questions.
- **One or a few answers change the percentages.** With 30 trials, one question is 3.3 percentage points. Small differences between teams should not be read as clear wins.
- **One computer and one configuration.** All local results are from one B60 with 4-bit models and thinking off. Spool's published benchmarks used different models, precision and serving software, so these numbers are not a direct comparison between GPUs.
- **Benchmark label.** Spool's capacity benchmark required an existing hardware label, and we used `rtx-pro-6000` for that purpose only. Every local measurement here is from the Intel Arc Pro B60.

## Files

| Path | Contents |
|---|---|
| [results/](results/) | CSV versions of the results, including automatic checks of agent messages and the full set of cost projections |
| [scripts/](scripts/README.md) | The benchmark scripts, edited to remove machine-specific paths |

The 30 questions and the raw logs are not published.

## License

The scripts in this folder are MIT-licensed, and the documents and result tables are CC BY 4.0, as in the rest of this repository (see [LICENSE](../LICENSE) and [LICENSE-DOCS.txt](../LICENSE-DOCS.txt)). Spool itself belongs to its author and is used under its MIT license.
