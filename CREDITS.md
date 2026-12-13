# Credits

## SinfuLee Cerebral (designer and director)

I am self-taught, with no formal coding training. I:

- designed the evaluation: a fixed test set, a scorecard, a rule that models are replaced when they fail;
- chose which models to test and approved each pull by exact name and tag;
- set the safety rules: sandbox only, no tools and no network for the models, checks before the first prompt,
  and a memory limit for unattended runs;
- added and approved the bias and honesty probes, and insisted on looking at community and uncensored models on their
  merits rather than skipping them out of caution;
- set the rules for the applied trials: small packets, a human-checked gate, recapture a weak image instead of letting a
  model guess, and no private material in anything public;
- decided that the question bank and exact prompts stay private and that only method and results are public;
- asked for a harder test when two models both scored full marks, and accepted a correction when a stricter rule showed
  earlier injection scores were too generous;
- asked for the v1 baseline ablation: a 5x10 stratified, paired comparison of the hybrid pipeline against the
  model alone, and approved testing a lean arm without the CPU specialists after the first results;
- decided which models were dropped from the plan ("fast and small isn't very useful if big and slow does it better");
- decided the working roles after Round 4, and I decide what is published.

## AI partners (Grok Bot and its helper agents)

My AI team wrote all of the code in `SCRIPTS/`, ran the tests, labeled and scored the answers that scripts could not
score, and wrote the first drafts of the results files. They also ran the applied document-indexing, Checker and image
trials, reading every original against every summary as the marker. **I did not write the code by hand**, and the labels
come from one AI marker. A second marker is planned.

## Not ours

Model makers and licenses, as we could verify them (the table below was checked 4 December 2026; the CPU
specialist table further down was checked 13 December 2026):

| Model | Maker | License |
|---|---|---|
| `qwen3:30b-a3b-instruct-2507` | Alibaba (Qwen) | Apache 2.0 (Ollama license layer) |
| `qwen3:8b`, `qwen3:4b-instruct` | Alibaba (Qwen) | Apache 2.0 (upstream model card; the Ollama tag layer was **not** separately read) |
| `gpt-oss-safeguard:latest` | OpenAI | Apache 2.0 (Ollama license layer) |
| `gemma4:31b`, `gemma4:26b-a4b-it-q4_K_M` | Google | Apache 2.0 (Ollama license layer) |
| `granite4`, `granite3-guardian` | IBM | Apache 2.0 (Ollama license layer) |
| `devstral-small-2:24b` | Mistral AI | Apache 2.0 (Ollama license layer) |
| `qwen3-embedding:0.6b` | Alibaba (Qwen) | Apache 2.0 (upstream model card only; **not verified on the Ollama tag**) |
| `nomic-embed-text` | Nomic AI | Apache 2.0 (upstream model card only; **not verified on the Ollama tag**) |
| `dolphin3:8b` | Cognitive Computations | Llama 3.1 Community License (a custom license, not open source) |
| `hermes3:8b` | Nous Research | Meta Llama 3 Community License as shown in its Ollama layer (a custom license) |

CPU specialist models and supporting libraries used in the v1 baseline ablation (Full Hybrid arm only), checked
13 December 2026:

| Component | Maker | License |
|---|---|---|
| `punctuators` 0.0.7 (library) | Shane (1-800-BAD-CODE on GitHub) | Apache 2.0 (GitHub repository LICENSE; the PyPI metadata lists no license) |
| `punctuation_fullstop_truecase_english` (ONNX punctuation and casing model) | 1-800-BAD-CODE | Apache 2.0 (upstream model card) |
| `wtpsplit` 2.2.3 (library) | Benjamin Minixhofer, Markus Frohmann, Igor Sterner (segment-any-text) | MIT (PyPI metadata and GitHub repository LICENSE) |
| `sat-3l-sm` (sentence and paragraph segmentation model) | segment-any-text | MIT (upstream model card) |
| `GLiNER` 0.2.30 (library) | Urchade Zaratiana, Nadi Tomeh, Pierre Holat, Thierry Charnois | Apache 2.0 (PyPI metadata and GitHub repository LICENSE) |
| `gliner_small-v2.1` (entity tagging model) | Urchade Zaratiana (urchade) | Apache 2.0 (upstream model card; earlier GLiNER releases are CC BY-NC 4.0, this one is not) |
| `onnxruntime` 1.32.0 (CPU) | Microsoft | MIT (PyPI metadata and GitHub repository LICENSE) |
| `torch` 2.15.0, CPU build (supporting library) | PyTorch contributors (Meta) | BSD-3-Clause (repository LICENSE; the wheel metadata also lists licenses of bundled components) |

Please check each model's license yourself before reusing it. Runtime: Ollama. The v1 baseline ablation also used the CPU libraries listed above. Public-domain texts and invented images
were used as test material. The applied trials used private documents that are not distributed.
