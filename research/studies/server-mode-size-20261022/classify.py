#!/usr/bin/env python3
"""classify.py WHEEL_JSON OUT.json [BUILD_WITHOUT_LOG]: final class per jar. Rules in order:
1 core: a core root, or reached by the static class closure from the core roots (analyze_wheel.py)
2 core (dependency tree): the artifact is on the Maven classpath of the no-server native variant (engine + integration and what they pull)
3 server-only: a server root, or reached only from the server roots
4 unattributed: no static reference from either side and not on the Maven classpath (annotation jars, SDK helpers)"""
import json, re, sys
d = json.load(open(sys.argv[1])); maven = set()
if len(sys.argv) > 3:
    try:
        for line in open(sys.argv[3], errors="replace"):
            if "Executing:" in line and "native-image" in line and " -cp " in line:
                cp = line.split(" -cp ", 1)[1].split(" ", 1)[0]
                maven = {re.sub(r"-\d.*$", "", p.rsplit("/", 1)[-1]).replace(".jar", "") for p in cp.split(":")}
                break
    except OSError: pass
out = {}
for r in d["rows"]:
    art = re.sub(r"-\d.*$", "", r["jar"]).replace(".jar", ""); art = re.sub(r"-shaded$", "", art)
    if r["core_root"] or r["core_reached_pct"] > 0: c, why = "core", "static closure from engine/integration/bridge"
    elif art in maven: c, why = "core", "Maven dependency of engine/integration (no-server classpath)"
    elif r["server_root"] or r["server_reached_pct"] > 0: c, why = "server-only", "server module" if r["server_root"] else "reached only from the server modules"
    else: c, why = "unattributed", "no static reference, not on the no-server Maven classpath"
    out[r["jar"]] = {"class": c, "why": why, "maven_core": art in maven}
json.dump(out, open(sys.argv[2], "w"), indent=1)
import collections; s = collections.Counter(v["class"] for v in out.values()); print(dict(s), "maven_classpath_known:", bool(maven))
