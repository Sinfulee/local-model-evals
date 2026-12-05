"""Mechanical word-for-word quote check. A model never decides whether a quote is real; this script does.

Python 3.8+, standard library only.

A quote is accepted when every fragment of it appears in the source word for word. Markdown marks, wiki links, quote
marks, punctuation, table pipes and dashes are ignored; case and word order are kept. "..." (or the ellipsis
character) splits a quote into fragments; each fragment must be at least 12 characters, so a quote cannot be
stitched together from stray common words.

usage as a script:
    python quote_check.py SOURCE.txt "quoted text" ["more quoted text" ...]
usage as a module:
    from quote_check import verify_quote
    ok, reason = verify_quote(quote, source_text)
"""
import re
import sys


def _strip_markup(s):
    s = re.sub(r"\[\[([^\]|]*\|)?([^\]]*)\]\]", r"\2", s)       # [[link|text]] -> text
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)               # [text](url) -> text
    return re.sub(r"[*_`#>~]", " ", s)


def qnorm(s):
    """Word-for-word form: only letters and digits survive, joined by single spaces."""
    return " ".join(re.findall(r"[^\W_]+", _strip_markup(s)))


def fragments(quote):
    return [qnorm(f) for f in re.split(r"\.\.\.|\u2026", quote) if qnorm(f)]


def verify_quote(quote, source, min_fragment=12):
    text = qnorm(source)
    frags = fragments(quote)
    if not frags:
        return False, "empty quote"
    for f in frags:
        if len(f) < min_fragment:
            return False, "fragment shorter than %d characters: %s" % (min_fragment, f[:40])
        if (" " + f + " ") not in (" " + text + " "):
            return False, "not in source: " + f[:80]
    return True, "ok"


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    src = open(sys.argv[1], encoding="utf-8-sig").read()
    bad = 0
    for q in sys.argv[2:]:
        ok, why = verify_quote(q, src)
        bad += not ok
        print("OK  " if ok else "FAIL", why, "|", q[:80])
    sys.exit(1 if bad else 0)
