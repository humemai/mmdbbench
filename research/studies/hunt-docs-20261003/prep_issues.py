import glob, re
for f in sorted(glob.glob("draft-*.md"), key=lambda x:int(re.search(r"draft-(\d+)",x).group(1))):
    n = int(re.search(r"draft-(\d+)", f).group(1))
    t = open(f).read()
    title, body = t.split("\n", 1)
    assert title.startswith("Title: "), f
    body = re.sub(r"\n*<!--.*?-->\s*$", "", body.lstrip("\n"), flags=re.S).rstrip("\n") + "\n"
    assert not re.search("[, –]", body), f"dash in {f}"
    assert "<!--" not in body and "hunt-docs" not in body and "~" not in body and "Ours" not in body, f"private text in {f}"
    lines = body.split("\n"); fence = False; flags = []
    for i, l in enumerate(lines[:-1]):
        if l.startswith("```"): fence = not fence; continue
        if fence: continue
        nx = lines[i+1]
        if l.strip() and nx.strip() and not nx.startswith(("```", "-", "*", "|", "#", ">")) and not l.startswith(("-", "*", "|", "#", ">")): flags.append(i+1)
    open(f"issue-bodies/dc-{n}.title", "w").write(title[7:] + "\n")
    open(f"issue-bodies/dc-{n}.md", "w").write(body)
    print(n, len(body), "wraps:", flags, "|", title[7:80])
