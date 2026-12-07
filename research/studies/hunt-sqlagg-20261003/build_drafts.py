"""Assemble draft-N-*.md from drafts-src/*.md templates: {{JAVA:Name}} inlines repro/Name.java, {{OUT:Name-lib-jdk}} inlines the
program's stdout from repro/out (stderr lines dropped), {{CMD:Name}} the command block."""
import pathlib
import re
import sys

H = pathlib.Path(__file__).parent
CMD = """```bash
javac -cp 'lib/*' -d cls {n}.java
java -Xmx8g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' {n} /tmp/{n}-db
```"""


def out(name):
    lines = (H / "repro" / "out" / f"{name}.txt").read_text(encoding="utf-8").splitlines()
    return "\n".join(l for l in lines if not l.startswith("  [stderr]"))


for src in sorted((H / "drafts-src").glob("draft-*.md")):
    text = src.read_text(encoding="utf-8")
    text = re.sub(r"\{\{JAVA:(\w+)\}\}", lambda m: "```java\n" + (H / "repro" / f"{m.group(1)}.java").read_text(encoding="utf-8").rstrip("\n") + "\n```", text)
    text = re.sub(r"\{\{OUT:([\w-]+)\}\}", lambda m: "```\n" + out(m.group(1)) + "\n```", text)
    text = re.sub(r"\{\{CMD:(\w+)\}\}", lambda m: CMD.format(n=m.group(1)), text)
    assert ", " not in text, f"em dash in {src.name}"
    (H / src.name).write_text(text, encoding="utf-8")
    print("wrote", src.name)
