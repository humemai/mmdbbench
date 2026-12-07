import glob, re, sys
BASE = ("The same behavior prints on current main, `b22b5e9954` (2026-10-03, engine build stamp "
        "`b22b5e99547576dc8ce804d22fe9cdca4573cf29`), on Temurin 25.0.4 and 21.0.12{extra}.")
EXTRA = {}
def clean(s):
    s = re.sub(r"\n\s*Ours:[^\n]*\n", "\n", s)
    # table: drop the saved-output column
    s = re.sub(r"\| build \| JDK \| saved output \|", "| build | JDK |", s)
    s = re.sub(r"(\|[-| ]*\|)\n", lambda m: m.group(0), s)
    out=[]
    for l in s.split("\n"):
        if l.startswith("| lib-") and "hunt-parser" in l:
            l = re.sub(r"\| `hunt-parser-20261003/[^`]*` ", "", l)
        if re.match(r"^\|[-| ]+\|$", l) and l.count("|") == 5:
            l = "|---|---|---|"
        out.append(l)
    s = "\n".join(out)
    s = re.sub(r"[;,]? ?`hunt-parser-20261003/final/\w+\.java` is byte-identical to the block below\.", " The block below is the whole file.", s)
    s = re.sub(r"\(`hunt-parser-20261003/[^`]*`(?:, `[^`]*`)*\)", "", s)               # ( `path` ) and ( `path`, `path` )
    s = re.sub(r",? ?`hunt-parser-20261003/[^`]*`", "", s)                              # , `path`
    s = re.sub(r"\(`hunt-parser-20261003/[^`]*`: ", "(", s)                              # (`path`: 'a', 'b' ...)
    s = re.sub(r"\(`hunt-parser-20261003/[^`]*`, ", "(", s)
    return s

NEWEST_LINE = ("The same behavior prints on current main, `b22b5e9954` (2026-10-03, engine build stamp "
               "`b22b5e99547576dc8ce804d22fe9cdca4573cf29`), on Temurin 25.0.4 and 21.0.12{extra}.")
