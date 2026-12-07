"""make_tables_9223.py: before/after tables for the PR #9223 replies (#9094, #9076, #9048), built only from the saved
outputs out/correct/CLASS-ARM-jdkJDK-r1.txt (arms: before = 1addb51950, after = ad42f5f32e; JDK 25.0.4 with compact
object headers and 21.0.12). Each output is parsed into (statement number, statement, result) in program order. The
script first checks, per class and arm, that JDK 21 printed exactly what JDK 25 printed (statements and results), and
that the version line names the arm's build and the JDK; then prints, per issue, the filed repro's table (the statements
whose result changed, numbered as the repro runs them, plus the numbers of the unchanged ones) and the adjacent cases'
table (every statement with its result on both arms). A cell is the result line rendered short: an exception keeps its
class and first message line with package names dropped; a row set shows the single projected value, or the record
names (the @rid when a record has no name), or "no rows".
Run: python3 make_tables_9223.py > out/tables-9223.md
"""
import json
import os
import re
import sys

H = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(H, "out", "correct")
BUILD = {"before": "1addb519505253cbad99d1744d1abd23972928a8", "after": "ad42f5f32eeaf2d80fdd42524a027e226da35e49"}
JAVA = {25: "25.0.4", 21: "21.0.12"}


def parse(cls, arm, jdk):
    t = open(os.path.join(D, f"{cls}-{arm}-jdk{jdk}-r1.txt")).read()
    v = re.search(r"^version (\S+) build (\w+) java (\S+)$", t, re.M)
    assert v and v[2] == BUILD[arm] and v[3] == JAVA[jdk], (cls, arm, jdk, v and v.groups())
    pairs = re.findall(r"^(?:sql \| )?((?:SELECT|CREATE|INSERT)[^\n]*)\n {6}-> ([^\n]*)$", t, re.M)
    return [(i + 1, s.strip(), r.rstrip()) for i, (s, r) in enumerate(pairs)]


def short(r):
    m = re.match(r"^(\w+(?:Exception|Error))(?: <- \w+)?: (.*)$", r)
    if m:
        msg = m[2].replace("com.arcadedb.query.sql.parser.", "")
        msg = re.sub(r" \(com\.arcadedb.*$", "", msg)
        msg = re.sub(r" \(\w+ and \w+ are in unnamed module of loader 'app'\)$", "", msg)
        msg = re.sub(r' because "params\[\d\]" is null', "", msg)
        if m[1] == "NullPointerException":
            at = re.search(r" at (\S+)$", msg)
            return f"`NullPointerException` at `{at[1]}`" if at else f"`NullPointerException`"
        msg = re.sub(r" at \S+$", "", msg)
        return f"`{m[1]}: {msg}`"
    m = re.match(r"^OK (\{.*\})$", r)
    if m:
        val = json.loads(m[1])["r"]
        if isinstance(val, str) and len(val) > 40:
            val = val[:8] + "..." + val[-8:]
        return f"`{json.dumps(val)}`" if not isinstance(val, str) else f"`{val}`"
    m = re.match(r"^rows=(\d+) ?(.*)$", r)
    if m:
        n = int(m[1])
        if n == 0:
            return "no rows"
        objs = [json.loads(x) for x in re.findall(r"\{.*?\}(?= \{|\s*$)", m[2])] if m[2] else []
        if not objs:
            return f"{n} rows"
        keys = [k for k in objs[0] if not k.startswith("@")]
        if len(keys) == 1 and keys[0] != "name":
            vals = [o[keys[0]] for o in objs]
            return ", ".join(f"`{v}`" if isinstance(v, str) else f"`{json.dumps(v)}`" for v in vals)
        names = [o.get("name", o.get("@rid")) for o in objs]
        return f"{n} row{'s' if n > 1 else ''}: " + ", ".join(f"`{x}`" for x in names)
    return f"`{r}`"


def code(s):
    m = re.match(r"^(.*?)\s+params=\[(.*)\]$", s)
    tail = ""
    if m:
        s, tail = m[1], f" with `?` = {m[2]}"
    return (f"`` {s} ``" if "`" in s else f"`{s}`") + tail


def check_jdks(cls):
    for arm in ("before", "after"):
        a, b = parse(cls, arm, 25), parse(cls, arm, 21)
        assert a == b, f"{cls} {arm}: JDK 25 and JDK 21 differ"
    return True


def repro_table(cls, title):
    check_jdks(cls)
    B, A = parse(cls, "before", 25), parse(cls, "after", 25)
    assert [s for _, s, _ in B] == [s for _, s, _ in A]
    print(f"### {title}: {cls} (JDK 25 and JDK 21 identical on each arm)\n")
    print("| repro statement | `1addb51950` | `ad42f5f32e` |")
    print("|---|---|---|")
    same = []
    for (i, s, rb), (_, _, ra) in zip(B, A):
        if rb == ra:
            same.append(i)
            continue
        print(f"| {i} {code(s)} | {short(rb)} | {short(ra)} |")
    print(f"\nunchanged statements: {same}\n")


def adjacent_table(cls, title, skip=("CREATE", "INSERT")):
    check_jdks(cls)
    B, A = parse(cls, "before", 25), parse(cls, "after", 25)
    print(f"### {title}: {cls} (JDK 25 and JDK 21 identical on each arm)\n")
    print("| statement | `1addb51950` | `ad42f5f32e` |")
    print("|---|---|---|")
    for (i, s, rb), (_, _, ra) in zip(B, A):
        if s.startswith(skip):
            continue
        print(f"| {i} {code(s)} | {short(rb)} | {short(ra)} |")
    print()


repro_table("GeoPoints", "#9094 filed repro")
adjacent_table("GeoAdjacent", "#9094 adjacent")
repro_table("ContainsAllCondition", "#9076 filed repro")
adjacent_table("ContainsAdjacent", "#9076 adjacent")
repro_table("NullArgs", "#9048 filed repro")
adjacent_table("NullAdjacent", "#9048 adjacent")
