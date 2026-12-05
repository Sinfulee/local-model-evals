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
- decided which models were dropped from the plan ("fast and small isn't very useful if big and slow does it better");
- decided the working roles after Round 4, and I decide what is published.

## AI partners (Grok Bot and its helper agents)

My AI team wrote all of the code in `SCRIPTS/`, ran the tests, labeled and scored the answers that scripts could not
score, and wrote the first drafts of the results files. They also ran the applied document-indexing, Checker and image
trials, reading every original against every summary as the marker. **I did not write the code by hand**, and the labels
come from one AI marker. A second marker is planned.

## Not ours

Model makers and licenses, as we could verify them (checked 4 December 2026):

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

Please check each model's license yourself before reusing it. Runtime: Ollama. Public-domain texts and invented images
were used as test material. The applied trials used private documents that are not distributed.
