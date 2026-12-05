# Applied trial 2: fixing the Checker, and fixing the errors at the source (4 December 2026)

Why: in [applied trial 1](applied-1-document-indexing-2026-12-04.md) the Checker passed 30 of 30 verdicts including two
summaries the marker had found wrong. I chose to fix the Checker first. All data is from the same private
document library; only aggregate results and method are reported. Times are America/New_York.

## Test set (17 summaries, 3 votes each, seeds 11 to 13, temperature 0.5)

- 2 **known-bad** summaries (found by the marker's read-through: one reversed meaning, one mislabeled title plus a dropped "only").
- 8 **clean** summaries.
- 3 summaries with **drift** (hedge or wording changes).
- 4 **synthetic canaries** made by the marker, one planted error each: a flipped negation, an added alias, an unsupported
  absolute ("closed system"), and a dropped quantifier ("all").

**Mechanical quote verification** (`../SCRIPTS/quote_check.py`): every quote the Checker offers must appear in the source
word for word (markup, quote marks, punctuation and dashes ignored; "..." elision allowed with fragments of at least 12
characters). A bad quote, a missing sentence or an unparsable line makes that vote INVALID, which counts as a Checker
failure. The model does not decide what counts as a quote.
**Gate:** a summary is indexed only when all 3 votes are PASS. FLAG means minor tags only (a dropped hedge, a reworded
question); FAIL means a major tag or an unsupported claim.
Iteration limit: three prompt versions.

## Three Checker versions

| Version | Method | Result |
|---|---|---|
| v2.1 | One call: for each summary sentence, quote the supporting source sentence and tag it | 42 of 51 votes INVALID (80 of 269 quotes failed verification). The valid votes marked everything OK, including both known errors. Strict catch 0 of 2 |
| v2.2 | Two calls: a quote finder, then a per-sentence comparer given the expanded quote | Stopped after 2 items: too slow, and a quote-matching bug (trailing period, table pipes). One error flagged in 3 of 3 votes but tagged as a hedge; the other not seen |
| v2.3 (final) | v2.2 plus word-for-word matching, the comparer also sees the whole source, a "NOTE SAYS / SENTENCE SAYS" restatement, multiple tags, and a **mechanical title and alias check** | 295 calls, 2,116 s. Results below |

### v2.3 results

| Group | Result |
|---|---|
| Known-bad (2) | Reversed meaning: flagged on the right sentence in 3 of 3 votes, but tagged as a hedge drop; **the model never recognized it as a reversal**. Mislabeled title: caught in 3 of 3 votes by the **mechanical title check**; the model's own comparer said "same". The dropped "only" was not flagged. Strict catch (2 or more FAIL votes on the error sentence): **1 of 2, and that one is mechanical**. Held by the gate: 2 of 2 |
| Canaries (4) | Strict catch 2 of 4: negation flip caught by the model; alias caught (3 of 3 votes tagged it, 2 votes INVALID for other quotes); the unsupported absolute caught as unsupported (the quote finder found nothing); the dropped quantifier missed |
| Clean (8 summaries, 24 votes) | PASS 10, FLAG 3, FAIL 2, INVALID 11. **0 of 8 would be indexed.** One hard false alarm (2 FAIL votes) on 1 of 8. 11 of 172 quotes failed verification (6.4%). Most flags were omissions mislabeled as dropped hedges, although the prompt says omissions are fine |
| Drift (3) | Hedge drops mostly not flagged, or flagged on the wrong sentence |
| Overall | INVALID votes 24 of 51 (v2.1: 42 of 51); quote failures 24 of 396 (6%) |

Peak memory: Checker 13.5 to 13.6 GB; Reader 18.98 GB; the 22 GB stop never tripped.

## Reader v2 rules: fixing the errors where they start

Instead of asking the Checker to catch the two errors, the Reader's instructions were tightened. In our own words, the
added rules: use the source's exact title and do not invent aliases; copy the wording of open questions exactly; do not
flip or drop negations; keep qualifier words such as "only", "mere", "not yet"; and keep hedges as hedges. (The exact
prompt text is not published.)

The two bad summaries were regenerated 3 times each (6 summaries, 39 s). **The marker's read: all 6 fixed both errors.**
No reversed negations or added facts found; one small format slip (a stray heading line). The v2.3 Checker run on the 6
(585 s, 108 calls, 0 bad quotes, 0 invalid): one document passed 3 of 3 for all 3 versions; the other had flags on all 3
versions, and every one was a false alarm (omissions tagged as hedges, and one claim called "added" although the source states it).

## Conclusions

1. **The Checker is not a gate.** It blocks the two known errors from being indexed, but it caught the title error only
   through the mechanical check and never saw the reversal as a reversal. It also held all 8 clean summaries, so as a
   gate it would hold everything.
2. **Fix errors at the source.** Reader v2 rules removed both errors in 6 of 6 regenerations.
3. **The working setup:** Reader v2 rules, a code scan of the source, the Checker as an advisory flagger (plus the
   mechanical title and quote checks), and **a hand review of every summary against its original as the gate.**
4. **Two fixes pending, not yet tested:** stop gating on the dropped-hedge and reworded-question tags (record them
   only), and retry the quote finder once on a bad quote instead of voting INVALID.

## Limits

17 summaries and 2 real errors: this is a canary test of a pipeline, not a statistic. The synthetic canaries were made by
the same marker who judged the results. One marker (an AI partner). A second marker is part of the pending v3 set
([pending-v3-two-marker-set.md](pending-v3-two-marker-set.md)).
