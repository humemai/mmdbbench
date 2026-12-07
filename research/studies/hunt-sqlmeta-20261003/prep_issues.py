"""Parent's prep of the SQL metamorphic drafts for filing: title file, body file, and the corrections found in review."""
import glob, os, re

NEWEST = ("The same lines print on current main, `b22b5e9954` (2026-10-03, engine build stamp "
          "`b22b5e99547576dc8ce804d22fe9cdca4573cf29`), on Temurin 25.0.4 and 21.0.12.")
DOCS = "39c3681e14829c677128de3a7530ff6f211123ee"

def fix(n, s):
    if n == 5:
        old = "I found no issue for a FLOAT."
        assert s.count(old) == 1
        s = s.replace(old, old + " An open pull request, #8980 (for #8972), changes `LSMTreeIndexMutable` and `LSMTreeIndexAbstract`; its head `fd91b9954e` does not contain the merge of #8968, so I could not tell whether it affects this repro.")
    if n == 6:
        old = ("**Versions affected:** main `417314c18` (2026-09-17) and 26.9.1 print identical lines on Temurin 25 and 21. Only `Random(6)` fails there: "
               "`Random(6): cycle 647, WHERE b = true threw java.lang.IllegalArgumentException: newPosition > limit: (20 > 18)` on `417314c18` and "
               "`Random(6): cycle 647, WHERE b = true threw java.lang.IllegalArgumentException: newPosition > limit: (20 > 18)` on 26.9.1, and `Random(1)` to `Random(5)` print "
               "`no failure in 3000 cycles`. On main it is the other way round for `Random(5)` and `Random(6)`, which print `no failure in 3000 cycles`.")
        assert s.count(old) == 1, "draft 6 versions paragraph changed"
        new = ("**Versions affected:** main `417314c18` (2026-09-17) and 26.9.1 print identical lines on Temurin 25 and 21. On both, only `Random(6)` fails: "
               "`Random(6): cycle 647, WHERE b = true threw java.lang.IllegalArgumentException: newPosition > limit: (20 > 18)`, and `Random(1)` to `Random(5)` print "
               "`no failure in 3000 cycles`. On main it is the other way round: `Random(1)` to `Random(4)` fail and `Random(5)` and `Random(6)` print `no failure in 3000 cycles`.")
        s = s.replace(old, new)
    if n == 7:
        old = ("**Versions affected:** main `417314c18` (2026-09-17) and 26.9.1, each on Temurin 25 and 21, print the same lines apart from the version line, "
               "for example `SELECT m / 0 AS r FROM T     -> ArithmeticErrorException: / by zero`.")
        assert s.count(old) == 1, "draft 7 versions paragraph changed"
        new = ("**Versions affected:** main `417314c18` (2026-09-17) and 26.9.1, each on Temurin 25 and 21, print the same lines apart from the version line, "
               "for example `SELECT m / 0 AS r FROM T     -> ArithmeticErrorException: / by zero`, with one exception: 26.9.1 prints `SELECT 7.0 / 0 AS r FROM T   -> Infinity (Float)` and "
               "`SELECT 0.0 / 0 AS r FROM T   -> NaN (Float)` where main prints `(Double)`.")
        s = s.replace(old, new)
        assert "dd1e4abaaaafe63bdc1918e645c4986d7e12b919" in s
        s = s.replace("dd1e4abaaaafe63bdc1918e645c4986d7e12b919", DOCS)
        s = s.replace("at the docs commit linked above", "at the docs commit linked above (the docs `main` of 2026-10-03)")
    # every draft: the newest-main sentence, appended to the versions paragraph
    lines = s.split("\n")
    hit = [i for i, l in enumerate(lines) if l.startswith("**Versions affected:**")]
    assert len(hit) == 1, (n, hit)
    lines[hit[0]] = lines[hit[0]] + " " + NEWEST
    s = "\n".join(lines)
    return s

for f in sorted(glob.glob("draft-*.md")):
    n = int(re.match(r"draft-(\d+)-", f).group(1))
    s = open(f).read()
    title, body = s.split("\n", 1)
    assert title.startswith("Title: ")
    body = fix(n, body.lstrip("\n"))
    body = re.sub(r"\n*<!--.*?-->\s*$", "", body, flags=re.S).rstrip("\n") + "\n"
    assert ", " not in body and "–" not in body, f"dash in {f}"
    open(f"issue-bodies/sqlmeta-{n}.title", "w").write(title[len("Title: "):] + "\n")
    open(f"issue-bodies/sqlmeta-{n}.md", "w").write(body)
    print(n, len(body), title[7:80])
