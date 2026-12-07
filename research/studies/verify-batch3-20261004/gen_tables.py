"""gen_tables.py: markdown before/after tables for the reply drafts, built from out/*.txt (no hand transcription).
Usage: python3 gen_tables.py > out/tables.md"""
import os
import re

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
B, A = "0bb737d458", "2e09816904"


def lines(name):
    with open(os.path.join(OUT, name + ".txt")) as f:
        return [re.sub(r"127\.0\.0\.1:\d+", "127.0.0.1:PORT", l.rstrip("\n")) for l in f if not l.startswith("# ")]


def short(v):
    v = v.strip()
    m = re.search(r"error (-?\d+)(?: \((\w+)\))?", v)
    if v.startswith("ERROR") or "MongoCommandException" in v:
        return f"error {m.group(1)} {m.group(2) or ''}".strip() if m else "error"
    return v


def mongo_block(ls, head):
    res, on = {}, False
    for l in ls:
        if l.startswith("== "):
            on = l.strip() == "== " + head
            continue
        if on and "->" in l and "SQL on the database" not in l:
            k, v = l.strip().split(" -> ", 1) if " -> " in l else l.strip().split("->", 1)
            res[k.strip()] = short(v)
        elif on and l.strip() and "SQL on the database" not in l:
            res[l.strip()] = None
    return res


def cell(s):
    return "`" + s.replace("|", "\\|") + "`"


def mongo_table(cls, arms=(("before", B), ("after", A))):
    oracle = mongo_block(lines(f"oracle/{cls}.mongo7"), "MongoDB 7")
    cols = [(arm, sha, jdk, mongo_block(lines(f"{cls}.{arm}-{jdk}"), "ArcadeDB")) for arm, sha, in arms for jdk in ("25", "21")]
    hdr = "| filter | MongoDB 7 | " + " | ".join(f"`{sha}` JDK {jdk}" for _, sha, jdk, _ in cols) + " |"
    out = [hdr, "|" + "---|" * (2 + len(cols))]
    for k, v in oracle.items():
        if v is None:
            continue
        out.append(f"| {cell(k)} | {v} | " + " | ".join(str(c.get(k)) for *_, c in cols) + " |")
    other = [k for k, v in oracle.items() if v is None]
    return "\n".join(out), other


for cls in ("MongoTypeBracketing", "MongoArrayElements", "MongoNestedExists"):
    t, other = mongo_table(cls)
    print(f"### {cls}\n\n{t}\n")
    for k in other:
        print("non-arrow line in oracle:", k)
# deleteMany/updateMany lines carry no arrow; print them per arm
for cls in ("MongoTypeBracketing", "MongoArrayElements", "MongoNestedExists", "MongoDottedCollection"):
    print(f"### {cls}: lines without an arrow")
    for name in [f"oracle/{cls}.mongo7"] + [f"{cls}.{a}-{j}" for a in ("before", "after") for j in ("25", "21")]:
        ls = lines(name)
        head = "MongoDB 7" if name.startswith("oracle") else "ArcadeDB"
        on = False
        for l in ls:
            if l.startswith("== "):
                on = l.strip() == "== " + head
                continue
            if on and "->" not in l and l.strip():
                print(f"  {name:36} {l.strip()}")
    print()
