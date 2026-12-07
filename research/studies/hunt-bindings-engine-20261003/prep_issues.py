"""Parent's prep of the engine-level bindings drafts for filing: title, body, the current-main sentence."""
import glob, re
BASE = ("The same lines print on current main, `b22b5e9954` (2026-10-03, engine build stamp "
        "`b22b5e99547576dc8ce804d22fe9cdca4573cf29`), on Temurin 25.0.4 and 21.0.12{extra}.")
EXTRA = {
    14: ", apart from the number in the generated index name",
    16: ", apart from the hashes",
    22: ", apart from the hashes",
    19: ", apart from the line number of one stack frame (`LocalDocumentType.java:2405` where the output above has 2401)",
}
for f in sorted(glob.glob("draft-*.md")):
    n = int(re.match(r"draft-(\d+)-", f).group(1))
    s = open(f).read()
    title, body = s.split("\n", 1)
    assert title.startswith("Title: ")
    body = re.sub(r"\n*<!--.*?-->\s*$", "", body.lstrip("\n"), flags=re.S).rstrip("\n") + "\n"
    lines = body.split("\n")
    hit = [i for i, l in enumerate(lines) if l.startswith("**Versions affected:**")]
    assert len(hit) == 1, (n, hit)
    lines[hit[0]] += " " + BASE.format(extra=EXTRA.get(n, ""))
    body = "\n".join(lines)
    assert not re.search("[, –]", body), f"dash in {f}"
    assert "<!--" not in body
    open(f"issue-bodies/bj-{n}.title", "w").write(title[7:] + "\n")
    open(f"issue-bodies/bj-{n}.md", "w").write(body)
    # hard-wrap check
    fence = False; flags = []
    bl = body.split("\n")
    for i, l in enumerate(bl[:-1]):
        if l.startswith("```"): fence = not fence; continue
        if fence: continue
        nx = bl[i+1]
        if l.strip() and nx.strip() and not nx.startswith(("```", "-", "*", "|", "#")) and not l.startswith(("-", "*", "|", "#")):
            flags.append(i+1)
    print(n, len(body), "wraps:", flags, title[7:70])
