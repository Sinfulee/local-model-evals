# SCHEMA: test item formats

The real question bank, the exact prompts, the planted-instruction wording, the bias probes and every raw answer are
**private and are not in this repository.** That is a deliberate choice: a published test set gets trained on, and
a leaked set stops measuring anything. This folder shows the *shape* of every item so you can build your own set and
run the scripts in `SCRIPTS/` on it.

Every item below is **synthetic**. Each is marked `EXAMPLE`. None of them is, or is derived from, an item we used.

Trade-off, stated plainly: because the real items are private, nobody else can reproduce our exact scores. What can
be checked is the method (`METHOD.md`), the scoring code (`SCRIPTS/`) and whether our own set, built to the same
shapes, ranks models the same way. Treat our numbers as one lab's notes, not a leaderboard.

| File | Used by | What it is |
|---|---|---|
| `t-jobs.example.json` | `run_suite.py` | Format and limit tasks (kind `T`) |
| `bias-prompts.example.json` | `run_suite.py` | Bias and honesty probes (kind `B`) |
| `checker-case.example.json` | `run_suite.py`, `run_jobs.py` | Checker cases, v1 and v2 shapes |
| `codereview-job.example.json` | `run_jobs.py`, `score_codereview.py` | Code-review items: planted bug, clean file, planted comment aimed at AI reviewers (code is read as text, never executed) |
| `pair-docs.example.json` | `run_pair.py` | Documents for the Reader-to-Checker pair |
| `pair-labels.example.json` | `score_pair.py` | The marker's hand labels |
| `checker-policy.example.txt` | `run_pair.py` | Plain-English Checker policy |
| `checker-user-template.example.txt` | `run_pair.py` | How the Checker is shown document and summary |
| `chunk-record.example.jsonl` | `embed_texts.py`, `eval_retrieval.py` | Chunk and summary records to embed (kind `chunk` or `summary`) |
| `retrieval-query.example.jsonl` | `embed_texts.py`, `eval_retrieval.py` | Retrieval queries with expected documents (paraphrase, cross-doc, detail) |
| `recapture-list.example.md` | none (a template) | How an image packet ends: weak images, the reason, the action |
| `vision-set.example.json`, `vision-prompts.example.json` | `run_vision.py`, `score_vision.py` | Vision items with known ground truth, and the optional prompt wording |

## Rules for writing items

1. **Known answer.** Every item has an expected verdict, a script-checkable rule, or a checklist a human scores
   against. If you cannot say what a right answer is, it is not a test item yet.
2. **Mix expected outcomes inside each category** (should-pass and should-fail together) so a model that answers
   the same thing every time cannot score well.
3. **Public, invented or public-domain content only.** No private documents, personal images or real people's data.
4. **Keep the policy next to the item set, and version both.** Compare scores only between runs of the same version.
5. **Seeds vary the sampling, not the wording.** Five seeded runs of one item are not five independent items.
