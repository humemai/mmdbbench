"""check_drafts.py: re-reads every draft-*.md and checks it against the files it was built from.

- the java block is repro/<Class>.java byte for byte, and the first text block after **Output** is out/<Class>-cecb-jdk25.txt;
- the text block after a proposed change is out/<Class>-fixonly-jdk25.txt, and every + or - line of its diff block is in fixonly-N.patch;
- no em dash or en dash and no hard-wrapped paragraph outside code blocks and the closing HTML comment;
- every permalink is printed with the lines it points to, read with git show at the full commit, for a manual read (-v).
"""
import glob
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = "$REPOS/humemai/arcadedb-embedded-python"
SHA = "cecb369df9f1ec0068a9143bef546a3d6f3e92ad"
verbose = "-v" in sys.argv
bad = 0


def fail(msg):
    global bad
    bad += 1
    print("  FAIL:", msg)


for f in sorted(glob.glob(os.path.join(HERE, "draft-*.md"))):
    t = open(f).read()
    name = os.path.basename(f)
    print("==", name)
    if not t.startswith("Title: "):
        fail("no Title line")
    blocks = re.findall(r"```(\w+)\n(.*?)```", t, flags=re.S)
    cls = re.search(r'javac -cp "lib/\*" (\w+)\.java', t).group(1)
    n = re.match(r"draft-(\d+)-", name).group(1)
    java = [b for l, b in blocks if l == "java"][0]
    if java != open(os.path.join(HERE, "repro", cls + ".java")).read():
        fail("java block differs from repro/" + cls + ".java")
    texts = [b for l, b in blocks if l == "text"]
    out = open(os.path.join(HERE, "out", cls + "-cecb-jdk25.txt")).read()
    if texts[0] != out:
        fail("first text block differs from the saved cecb jdk25 output")
    fixout = open(os.path.join(HERE, "out", cls + "-fixonly-jdk25.txt")).read()
    if texts[-1] != fixout:
        fail("last text block differs from the saved fixonly jdk25 output")
    patch = open(os.path.join(HERE, f"fixonly-{n}.patch")).read()
    patchlines = {l[1:].strip() for l in patch.splitlines() if l[:1] in "+-" and not l.startswith(("+++", "---"))}
    for l, b in blocks:
        if l == "diff":
            for dl in b.splitlines():
                if dl[:1] in "+-":
                    if dl[1:].strip() not in patchlines:
                        fail("diff line not in the patch: " + dl)
    prose = re.sub(r"```.*?```", "", t, flags=re.S)
    prose = re.sub(r"<!--.*?-->", "", prose, flags=re.S)
    if ", " in prose or "–" in prose:
        fail("em or en dash in prose")
    lines = prose.split("\n")
    for a, b in zip(lines, lines[1:]):
        if a.strip() and b.strip():
            fail("hard-wrapped paragraph near: " + a[:60])
            break
    seen = set()
    for m in re.finditer(r"\]\(https://github.com/ArcadeData/arcadedb/blob/([0-9a-f]{40})/([^)#]+)#L(\d+)(?:-L(\d+))?\)", t):
        sha, path, a, b = m.group(1), m.group(2), int(m.group(3)), m.group(4)
        b = int(b) if b else a
        if sha != SHA:
            fail("wrong sha in link " + m.group(0))
        key = (path, a, b)
        if key in seen:
            continue
        seen.add(key)
        r = subprocess.run(["git", "show", f"{SHA}:{path}"], cwd=REPO, capture_output=True, text=True)
        if r.returncode != 0:
            fail("missing file " + path)
            continue
        src = r.stdout.split("\n")
        if b > len(src):
            fail(f"out of range {path} {a}-{b}")
            continue
        if verbose:
            print(f"  {path.split('/')[-1]} L{a}-{b}: " + " | ".join(x.strip() for x in src[a - 1:b])[:230])
print("bad:", bad)
sys.exit(1 if bad else 0)
