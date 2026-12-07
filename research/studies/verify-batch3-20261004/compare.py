"""compare.py: (1) JDK 25 vs 21 per class and arm, after removing the header, the version line, and port numbers;
(2) for the four MongoDB repros, the ArcadeDB lines of each arm against the "== MongoDB 7" lines printed in the issue body
(saved from the issue with gh to ISSUE_DIR/issue-N-body.md). Streams the files line by line. Writes to stdout."""
import os
import re
import sys

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
ISSUE_DIR = os.path.expanduser("~/hunt-work/verify-batch3/gh")
CLASSES = ["IntegerIndexFractionalOperand", "Extra9021", "Repro1", "ReadonlyArrayProperty", "Extra9023", "IndexRangePartnerIsColumn",
           "Extra9029", "MongoImplicitCreate", "Extra9065", "MongoTypeBracketing", "MongoArrayElements", "MongoNestedExists",
           "MongoDottedCollection"]
MONGO = {"MongoTypeBracketing": 9136, "MongoArrayElements": 9137, "MongoNestedExists": 9138, "MongoDottedCollection": 9139}


def norm(path):
    out = []
    with open(path) as f:
        for line in f:
            if line.startswith("# engine jar stamp") or line.startswith("ArcadeDB ") or line.startswith("java "):
                continue
            out.append(re.sub(r"127\.0\.0\.1:\d+", "127.0.0.1:PORT", line.rstrip("\n")))
    return out


def block(lines, head):
    """lines after '== head' up to the next '== ' line, without the SQL-on-the-database lines"""
    res, on = [], False
    for line in lines:
        if line.startswith("== "):
            on = line.strip() == "== " + head
            continue
        if on and line.strip() and "SQL on the database" not in line:
            res.append(re.sub(r"127\.0\.0\.1:\d+", "127.0.0.1:PORT", line.rstrip()))
    return res


def issue_oracle(n):
    body = open(os.path.join(ISSUE_DIR, f"issue-{n}-body.md")).read()
    blocks = re.findall(r"```(\w*)\n(.*?)```", body, re.S)
    for lang, text in blocks:
        if "== MongoDB 7" in text and "java 25" in text:
            return block(text.splitlines(), "MongoDB 7")
    return None


arms = sys.argv[1:] or ["before", "after"]
print("JDK 25 vs JDK 21 (header, version line, and ports removed)")
for c in CLASSES:
    for arm in arms:
        a, b = os.path.join(OUT, f"{c}.{arm}-25.txt"), os.path.join(OUT, f"{c}.{arm}-21.txt")
        if os.path.exists(a) and os.path.exists(b):
            print(f"  {c:30} {arm:7} {'identical' if norm(a) == norm(b) else 'DIFFERENT'}")
print("MongoDB repros: ArcadeDB lines against the MongoDB 7 lines in the issue")
for c, n in MONGO.items():
    oracle = issue_oracle(n)
    for arm in arms:
        for jdk in ("25", "21"):
            p = os.path.join(OUT, f"{c}.{arm}-{jdk}.txt")
            if not os.path.exists(p):
                continue
            mine = block(norm(p), "ArcadeDB")
            diff = [(m, o) for m, o in zip(mine, oracle) if m != o]
            same = len(mine) == len(oracle) and not diff
            print(f"  #{n} {c:24} {arm:7} JDK {jdk}: {'matches MongoDB 7' if same else f'{len(diff)} of {len(oracle)} lines differ'}")
            if not same and jdk == "25":
                for m, o in diff:
                    print(f"      ours   {m.strip()[:110]}\n      mongo7 {o.strip()[:110]}")
                if len(mine) != len(oracle):
                    print(f"      line counts {len(mine)} vs {len(oracle)}")
