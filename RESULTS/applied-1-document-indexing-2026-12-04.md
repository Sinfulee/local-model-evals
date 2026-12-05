# Applied trial 1: indexing a private document library (4 December 2026)

After the model rounds, the chosen team was put to work on a real job: reading, checking and indexing a private
document library on my own PC, in small packets. **The documents are private and nothing from them appears in
this repository.** This file reports method and aggregate numbers only. Times are America/New_York.

## The pipeline (each document goes through every gate)

1. **Scan** the source for planted instructions, NUL bytes, executable headers and script patterns (code, no model).
2. **Reader** (Gemma 4 26B, guarded prompt, thinking off) writes a summary. Front matter is stripped first.
3. **Checker** (gpt-oss-safeguard, 3 votes per summary). The index rule: a summary is indexed only if all 3 votes pass.
4. **Marker check.** A person or AI partner reads every original in full and checks every summary sentence by
   sentence. This is the real gate; the Checker is a second opinion.
5. **Embed** document chunks and summaries with a local embedding model, then **test retrieval** with queries.

One model is loaded at a time, except one deliberate co-residence test (Reader plus embedder). A 22 GB GPU-memory
stop was active throughout and never tripped. No model had tools. Nothing was written to my storage by a model;
a separate agent files results.

## The embedder

`qwen3-embedding:0.6b`: official library tag, 639 MB, 1024-dimension vectors, Apache 2.0 (from the upstream model card).
Picked because it is the only sub-1 GB official option with a long shipped window. **Trap avoided:** the bare name
`qwen3-embedding` resolves to the 8B model (4.7 GB), which would not fit beside the Reader under the stop, so the exact
`0.6b` tag was named and approved. Checks before first use: the library ID matched the page (the same build as the
`0.6b-q8_0` tag), every file's SHA-256 matched its digest, the file structure was as expected (Q8_0, 1024-length
embedding). It ran 100% on the Intel Arc GPU. We set its window to 2,048 tokens; left at the shipped 32,768, its
working memory would have been far larger than short passages need.

## Packet 1: 5 documents (about 6,500 tokens)

| Stage | Result |
|---|---|
| Scan (5 chosen + 2 reserves) | all clean, 0.15 s |
| Reader (5 summaries) | 32.4 s including a 16.4 s model load |
| Checker (15 verdicts) | 62.1 s; all 5 summaries 3 of 3 PASS |
| Marker check | **0 bad, 0 embellished** of 5; some omissions (dropped list items), no errors |
| Embeddings | 18 vectors (13 chunks, 5 summaries), all 1024 dimensions, all unit length; 3.2 s |
| Whole packet, sandbox start to stop | about 8 minutes including the pull and the co-residence test |
| Smoke search (3 queries over 13 chunks) | 3 of 3 correct at rank 1 |

Caveats the run itself recorded: a small, easy sample (short, hedged, definitional documents); the queries were written
after reading the documents; summary vectors found the right document less reliably than chunk vectors.

## Packet 2: 10 long, dense documents (about 22,800 tokens, 3.5 times packet 1)

Chosen on purpose to stress the Reader's padding and embellishment habit: seven long documents (9 to 11 KB) plus three shorter ones.

| Stage | Result |
|---|---|
| Scan (10 chosen + 2 reserves) | all clean, 3.05 s |
| Reader (10 summaries, 6,144 window) | 52.0 s; prompts 1,361 to 2,783 tokens |
| Checker (30 verdicts, 8,192 window) | 94.0 s; **all 10 summaries 3 of 3 PASS** |
| Marker check | **2 bad of 10** (one reversed meaning in a closing open-question sentence, one mislabeled title); 0 of 10 embellished with new facts or causes; 4 with hedge or wording drift |
| Embeddings | 39 chunks + 10 summaries; chunks 32 to 935 tokens, median 568; 15 of 39 under 512 tokens |
| Retrieval | see below |

**The finding that matters:** the Checker passed 30 of 30 verdicts, including both flawed summaries. A PASS does not show
quality. That led to the Checker and Reader work in
[applied-2](applied-2-checker-v2-and-reader-v2-2026-12-04.md). The errors here were small meaning slips (a flipped
negation, a title, hedge words), not the padding and invented causes seen in Round 4, so the longer, denser documents
did not reproduce that failure mode but exposed a different one.

## Retrieval: chunk vectors against summary vectors (19 queries over 15 documents)

Queries were written after reading the documents and are harder than packet 1's: 10 paraphrases that avoid the document
titles and key terms, 6 cross-document queries with 2 or 3 expected documents, and 3 queries for details that live in
the long sections and not in a short summary. Documents are ranked by their best-scoring vector.

| Query kind | n | Chunk: first expected at rank 1 | Chunk: all expected in top 5 | Summary: first expected at rank 1 | Summary: all expected in top 5 |
|---|---|---|---|---|---|
| paraphrase (1 expected) | 10 | 9 | 10 | 3 | 7 |
| cross-document (2 or 3 expected) | 6 | 6 | 6 | 6 | 2 |
| detail | 3 | 3 | 3 | 1 | 1 |
| **all** | **19** | **18** | **19** | **10** | **10** |

Within the top 3: chunk 19 of 19 for the first expected document; summary 13 of 19. For cross-document queries with every
expected document required in the top 3: chunk 5 of 6, summary 0 of 6. **Chunk vectors are clearly better for lookup**
(18 of 19 against 10 of 19 at rank 1). Summary vectors only did well on short, central claims; the 15 summaries share
near-identical vocabulary, so generic ones rank high for unrelated questions. Decision: chunk vectors are the main
index; summary vectors are an overview at most and are never used alone.

## Memory (dedicated GPU memory, desktop included; idle about 1.2 GB)

| Stage | Peak |
|---|---|
| Reader, Gemma 4 26B (4,096 window / 6,144 window) | 18.72 GB / 18.97 GB |
| Checker, gpt-oss-safeguard (6,144 / 8,192 window) | 13.47 GB / 13.52 GB |
| Embedder alone (2,048 window) | 2.2 GB |
| Reader and embedder together | **19.60 GB** (2.4 GB under the stop) |

Adding the 0.6B embedder to the Reader cost about 0.9 GB, as predicted.

## Problems we hit and what we changed

- **Chunking by characters is unreliable** for path-heavy text: file paths tokenize at about 2.7 to 3 characters per token
  against about 4.4 for prose, so two "3,600-character" chunks measured over 1,024 tokens and were split automatically.
  Next time: size chunks by tokens, merge tiny orphan chunks, and tag path-heavy sections so a search can downweight them.
- **Orphan chunks** of 32 to 184 tokens appear where a heading is cut off from a long paragraph; offsets can overlap a
  neighbor by about 100 characters. Harmless, but noisy.
- **The embedder stage is so short** (about 3 s) that a 2-second memory sampler caught only 2 to 4 samples; the
  co-residence run is the better memory measurement.

## Limits

An easy-to-medium test: 15 documents, queries written by the marker after reading the documents (not independent of the
corpus), one marker (an AI partner) for every judgment, and a Checker whose votes are not independent. Do not read 18 of
19 as a retrieval benchmark; read it as "chunk vectors beat summary vectors here, by a lot".
