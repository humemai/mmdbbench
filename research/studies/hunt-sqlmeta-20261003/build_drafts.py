"""Assemble draft-N-*.md from drafts-src/*.md templates.
{{JAVA:Name}}      inlines repro/Name.java as a java code block (exactly the file that was run)
{{OUT:Name-lib-jdk}} inlines out/repro/Name-lib-jdk.txt (what the program printed) as a code block
{{CMD:Name}}       the command block
{{Q:Name-lib-jdk|text}} inline code `text`, after checking that text occurs in that output (whitespace collapsed)
{{R:Name-lib-jdk|clause|index|scan}} "`clause` (index `[..]`, scan `[..]`)", after checking the printed line for that clause
{{T:Name-lib-jdk|clause|I|C|S}} "`clause` (I `[..]`, C `[..]`, S `[..]`)", after checking the printed line of the three-type table
{{SAME:Name:lib}}  the sentence that JDK 21 printed the same lines as JDK 25 apart from the version line, after diffing the two files
{{FILE:path|text}} inline code `text`, after checking that text occurs in the file at path (relative to this directory)
"""
import pathlib
import re

H = pathlib.Path(__file__).parent
CMD = """```bash
# lib/ holds the engine jar built at the commit under test and its dependencies
javac -cp 'lib/*' -d cls {n}.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' {n} ./db
```"""


def out(name):
    lines = (H / "out" / "repro" / f"{name}.txt").read_text(encoding="utf-8").splitlines()
    return "\n".join(l for l in lines if not l.startswith("  [stderr]"))


def norm(s):
    return re.sub(r"\s+", " ", s)


def quote(name, text):
    assert norm(text) in norm(out(name)), f"{text!r} not in {name}"
    return f"`{text}`"


def result(name, clause, idx, scan):
    for line in out(name).splitlines():
        m = re.search(r"WHERE " + re.escape(clause) + r"(\s.*)?\s+index (\[[^\]]*\])\s+scan (\[[^\]]*\])\s*$", line)
        if m and m.group(2) == idx and m.group(3) == scan:
            return f"`{clause}` (index `{idx}`, scan `{scan}`)"
    raise AssertionError(f"no line for {clause!r} with index {idx} scan {scan} in {name}")


def three(name, clause, i, c, sv):
    for line in out(name).splitlines():
        m = re.search(r"WHERE " + re.escape(clause) + r"\s.*?I (\[[^\]]*\])\s+C (\[[^\]]*\])\s+S (\[[^\]]*\])\s*$", line)
        if m and (m.group(1), m.group(2), m.group(3)) == (i, c, sv):
            return f"`{clause}` (I `{i}`, C `{c}`, S `{sv}`)"
    raise AssertionError(f"no line for {clause!r} with {i} {c} {sv} in {name}")


def same(name, lib):
    a = out(f"{name}-{lib}-25").splitlines()[1:]
    b = out(f"{name}-{lib}-21").splitlines()[1:]
    assert a == b, f"JDK 25 and 21 differ for {name} {lib}"
    return "Temurin 21.0.12 printed the same lines apart from the Java version on the first line."


def filetext(path, text):
    assert norm(text) in norm((H / path).read_text(encoding="utf-8")), f"{text!r} not in {path}"
    return f"`{text}`"


for src in sorted((H / "drafts-src").glob("draft-*.md")):
    text = src.read_text(encoding="utf-8")
    text = re.sub(r"\{\{JAVA:(\w+)\}\}", lambda m: "```java\n" + (H / "repro" / f"{m.group(1)}.java").read_text(encoding="utf-8").rstrip("\n") + "\n```", text)
    text = re.sub(r"\{\{OUT:([\w-]+)\}\}", lambda m: "```\n" + out(m.group(1)) + "\n```", text)
    text = re.sub(r"\{\{CMD:(\w+)\}\}", lambda m: CMD.format(n=m.group(1)), text)
    text = re.sub(r"\{\{Q:([\w-]+)\|(.+?)\}\}", lambda m: quote(m.group(1), m.group(2)), text)
    text = re.sub(r"\{\{R:([\w-]+)\|(.+?)\|(\[.*?\])\|(\[.*?\])\}\}", lambda m: result(m.group(1), m.group(2), m.group(3), m.group(4)), text)
    text = re.sub(r"\{\{T:([\w-]+)\|(.+?)\|(\[.*?\])\|(\[.*?\])\|(\[.*?\])\}\}", lambda m: three(m.group(1), m.group(2), m.group(3), m.group(4), m.group(5)), text)
    text = re.sub(r"\{\{SAME:(\w+):(\w+)\}\}", lambda m: same(m.group(1), m.group(2)), text)
    text = re.sub(r"\{\{FILE:([^|]+)\|(.+?)\}\}", lambda m: filetext(m.group(1), m.group(2)), text)
    assert ", " not in text, f"em dash in {src.name}"
    assert "{{" not in text, f"unexpanded macro in {src.name}"
    (H / src.name).write_text(text, encoding="utf-8")
    print("wrote", src.name)
