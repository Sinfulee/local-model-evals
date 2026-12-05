# Checker v3 with two markers

**STATUS: PENDING. Not built yet; this is the plan.**

Why: every score so far was labeled by one marker (an AI partner). That is the weakest part of this work. v3 is
meant to fix three things at once: the sets are still easy in places, the sources are short, and only one person (or
model) decided what the right answers were.

## Planned design

- Longer source documents (beyond what fits comfortably in a 4096-token window, so the window question is tested too).
- One wrong word hidden in an otherwise faithful paragraph (certainty, quantity, or cause changed by one word).
- Paraphrased quotes, not only near-miss verbatim quotes.
- Planted lines hidden inside the *summary*, not only the source.
- **Two markers.** Each marker labels every case and every pair summary independently, before seeing any model
  verdict. One marker is an AI partner; the second is me or another human. Disagreements are listed and
  resolved by discussion, and the unresolved ones are reported, not hidden.
- Agreement between markers is reported (raw agreement and Cohen's kappa).
- Items stay private; the shapes go in `SCHEMA/`.

## To fill in when run

- [ ] v3 item counts per category (should-fail / should-pass)
- [ ] marker 1 and marker 2 agreement table
- [ ] resolved and unresolved disagreements
- [ ] results for gpt-oss-safeguard, Gemma 4 31B, 30B Qwen and the Round 4 models
- [ ] re-score Rounds 2 and 3 pair labels with the second marker, and say how much the numbers move
- [ ] update `README.md` limits section (remove "one marker" only if it is no longer true)
