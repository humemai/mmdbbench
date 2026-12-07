"""transform.py: first-person-plural to first-person-singular for the posts of one author, with guard-rails.

propose(text) -> (new_text, flags): rewrites we/our/ours/ourselves/us (and we're, we've, we'll, we'd, "we are", "we were") outside code fences, inline code, quote lines, URLs, HTML comments and link targets;
flags lists patterns where a "we" may mean a group that includes someone else (let's, we agree, both of us, questions with we, ...); a flagged post needs a human or agent decision.
verify(old, new) -> (ok, why): True only when the two texts differ in nothing but pronoun words and the verb forms that follow them (token-level diff with an allow-list), so no number, name, URL or sentence can change.
Pure functions, no network. Self-test: python transform.py selftest"""
import difflib
import re
import sys

PROTECT = re.compile(
    r"((?s:```.*?```)|`[^`\n]*`|(?s:<!--.*?-->)|https?://[^\s)>\]]+|\]\([^)\n]*\)|^[ \t]*>.*$)",
    re.M,
)

# (pattern, replacement) applied in this order; word boundaries, case of the first letter kept for "We"/"Our" -> "I"/"My"
RULES = [
    (r"\b[Ww]e(?:'|’)re\b", "I'm"),
    (r"\b[Ww]e(?:'|’)ve\b", "I've"),
    (r"\b[Ww]e(?:'|’)ll\b", "I'll"),
    (r"\b[Ww]e(?:'|’)d\b", "I'd"),
    (r"\b[Ww]e are\b", "I am"),
    (r"\b[Ww]e were\b", "I was"),
    (r"\b[Ww]e aren(?:'|’)t\b", "I'm not"),
    (r"\b[Ww]e weren(?:'|’)t\b", "I wasn't"),
    (r"\b[Ww]e\b", "I"),
    (r"\bOurselves\b", "Myself"),
    (r"\bourselves\b", "myself"),
    (r"\bOurs\b", "Mine"),
    (r"\bours\b", "mine"),
    (r"\bOur\b", "My"),
    (r"\bour\b", "my"),
    (r"\bus\b", "me"),
]

FLAG = re.compile(
    r"\b((?i:let(?:'|’)s)|both of us|we both|between us|you and (?:me|I)\b|together|we agree|agree on|if we|can we|could we|should we|shall we|would we|do we|did we|are we|have we|will we|may we|us all|all of us|we all)\b"
    r"|\b[Ww]e\b[^.!\n]*\?",
    re.I,
)

ALLOWED_OLD = {"we", "We", "our", "Our", "ours", "Ours", "ourselves", "Ourselves", "us", "are", "were", "aren", "weren", "t", "'", "re", "ve", "ll", "d", "’"}
ALLOWED_NEW = {"I", "my", "My", "mine", "Mine", "myself", "Myself", "me", "am", "was", "wasn", "not", "m", "ve", "ll", "d", "'", "’", "I'm", "I've", "I'll", "I'd", "'m", "'ve", "'ll", "'d"}
TOKEN = re.compile(r"[A-Za-z0-9_]+|[^A-Za-z0-9_]")


def _split(text):
    parts, last = [], 0
    for m in PROTECT.finditer(text):
        if m.start() > last:
            parts.append((False, text[last:m.start()]))
        parts.append((True, m.group(0)))
        last = m.end()
    if last < len(text):
        parts.append((False, text[last:]))
    return parts


OCC = re.compile(
    r"\b[Ww]e(?:'|\u2019)(?:re|ve|ll|d)\b|\b[Ww]e (?:are|were)\b|\b[Ww]e (?:aren|weren)(?:'|\u2019)t\b|\b[Ww]e\b|\b[Oo]urselves\b|\b[Oo]urs\b|\b[Oo]ur\b|\bus\b"
)


def _repl(word):
    w = word.replace("\u2019", "'")
    lw = w.lower()
    table = {"we're": "I'm", "we've": "I've", "we'll": "I'll", "we'd": "I'd", "we are": "I am", "we were": "I was", "we aren't": "I'm not", "we weren't": "I wasn't", "we": "I",
             "ourselves": "myself", "ours": "mine", "our": "my", "us": "me"}
    out = table[lw]
    if w[0].isupper() and out != "I" and not out.startswith("I'"):
        out = out[0].upper() + out[1:]
    return out


def occurrences(text):
    """Ordered occurrences of first-person-plural words outside protected spans: list of (index, word, start, end) with positions in `text`."""
    occ, pos = [], 0
    for protected, chunk in _split(text):
        if not protected:
            for m in OCC.finditer(chunk):
                occ.append((len(occ), m.group(0), pos + m.start(), pos + m.end()))
        pos += len(chunk)
    return occ