EXTRA2 = {
    4: ", apart from the stderr log lines",
    6: ", with other timings and the same outcomes in every row",
    7: ", with other timings and the same outcomes in every row",
    9: "; the parse times of the selector there were 223, 870, 3457, and 14286 ms for N = 2,500, 5,000, 10,000, and 20,000 (JDK 25), and 38 and 18 ms for the array literal and the IN list at N = 20,000",
}
MANUAL = {
 1: [("(, a `grep -n WS` of the file at that commit: lines 83, 84 and 544)", "(a `grep -n WS` of the file at that commit: lines 83, 84 and 544)"),
     ("(`//` is not an SQL comment: `mismatched input '/'` in the first run, `out/meta-test.log`)", "(`//` is not an SQL comment)"),
     ("and wrote no hex literals in SQL (next-but-one draft) .", "and wrote no hex literals in SQL, which the SQL parser rejects (a separate report)."),
     ("Searches of the tracker : ", "Tracker searches for ")],
 3: [("(see the next draft)", "(a separate report)")],
 4: [(", including the three functions above (, harness `FuncSweep.java`), and also `percentile`, `intersect`, `both`, `out`, `in`, `fulltext.searchFields` and the other `vector.*` functions; the method sweep (`out/fs-sqlmethod-cecb25.summary.txt`) lists `asdate`, `asdatetime`, `hash` and `normalize`.",
      ", among them the functions above and also `percentile`, `intersect`, `both`, `out`, `in`, `fulltext.searchFields` and the other `vector.*` functions; the sweep harness is not part of this report. A sweep of the SQL methods lists `asdate`, `asdatetime`, `hash` and `normalize`."),
     ("Searches 'null guard', 'null argument function', 'asDate', 'randomInt', 'encode function' .", "Tracker searches for 'null guard', 'null argument function', 'asDate', 'randomInt', and 'encode function' found no other report.")],
 5: [("(, cases 5154, 108699, 107993, 221501 and 242000)", ""), ("tracker searches 'schema:'", "tracker searches for 'schema:'")],
 6: [("): frames in, cases 173 to 175.", ")."), ("(: 'StackOverflowError SQL'", "(tracker searches for 'StackOverflowError SQL'")],
 7: [(" (, DEEP lines `pattern-paren-path` and `exists-subquery-nest`)", ""), ("; frames are in.", "."), ("(: 'Cypher StackOverflowError'", "(tracker searches for 'Cypher StackOverflowError'"),
     ("this draft is the cases it does not count", "this report is the cases it does not count")],
 8: [("(2026-01-23, #3195;)", "(2026-01-23, #3195)"), ("(, empty)", "(empty)"), ("Tracker search 'hexadecimal literal', 'hex', 'Invalid integer' :", "Tracker searches for 'hexadecimal literal', 'hex', and 'Invalid integer':")],
 9: [(" In the mutation run, a 589 KB statement with such a selector after `count(*)` held the parser for more than 10 s (watchdog hang, HANG case=4685).", ""),
     ("and others;, output `work/out/Scaling-cecb-jdk25.txt`)", "and others)"), ("(: 'array selector'", "(tracker searches for 'array selector'")],
 10: [(" (, value `\\ud83d`)", ""), ("Tracker searches 'surrogate'", "Tracker searches for 'surrogate'")],
}
def polish(n, body):
    body = re.sub(r"\A\s*Level: engine\s*\n+", "", body)
    body = body.replace("lib-oct, 26.10.1-SNAPSHOT, build 417314c18d (2026-09-17)", "main `417314c18d` (2026-09-17)")
    body = body.replace("lib-cecb, 26.10.1-SNAPSHOT, build 04bb03ebec (2026-10-02)", "main `cecb369df9` (engine build stamp `04bb03ebec`, 2026-10-02)")
    body = body.replace("lib-2691, release 26.9.1, build 9cea8e848f (2026-09-03)", "release 26.9.1 (2026-09-03)")
    body = body.replace("### Output, lib-cecb (26.10.1-SNAPSHOT, build 04bb03ebec), JDK 25", "### Output on main `cecb369df9` (engine build stamp `04bb03ebec`), Temurin 25")
    body = body.replace("vs. lib-cecb JDK 25", "vs. main `cecb369df9` Temurin 25")
    body = body.replace("as the first argument The block below", "as the first argument. The block below")
    body = body.replace("Compile it against the jars of a build", "Compile it against the engine jars of a build")
    for old, new in MANUAL.get(n, []):
        assert body.count(old) == 1, (n, old[:60], body.count(old))
        body = body.replace(old, new)
    # dedupe the per-build "Difference" blocks
    blocks = re.findall(r"Difference, ([^\n]*):\n\n```\n(.*?)```\n\n", body, flags=re.S)
    if blocks:
        norm = lambda t: "\n".join(l for l in t.split("\n") if not l.startswith(("---", "+++")))
        distinct = {}
        pretty = lambda w: w.replace("oct JDK", "main `417314c18d` Temurin").replace("2691 JDK", "release 26.9.1 Temurin").replace("cecb JDK", "main `cecb369df9` Temurin")
        for who, text in blocks: distinct.setdefault(norm(text), []).append(pretty(who))
        body = re.sub(r"Difference, [^\n]*:\n\n```\n.*?```\n\n", "", body, flags=re.S)
        add = ""
        for text, whos in distinct.items():
            add += "Difference of " + ("the older runs (" + ", ".join(whos) + ")" if len(distinct) == 1 else ", ".join(whos)) + " from the main `cecb369df9` Temurin 25 output" + (", which is the same in each of them" if len(whos) > 1 else "") + ":\n\n```\n" + text.strip("\n") + "\n```\n\n"
        body = body.replace("\n## Cause", "\n" + add.rstrip("\n") + "\n\n## Cause", 1) if "\n## Cause" in body else body + add
        body = body.replace("differs (3 lines, see below)", "differs (see below)").replace("differs (6 lines, see below)", "differs (see below)").replace("differs (1 lines, see below)", "differs (see below)")
    # current main line after the comparison table (before the first '## Cause' or the draft-9 table heading)
    line = NEWEST_LINE.format(extra=EXTRA2.get(n, ""))
    anchor = "\n## Cause"
    assert anchor in body, n
    body = body.replace(anchor, "\n" + line + "\n" + anchor, 1)
    body = re.sub(r"\n{3,}", "\n\n", body).rstrip("\n") + "\n"
    return body

for f in sorted(glob.glob("draft-*.md"), key=lambda x:int(re.search(r"draft-(\d+)",x).group(1))):
    n = int(re.search(r"draft-(\d+)", f).group(1))
    t = open(f).read()
    title = t.split("\n",1)[0].lstrip("# ").strip()
    body = t.split("\n",1)[1].lstrip("\n")
    body = polish(n, clean(body))
    body = re.sub(r"\n{3,}", "\n\n", body).rstrip("\n") + "\n"
    open(f"issue-bodies/pf-{n}.title","w").write(title+"\n")
    open(f"issue-bodies/pf-{n}.md","w").write(body)
    left = [ (i+1,l[:200]) for i,l in enumerate(body.split("\n")) if re.search(r"hunt-parser|(?<![A-Za-z/])(out|work|dups|final)/[\w./-]+|\.jsonl|\.stdout|\.log\b|FuncSweep|PFuzz|\bOurs\b", l)]
    print(n, len(body), "leftover:", len(left))
    for i,l in left: print("   ", i, l)
