#!/usr/bin/env python3
"""Fallback arm of the G1 probe: make the ArcadeDB native module build WITHOUT Truffle/JS (the polyglot API and graal-sdk stay).
Used only when build_inner.sh's truffle-precheck says the builder (graal 25.5.5-dev) cannot take truffle-api 25.0.2. Applied identically to both arms
(serial and G1), so the comparison stays fair. Adds Maven exclusions to every com.arcadedb dependency of native/pom.xml's own <dependencies>.
Usage: exclude_polyglot.py native/pom.xml (edits in place; the file is a throwaway copy from `git archive`)."""
import re, sys
p = sys.argv[1]; s = open(p).read()
EXC = [("org.graalvm.truffle", "*"), ("org.graalvm.js", "*"), ("org.graalvm.regex", "*"), ("org.graalvm.shadowed", "*"),
       ("org.graalvm.polyglot", "js"), ("org.graalvm.sdk", "jniutils"), ("org.graalvm.sdk", "nativebridge")]
block = "<exclusions>" + "".join(f"<exclusion><groupId>{g}</groupId><artifactId>{a}</artifactId></exclusion>" for g, a in EXC) + "</exclusions>"
start = s.index("</dependencyManagement>")
head, tail = s[:start], s[start:]
n = 0
def add(m):
    global n
    d = m.group(0)
    if "<groupId>com.arcadedb</groupId>" in d and "<exclusions>" not in d:
        n += 1
        return d.replace("</dependency>", block + "</dependency>")
    return d
# only the plain <dependencies> of the module: stop before <build>
b = tail.index("<build>")
mid = re.sub(r"<dependency>.*?</dependency>", add, tail[:b], flags=re.S)
# Truffle-only builder flags are unknown once Truffle is off the classpath (2026-10-25 09:42: "Unrecognized option
# '-H:-TruffleCheckBlockListMethods'"); drop every Truffle* -H flag from the build args, for both arms alike.
rest, dropped = re.subn(r"\s*<buildArg>-H:[+-]?Truffle[A-Za-z]*(=[^<]*)?</buildArg>", "", tail[b:])
open(p, "w").write(head + mid + rest)
print(f"exclude_polyglot: dropped {dropped} Truffle-only -H build arg(s)")
print(f"exclude_polyglot: {n} com.arcadedb dependencies in {p} now exclude truffle/js/regex/shadowed/polyglot:js")
if n < 5: sys.exit("exclude_polyglot: fewer than 5 dependencies patched, check native/pom.xml")