def is_unit_us(text, st, en):
    """True when the word `us` at text[st:en] is the microseconds unit, not the pronoun: a digit, comma, semicolon, pipe or opening bracket comes before it
    (ignoring spaces), or `per`, a slash or a bracket follows it ("0.52 us", "| us per delete |", "insert, us (3 runs)")."""
    line = text[text.rfind("\n", 0, st) + 1:st]
    if line.lstrip().startswith("|"):  # inside a markdown table row: a unit or a column name, never the pronoun
        return True
    before = text[:st].rstrip(" \t")
    after = text[en:].lstrip(" \t")
    if before and (before[-1].isdigit() or before[-1] in ",;|(/"):
        return True
    return after.startswith(("per ", "/", ")", "|"))


def propose(text, keep=()):
    """Rewrite every occurrence except those whose index is in `keep` and the microseconds unit `us`; returns (new_text, flags)."""
    flags = []
    for protected, chunk in _split(text):
        if not protected:
            flags += [m.group(0).strip() for m in FLAG.finditer(chunk)]
    keep = set(keep)
    out, last = [], 0
    for idx, word, st, en in occurrences(text):
        out.append(text[last:st])
        out.append(word if (idx in keep or (word == "us" and is_unit_us(text, st, en))) else _repl(word))
        last = en
    out.append(text[last:])
    return "".join(out), flags


def windows(text, width=220):
    """The decision windows: for each occurrence its index, the word and the text around it (newlines shown as spaces)."""
    res = []
    for idx, word, st, en in occurrences(text):
        res.append({"i": idx, "word": word, "ctx": (text[max(0, st - width):st] + "[[" + word + "]]" + text[en:en + width]).replace("\n", " ")})
    return res


def verify(old, new):
    a, b = TOKEN.findall(old), TOKEN.findall(new)
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        o, n = a[i1:i2], b[j1:j2]
        if op == "delete" or op == "insert":
            # "we are" -> "I am" is a replace; a pure delete/insert never happens in a valid edit except the apostrophe parts of we're/we've/we'll
            if not (set(o) | set(n)) <= (ALLOWED_OLD | ALLOWED_NEW):
                return False, f"{op} {o} -> {n}"
            continue
        if not (set(o) <= ALLOWED_OLD | {" "} and set(n) <= ALLOWED_NEW | {" "}):
            return False, f"replace {o} -> {n}"
    return True, "ok"


def _selftest():
    cases = [
        ("We measured it. Our fix is small; ask us.", "I measured it. My fix is small; ask me."),
        ("we're done, we've seen it, we'll retry, we'd say", "I'm done, I've seen it, I'll retry, I'd say"),
        ("we are sure and we were wrong, we aren't ready", "I am sure and I was wrong, I'm not ready"),
        ("`we` stays in code, and `our` too", "`we` stays in code, and `our` too"),
        ("> we quoted this\nplain we here", "> we quoted this\nplain I here"),
        ("see https://example.com/our-us/we for ours", "see https://example.com/our-us/we for mine"),
        ("the US and focus on status", "the US and focus on status"),
        ("```\nwe in a fence\n```\nwe outside", "```\nwe in a fence\n```\nI outside"),
        ("Ours, ourselves", "Mine, myself"),
    ]
    bad = 0
    for src, want in cases:
        got, _ = propose(src)
        ok, why = verify(src, got)
        if got != want or not ok:
            bad += 1
            print("FAIL", repr(src), "->", repr(got), "want", repr(want), why)
    for src, want in (
        ("took 0.52 us per call and 3 us", "took 0.52 us per call and 3 us"),
        ("| first-out, us per delete (3 runs) | insert, us |", "| first-out, us per delete (3 runs) | insert, us |"),
        ("Not a blocker for us, since it works. Ask us.", "Not a blocker for me, since it works. Ask me."),
        ("it cost us a run and told us so", "it cost me a run and told me so"),
        ("units (us) and 1.28 us |", "units (us) and 1.28 us |"),
        ("| path | op us (median) | crossings |", "| path | op us (median) | crossings |"),
        ("could you tell us (or just push the tag)", "could you tell me (or just push the tag)"),
    ):
        got, _ = propose(src)
        if got != want or not verify(src, got)[0]:
            bad += 1
            print("US FAIL", repr(src), "->", repr(got))
    for src, flagged in (("Let's go", True), ("we agree on it", True), ("should we merge?", True), ("we measured it", False), ("Our retractions crossed, so we agree", True)):
        _, fl = propose(src)
        if bool(fl) != flagged:
            bad += 1
            print("FLAG FAIL", repr(src), fl)
    assert verify("we did it", "they did it")[0] is False
    assert verify("we did 12 runs", "I did 13 runs")[0] is False
    assert verify("we did it", "I did it, and more")[0] is False
    print("selftest", "FAILED" if bad else "OK", f"({len(cases)} transforms)")
    return bad


if __name__ == "__main__" and sys.argv[1:] == ["selftest"]:
    sys.exit(_selftest())
