#!/usr/bin/env python3
"""Builds draft-N-*.md from the repro sources and the saved outputs. Raises if the six runs of a repro are not identical."""
import re, sys, hashlib, pathlib
H = pathlib.Path(__file__).parent
SHA = "b22b5e99547576dc8ce804d22fe9cdca4573cf29"
GH = f"https://github.com/ArcadeData/arcadedb/blob/{SHA}/"
RUNS = [("b22b", "25"), ("b22b", "21"), ("cecb", "25"), ("cecb", "21"), ("2691", "25"), ("2691", "21")]
NOISE = re.compile(r"^\s*\[stderr\]|^WARNING|^SLF4J|^Oct \d|^INFO:|^\d{4}-\d\d-\d\d ")

def clean(path):
    return [l.rstrip("\n") for l in open(path, errors="replace") if not NOISE.match(l)]

def norm(lines):
    return [re.sub(r"127\.0\.0\.1:\d+", "HOST", re.sub(r"port \d+", "port N", l)) for l in lines if not l.startswith("ArcadeDB ")]

def outputs(cls):
    res = {}
    for b, j in RUNS:
        res[(b, j)] = clean(H / "out" / f"{cls}-{b}-{j}.stdout")
    base = norm(res[("b22b", "25")])
    same = all(norm(v) == base for v in res.values())
    return res, same

def headers(res):
    return {k: v[0] for k, v in res.items()}

def control(cls, kind):
    p = H / "out" / f"{cls}-real-{kind}.txt"
    return [l for l in clean(p)] if p.exists() else None

def draft(n, slug, cls, srcpath, title, body, ctl=None, extra_note=""):
    try:
        res, same = outputs(cls)
    except FileNotFoundError as e:
        print("SKIP", n, cls, "outputs not there yet"); return
    if not same:
        raise SystemExit(f"{cls}: outputs differ across builds/JDKs")
    code = open(H / srcpath).read().rstrip("\n")
    hd = headers(res)
    out25 = "\n".join(res[("b22b", "25")])
    builds = (f"main `b22b5e9954` (jars `lib-b22b`, stamp `b22b5e9954`), main `cecb369df9` (jars `lib-cecb`, stamp `04bb03ebec`), and the 26.9.1 release (stamp `9cea8e848f`), "
              "each on Temurin 25 with `-XX:+UseCompactObjectHeaders` and on Temurin 21: the six runs print identical lines apart from the version line.")
    s = f"Title: {title}\n\n{body['intro']}\n\n"
    if body.get("cause"):
        s += body["cause"] + "\n\n"
    s += f"**Repro** (`{pathlib.Path(srcpath).name}`; `lib/` holds the HA-free server jars of one build, `mongo-clib/` the MongoDB Java driver 5.2.1 jars where the repro uses it)\n\n"
    s += "```bash\njavac -cp 'lib/*" + (":mongo-clib/*" if "Mongo" in cls else "") + f"' -d cls {pathlib.Path(srcpath).name}\n"
    s += "java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*" + (":mongo-clib/*" if "Mongo" in cls else "") + f":cls' {cls} /tmp/{cls}-root\n```\n\n"
    s += "The program starts the server in-process" + body.get("how", "") + ". On Temurin 21 use the same command without `-XX:+UseCompactObjectHeaders`.\n\n"
    s += f"```java\n{code}\n```\n\n"
    s += f"**Output** on main at `b22b5e9954`, Temurin 25 (saved as `out/{cls}-b22b-25.stdout`):\n\n```\n{out25}\n```\n\n"
    if ctl:
        s += body.get("ctl_intro", "**Control** (same steps against a real server)") + f" (the first line names the client jars on the classpath, the answers come from the real server; saved as `out/{cls}-real-{ctl[0]}.txt`):\n\n```\n" + "\n".join(ctl[1]) + "\n```\n\n"
    s += f"**Versions affected:** {body.get('versions', builds)}\n\n" if body.get("versions") else f"**Versions affected:** {builds} Saved outputs: `out/{cls}-<build>-<jdk>.stdout`.\n\n"
    for k in ("expected", "related", "ours"):
        s += body[k] + "\n\n"
    if extra_note:
        s += extra_note + "\n\n"
    fn = H / f"draft-{n}-{slug}.md"
    fn.write_text(s.rstrip("\n") + "\n")
    print("wrote", fn.name, "identical across six runs:", same)

exec(open(H / "draft_specs.py").read())
