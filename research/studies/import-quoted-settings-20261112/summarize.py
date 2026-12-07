#!/usr/bin/env python3
"""summarize.py smoke DIR | run RAW [--write FILE]   (2026-11-12, verification of ArcadeData/arcadedb#11367 on the merge commit of PR 11441)

Reads the .cases files of Probe.java (one per JVM: PROBE header, CASE lines, DONE line), nothing else. Every number and every answer in the
output is copied from those files.

smoke DIR: DIR/{fix-jdk25,pre-jdk25,fix-jdk21}.cases are complete (PROBE first, DONE ran=2 planned>=2, exactly two CASE lines). No verdict.
run RAW:   evaluates the pass rule of README.md, decided before any run:
  R0  (harness control, precondition) on the parent (pre), in every JVM of both JDKs, `IMPORT parallel quoted=true` is refused with a reason that
      names `parallel` in back-ticks (the bug is seen by this harness). Otherwise HARNESS-FAIL: the verdict would not be attributable.
  R1  on the merge commit (fix), in every JVM of both JDKs, `IMPORT parallel quoted=true` and `IMPORT-ISSUE parallel quoted=true` answer ok and
      leave what the same import without the setting leaves (same count and names); the PR-form import has count=3 and names=Ann|Bob|Cid.
  R1b on the merge commit, `IMPORT parallel:non-number quoted=true` is refused with the number parser's reason ("For input string"), as is
      `IMPORT commitEvery:non-number quoted=false`: the quoted name reaches the setting's own parser, so it is applied and not only accepted.
  PASS = R0, R1 and R1b hold. FAIL = R0 holds and R1 or R1b does not. HARNESS-FAIL = a run is missing or incomplete, the case sets differ between
  runs, or R0 does not hold.
  Every other statement (EXPORT, BACKUP, REBUILD TYPE, REBUILD INDEX) is listed as ok or error, quoted against unquoted, with no pass or fail.
Exit: 0 when the evaluation is complete (PASS or FAIL), 2 on HARNESS-FAIL or an incomplete smoke.
Extension of 2026-11-12 (ADDENDUM-20261112.md; the modes above are unchanged): ExportProbe.java writes CASE and FILE lines.
  smoke2 DIR:  DIR/{fix-jdk25,pre-jdk21}.cases are complete (one CASE, one FILE with a before and an after state). No verdict.
  export RAW [--write FILE]: for a second EXPORT DATABASE to an existing file, one sentence per setting (honoured / not honoured / refused)
      by the labelling rule written in the addendum before the run (classify()), the controls, a table of labels per arm. Exit 0 when complete and
      the controls hold (overwrite = true rewrites the file; a new path is exported), 2 otherwise."""
import collections
import glob
import os
import re
import sys

CASE = re.compile(r"^CASE (\S+) (\S+) quoted=(true|false) RESULT (.*)$")
FILE = re.compile(r"^(fix|pre)-jdk(25|21)-jvm(\d+)\.cases$")
ARMS = ("pre", "fix")
JDKS = ("25", "21")


def parse(path):
    """-> dict(header, cases {(statement, setting, quoted): (result, effect)}, done (planned, ran) or None, bad [lines], teardown [lines])"""
    r = {"header": None, "cases": collections.OrderedDict(), "done": None, "bad": [], "teardown": [], "first_is_probe": False, "files": {}}
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    for i, line in enumerate(lines):
        if line.startswith("PROBE "):
            r["header"] = line
            r["first_is_probe"] = i == 0
        elif line.startswith("CASE "):
            m = CASE.match(line)
            if not m:
                r["bad"].append(line)
                continue
            stmt, setting, quoted, rest = m.group(1), m.group(2), m.group(3) == "true", m.group(4)
            if rest == "ok" or rest.startswith("ok EFFECT "):
                result, effect = "ok", rest[len("ok EFFECT "):] if rest != "ok" else ""
            elif rest.startswith("error:"):
                result, effect = rest, ""
            else:
                r["bad"].append(line)
                continue
            key = (stmt, setting, quoted)
            if key in r["cases"]:
                r["bad"].append("duplicate " + line)
            r["cases"][key] = (result, effect)
        elif line.startswith("DONE "):
            m = re.match(r"^DONE planned=(\d+) ran=(\d+)$", line)
            r["done"] = (int(m.group(1)), int(m.group(2))) if m else None
            if not m:
                r["bad"].append(line)
        elif line.startswith("FILE "):
            fm = FILE_LINE.match(line)
            if fm:
                r["files"][(fm.group(1), fm.group(2), fm.group(3) == "true")] = (fm.group(4), fm.group(5))
            else:
                r["bad"].append(line)
        elif line.startswith("TEARDOWN "):
            r["teardown"].append(line)
        else:
            r["bad"].append(line)
    return r


def smoke(d):
    ok = True
    for name in ("fix-jdk25", "pre-jdk25", "fix-jdk21"):
        p = os.path.join(d, name + ".cases")
        if not os.path.exists(p):
            print("smoke: %s missing" % p)
            ok = False
            continue
        r = parse(p)
        problems = []
        if not r["first_is_probe"] or r["header"] is None:
            problems.append("no PROBE header as the first line")
        elif "engine=" not in r["header"]:
            problems.append("PROBE header names no engine")
        if r["done"] is None or r["done"][1] != 2 or r["done"][0] < 2:
            problems.append("DONE line is %r, need ran=2" % (r["done"],))
        if len(r["cases"]) != 2:
            problems.append("%d CASE lines, need 2" % len(r["cases"]))
        if r["bad"]:
            problems.append("unparsable lines: %r" % r["bad"][:3])
        if r["teardown"]:
            problems.append("teardown errors: %r" % r["teardown"][:2])
        print("smoke %s: %s" % (name, r["header"]))
        for (stmt, setting, quoted), (result, effect) in r["cases"].items():
            print("   CASE %s %s quoted=%s RESULT %s%s" % (stmt, setting, str(quoted).lower(), result, " EFFECT " + effect if effect else ""))
        if problems:
            ok = False
            print("smoke %s: PROBLEMS: %s" % (name, "; ".join(problems)))
    print("smoke complete" if ok else "smoke INCOMPLETE")
    return 0 if ok else 2


def code(s):
    s = s.replace("|", "\\|")
    return "`` %s ``" % s if "`" in s else "`%s`" % s


def short(s, n=110):
    return s if len(s) <= n else s[: n - 3] + "..."


def evaluate(raw):
    out = []
    P = out.append
    runs = {}  # (arm, jdk) -> {jvm: parsed}
    for path in sorted(glob.glob(os.path.join(raw, "*.cases"))):
        m = FILE.match(os.path.basename(path))
        if not m:
            continue
        runs.setdefault((m.group(1), m.group(2)), {})[int(m.group(3))] = parse(path)
    harness = []
    jvms = 0
    envp = os.path.join(raw, "env.txt")
    if os.path.exists(envp):
        m = re.search(r"JVMS: (\d+)", open(envp, encoding="utf-8").read())
        jvms = int(m.group(1)) if m else 0
    if not jvms:
        jvms = max([max(v) for v in runs.values()] + [0])
    for arm in ARMS:
        for jdk in JDKS:
            have = runs.get((arm, jdk), {})
            for k in range(1, jvms + 1):
                if k not in have:
                    harness.append("run %s jdk%s jvm%d missing" % (arm, jdk, k))
    all_runs = [(a, j, k, r) for (a, j), v in sorted(runs.items()) for k, r in sorted(v.items())]
    keysets = {}
    for arm, jdk, k, r in all_runs:
        tag = "%s jdk%s jvm%d" % (arm, jdk, k)
        if not r["first_is_probe"] or r["done"] is None or r["done"][0] == 0 or r["done"][1] != r["done"][0] or len(r["cases"]) != r["done"][1]:
            harness.append("%s incomplete: DONE %r, %d CASE lines" % (tag, r["done"], len(r["cases"])))
        if r["bad"]:
            harness.append("%s has unparsable lines: %r" % (tag, r["bad"][:2]))
        if r["teardown"]:
            harness.append("%s teardown errors: %r" % (tag, r["teardown"][:2]))
        keysets[tag] = frozenset(r["cases"])
    if len(set(keysets.values())) > 1:
        harness.append("the case sets differ between runs")
    if not all_runs:
        harness.append("no .cases files in %s" % raw)

    def results(arm, key):
        """{(jdk, jvm): (result, effect)} for one arm and case key"""
        return {(jdk, k): r["cases"].get(key) for a, jdk, k, r in all_runs if a == arm}

    def distinct(arm, key):
        return collections.Counter(v for v in results(arm, key).values() if v is not None)

    # ---- the pass rule --------------------------------------------------------------------------------------------
    k_par = ("IMPORT", "parallel", True)
    r0 = bool(runs.get(("pre", "25"))) and all(
        v is not None and v[0].startswith("error:") and "`parallel`" in v[0] for v in results("pre", k_par).values())
    r0 = r0 and bool(results("pre", k_par))
    r1_detail = []
    r1 = bool(results("fix", k_par))
    for tag, want_count in (("IMPORT", True), ("IMPORT-ISSUE", False)):
        for (jdk, k), v in sorted(results("fix", (tag, "parallel", True)).items()):
            ref = runs[("fix", jdk)][k]["cases"].get((tag, "(none)", False))
            good = v is not None and v[0] == "ok" and ref is not None and ref[0] == "ok" and v[1] == ref[1]
            if want_count:
                good = good and v[1].startswith("count=3 names=Ann|Bob|Cid")
            if not good:
                r1 = False
                r1_detail.append("%s jdk%s jvm%d: quoted parallel %r, reference without the setting %r" % (tag, jdk, k, v, ref))
    r1b = bool(results("fix", ("IMPORT", "parallel:non-number", True)))
    for (jdk, k), v in sorted(results("fix", ("IMPORT", "parallel:non-number", True)).items()):
        ref = runs[("fix", jdk)][k]["cases"].get(("IMPORT", "commitEvery:non-number", False))
        if not (v and v[0].startswith("error:") and "For input string" in v[0] and ref and "For input string" in ref[0]):
            r1b = False
    if harness:
        verdict = "HARNESS-FAIL"
    elif not r0:
        verdict = "HARNESS-FAIL"
        harness.append("R0 does not hold: the parent does not refuse the quoted parallel with a reason naming `parallel`, so this harness does not see the bug")
    elif r1 and r1b:
        verdict = "PASS"
    else:
        verdict = "FAIL"

    # ---- report ---------------------------------------------------------------------------------------------------
    P("# Verification of ArcadeData/arcadedb#11367 (quoted setting names), RESULTS")
    P("")
    P("Generated by `summarize.py run` from the `.cases` files of `%s` (the answers below are copied from them, not typed)." % os.path.basename(raw.rstrip("/")))
    P("")
    P("**Verdict: %s**" % verdict)
    P("")
    for h in harness:
        P("- HARNESS: " + h)
    P("- R0 (control: the parent refuses the quoted `parallel` naming it, every JVM, both JDKs): %s" % ("holds" if r0 else "DOES NOT HOLD"))
    P("- R1 (merge commit: quoted `parallel` accepted and behaves like the import without it, both forms, every JVM, both JDKs): %s" % ("holds" if r1 else "DOES NOT HOLD"))
    for d in r1_detail[:6]:
        P("  - " + d)
    P("- R1b (merge commit: the quoted `parallel` reaches the number parser): %s" % ("holds" if r1b else "DOES NOT HOLD"))
    P("")
    P("JVMs per arm and JDK: %d (arms alternate). Identity of each arm (first PROBE line of its first JVM):" % jvms)
    P("")
    for arm in ARMS:
        for jdk in JDKS:
            first = runs.get((arm, jdk), {})
            if first:
                P("- %s jdk%s: %s" % (arm, jdk, code(first[min(first)]["header"] or "no PROBE line")))
    if os.path.exists(envp):
        P("")
        P("From `env.txt`:")
        P("")
        for line in open(envp, encoding="utf-8").read().split("\n"):
            if line.startswith("arm ") and ("commit" in line or "buildNumber" in line):
                P("- " + code(short(line, 200)))

    def cell(arm, key):
        c = distinct(arm, key)
        if not c:
            return "n/a"
        if len(c) == 1:
            (result, effect), = c.keys()
            text = result if result != "ok" else "ok" + (" (%s)" % effect if effect else "")
            return code(short(text))
        per = []
        for (jdk, k), v in sorted(results(arm, key).items()):
            per.append("jdk%s jvm%d: %s" % (jdk, k, short(v[0] if v else "missing", 60)))
        return "VARIES: " + "; ".join(per)

    keys = list(all_runs[0][3]["cases"]) if all_runs else []
    pairs = []
    seen = set()
    for stmt, setting, quoted in keys:
        if (stmt, setting) not in seen:
            seen.add((stmt, setting))
            pairs.append((stmt, setting))
    for title, wanted in (("IMPORT DATABASE", lambda s: s.startswith("IMPORT")),
                          ("EXPORT, BACKUP, REBUILD TYPE, REBUILD INDEX (reported, not judged)", lambda s: not s.startswith("IMPORT"))):
        P("")
        P("## " + title)
        P("")
        P("| statement | setting | parent unquoted | parent quoted | merge unquoted | merge quoted | merge: quoted = unquoted |")
        P("|---|---|---|---|---|---|---|")
        for stmt, setting in pairs:
            if not wanted(stmt):
                continue
            cu, cq = cell("fix", (stmt, setting, False)), cell("fix", (stmt, setting, True))
            same = "n/a" if "n/a" in (cu, cq) else ("same" if cu == cq else "differs")
            P("| %s | %s | %s | %s | %s | %s | %s |" % (stmt, code(setting), cell("pre", (stmt, setting, False)), cell("pre", (stmt, setting, True)), cu, cq, same))
    P("")
    P("Cells are the answer of the statement (`ok` with what it did, or `error:` with the engine's message, cut at 110 characters in this table); a cell is")
    P("`VARIES` when JVMs or JDKs of one arm disagree. `n/a`: the setting is not in the case set of that quoting.")
    text = "\n".join(out) + "\n"
    return verdict, text


# ---- the export extension (ADDENDUM-20261112.md): ExportProbe.java, modes smoke2 and export -----------------------------------------------------

FILE_LINE = re.compile(r"^FILE (\S+) (\S+) quoted=(true|false) before=(\S+) after=(\S+)$")
BEFORE_NAMES = ["Ann", "Bob", "Cid"]
AFTER_NAMES = ["Ann", "Bob", "Cid", "Dee"]


def file_state(token):
    """absent | n/a | unreadable:X | SIZE/SHA256/NAMES -> dict(kind, raw, and for a file: size, sha, names (list, None when unreadable))"""
    if token in ("absent", "n/a") or token.startswith("unreadable:"):
        return {"kind": token.split(":")[0], "raw": token}
    parts = token.split("/")
    if len(parts) != 3 or not parts[0].isdigit() or not re.fullmatch(r"[0-9a-f]{64}", parts[1]):
        return {"kind": "bad", "raw": token}
    names = None if parts[2].startswith("unreadable:") else ([] if parts[2] == "none" else parts[2].split("|"))
    return {"kind": "file", "raw": token, "size": int(parts[0]), "sha": parts[1], "names": names}


def classify(variant, answer, before, after):
    """The labelling rule of ADDENDUM-20261112.md, written before any run. -> (label, explanation).
    Existing file (first export: Ann, Bob, Cid; Dee inserted; second export under test). identical = same size and sha256 before and after;
    rewritten = not identical and the file now holds Ann, Bob, Cid and Dee.
      overwrite=true:  honoured = rewritten; not honoured = identical and answered ok; refused = identical and answered error.
      every other variant (no-with, overwrite=false, o=false; the value false must not overwrite):
                       honoured = identical and answered ok; refused = identical and answered error; not honoured = rewritten.
      anything else (the first file is not the expected one, the file is missing or unreadable, changed but not into the expected content) = inconclusive.
    New path (new-path:*): honoured = answered ok and the file now holds Ann, Bob, Cid; refused = answered error and no file; else inconclusive."""
    refused = answer.startswith("error:")
    b, a = file_state(before), file_state(after)
    ans = ("was refused (%s)" % short(answer[len("error:"):], 90)) if refused else "answered `ok`"
    if variant.startswith("new-path:"):
        if b["kind"] != "absent":
            return "inconclusive", "the path already existed before the export (%s)" % before
        if not refused and a["kind"] == "file" and a["names"] == BEFORE_NAMES:
            return "honoured", "the export to a new path %s and created the file with 3 documents (%s)" % (ans, "|".join(a["names"]))
        if refused and a["kind"] == "absent":
            return "refused", "the export to a new path was %s and no file exists" % ans
        return "inconclusive", "the export to a new path %s, file after: %s" % (ans, a["raw"])
    if b["kind"] != "file" or b["names"] != BEFORE_NAMES:
        return "inconclusive", "the first file is not the expected 3-document file (%s)" % b["raw"]
    if a["kind"] != "file" or a["names"] is None:
        return "inconclusive", "the file after the second export is %s" % a["raw"]
    identical = a["sha"] == b["sha"] and a["size"] == b["size"]
    rewritten = (not identical) and a["names"] == AFTER_NAMES
    if variant == "overwrite=true":
        if rewritten:
            return "honoured", "the second export %s and rewrote the file: 3 documents before (%s), 4 after (%s)" % (ans, "|".join(b["names"]), "|".join(a["names"]))
        if identical:
            return ("refused" if refused else "not honoured"), "the second export %s and the file is byte for byte unchanged" % ans
    else:
        if rewritten:
            return "not honoured", "the second export %s and rewrote the file: 3 documents before (%s), 4 after (%s)" % (ans, "|".join(b["names"]), "|".join(a["names"]))
        if identical:
            return ("refused" if refused else "honoured"), "the second export %s and the file is byte for byte unchanged" % ans
    return "inconclusive", "the second export %s and the file changed in an unexpected way (before %s, after %s)" % (ans, "|".join(b["names"]), "|".join(a["names"]))


def clause_text(variant, quoted):
    if variant == "no-with":
        return "no `WITH` clause (the baseline)"
    name = {"overwrite=true": ("overwrite", "true"), "overwrite=false": ("overwrite", "false"), "o=false": ("o", "false"),
            "new-path:overwrite=false": ("overwrite", "false")}[variant]
    s = ("`%s` = %s" if quoted else "%s = %s") % name
    return code(s) + (" on a path that does not exist yet (control)" if variant.startswith("new-path:") else "")


def smoke2(d):
    ok = True
    for name in ("fix-jdk25", "pre-jdk21"):
        p = os.path.join(d, name + ".cases")
        if not os.path.exists(p):
            print("smoke2: %s missing" % p)
            ok = False
            continue
        r = parse(p)
        problems = []
        if not r["first_is_probe"] or r["header"] is None or "engine=" not in r["header"]:
            problems.append("no PROBE header with an engine as the first line")
        if r["done"] is None or r["done"][1] != 1:
            problems.append("DONE line is %r, need ran=1" % (r["done"],))
        if len(r["cases"]) != 1:
            problems.append("%d CASE lines, need 1" % len(r["cases"]))
        if len(r["files"]) != 1 or set(r["files"]) != set(r["cases"]):
            problems.append("FILE lines %r do not match the CASE lines" % sorted(r["files"]))
        for key, (bef, aft) in r["files"].items():
            if "n/a" in (bef, aft) or "bad" in (file_state(bef)["kind"], file_state(aft)["kind"]):
                problems.append("file state %r %r" % (bef, aft))
            fb = file_state(bef)
            if fb["kind"] != "file" or fb["names"] != BEFORE_NAMES:
                problems.append("the first file does not read as the 3-document file Ann|Bob|Cid: %r" % bef)
        if r["bad"]:
            problems.append("unparsable lines: %r" % r["bad"][:3])
        if r["teardown"]:
            problems.append("teardown errors: %r" % r["teardown"][:2])
        print("smoke2 %s: %s" % (name, r["header"]))
        for key, (result, effect) in r["cases"].items():
            print("   CASE %s %s quoted=%s RESULT %s%s" % (key[0], key[1], str(key[2]).lower(), result, " EFFECT " + effect if effect else ""))
            if key in r["files"]:
                print("   FILE before=%s after=%s" % r["files"][key])
        if problems:
            ok = False
            print("smoke2 %s: PROBLEMS: %s" % (name, "; ".join(problems)))
    print("smoke2 complete" if ok else "smoke2 INCOMPLETE")
    return 0 if ok else 2


def export_report(raw):
    out = []
    P = out.append
    runs = {}
    for path in sorted(glob.glob(os.path.join(raw, "*.cases"))):
        m = FILE.match(os.path.basename(path))
        if m:
            runs.setdefault((m.group(1), m.group(2)), {})[int(m.group(3))] = parse(path)
    harness = []
    jvms = 0
    envp = os.path.join(raw, "env.txt")
    if os.path.exists(envp):
        m = re.search(r"JVMS: (\d+)", open(envp, encoding="utf-8").read())
        jvms = int(m.group(1)) if m else 0
    if not jvms:
        jvms = max([max(v) for v in runs.values()] + [0])
    for arm in ARMS:
        for jdk in JDKS:
            for k in range(1, jvms + 1):
                if k not in runs.get((arm, jdk), {}):
                    harness.append("run %s jdk%s jvm%d missing" % (arm, jdk, k))
    all_runs = [(a, j, k, r) for (a, j), v in sorted(runs.items()) for k, r in sorted(v.items())]
    keysets = set()
    for arm, jdk, k, r in all_runs:
        tag = "%s jdk%s jvm%d" % (arm, jdk, k)
        if not r["first_is_probe"] or r["done"] is None or r["done"][0] == 0 or r["done"][1] != r["done"][0] or len(r["cases"]) != r["done"][1]:
            harness.append("%s incomplete: DONE %r, %d CASE lines" % (tag, r["done"], len(r["cases"])))
        if set(r["files"]) != set(r["cases"]):
            harness.append("%s: FILE lines and CASE lines differ" % tag)
        if r["bad"]:
            harness.append("%s has unparsable lines: %r" % (tag, r["bad"][:2]))
        if r["teardown"]:
            harness.append("%s teardown errors: %r" % (tag, r["teardown"][:2]))
        keysets.add(frozenset(r["cases"]))
    if len(keysets) > 1:
        harness.append("the case sets differ between runs")
    if not all_runs:
        harness.append("no .cases files in %s" % raw)

    keys = list(all_runs[0][3]["cases"]) if all_runs else []
    verdicts = collections.OrderedDict()  # (variant, quoted) -> {(arm, jdk, jvm): (label, explanation)}
    for key in keys:
        stmt, variant, quoted = key
        per = {}
        for arm, jdk, k, r in all_runs:
            if key in r["cases"] and key in r["files"]:
                result, effect = r["cases"][key]
                answer = "ok" if result == "ok" else result
                bef, aft = r["files"][key]
                per[(arm, jdk, k)] = classify(variant, answer, bef, aft) + ((effect,) if effect else ("",))
        verdicts[(variant, quoted)] = per

    def labels(variant, quoted):
        return collections.Counter(v[0] for v in verdicts.get((variant, quoted), {}).values())

    controls = []
    for variant, quoted in (("overwrite=true", False), ("overwrite=true", True), ("new-path:overwrite=false", False), ("new-path:overwrite=false", True)):
        c = labels(variant, quoted)
        good = bool(c) and set(c) == {"honoured"}
        controls.append((variant, quoted, good, c))
    controls_ok = all(g for _, _, g, _ in controls)
    status = "INCOMPLETE" if harness else ("CONTROLS HOLD" if controls_ok else "CONTROL FAILED")

    P("# Export extension of the verification of ArcadeData/arcadedb#11367, RESULTS-export")
    P("")
    P("Generated by `summarize.py export` from the `.cases` files of `%s` (ExportProbe.java; the labelling rule is in ADDENDUM-20261112.md, written before the run)." % os.path.basename(raw.rstrip("/")))
    P("")
    P("**Status: %s**" % status)
    P("")
    for h in harness:
        P("- HARNESS: " + h)
    for variant, quoted, good, c in controls:
        P("- control %s: %s (%s)" % (clause_text(variant, quoted), "holds" if good else "DOES NOT HOLD", ", ".join("%s x%d" % kv for kv in sorted(c.items())) or "no data"))
    P("")
    P("JVMs per arm and JDK: %d. Identity (first PROBE line per arm and JDK):" % jvms)
    P("")
    for arm in ARMS:
        for jdk in JDKS:
            first = runs.get((arm, jdk), {})
            if first:
                P("- %s jdk%s: %s" % (arm, jdk, code(first[min(first)]["header"] or "no PROBE line")))
    P("")
    P("## A second export to an existing file, per setting")
    P("")
    for (variant, quoted), per in verdicts.items():
        if variant.startswith("new-path:"):
            continue
        c = labels(variant, quoted)
        if len(c) == 1 and per:
            label = next(iter(c))
            first = per[min(per)]
            P("- %s on an existing file: **%s**: %s. Same label on both commits, both JDKs, all %d JVMs of each." % (clause_text(variant, quoted), label.upper(), first[1], jvms))
        elif per:
            P("- %s on an existing file: **VARIES**: %s" % (clause_text(variant, quoted), "; ".join("%s jdk%s jvm%d: %s" % (a, j, k, v[0]) for (a, j, k), v in sorted(per.items()))))
    P("")
    P("## Control: a path that does not exist yet")
    P("")
    for (variant, quoted), per in verdicts.items():
        if not variant.startswith("new-path:"):
            continue
        c = labels(variant, quoted)
        if len(c) == 1 and per:
            label = next(iter(c))
            first = per[min(per)]
            P("- %s: **%s**: %s." % (clause_text(variant, quoted), label.upper(), first[1]))
        elif per:
            P("- %s: **VARIES**: %s" % (clause_text(variant, quoted), "; ".join("%s jdk%s jvm%d: %s" % (a, j, k, v[0]) for (a, j, k), v in sorted(per.items()))))
    P("")
    P("## Labels per arm")
    P("")
    P("| setting | quoted | parent | merge |")
    P("|---|---|---|---|")
    for (variant, quoted), per in verdicts.items():
        def lab(arm):
            c = collections.Counter(v[0] for (a, _, _), v in per.items() if a == arm)
            return ", ".join("%s x%d" % kv for kv in sorted(c.items())) if c else "n/a"
        P("| %s | %s | %s | %s |" % (code(variant), "yes" if quoted else "no", lab("pre"), lab("fix")))
    text = "\n".join(out) + "\n"
    return status, text


def main(argv):
    if len(argv) >= 3 and argv[1] == "smoke":
        return smoke(argv[2])
    if len(argv) >= 3 and argv[1] == "run":
        write = None
        if "--write" in argv:
            write = argv[argv.index("--write") + 1]
        verdict, text = evaluate(argv[2])
        sys.stdout.write(text)
        if write:
            tmp = write + ".new"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(text)
            os.replace(tmp, write)
        return 0 if verdict in ("PASS", "FAIL") else 2
    if len(argv) >= 3 and argv[1] == "smoke2":
        return smoke2(argv[2])
    if len(argv) >= 3 and argv[1] == "export":
        write = None
        if "--write" in argv:
            write = argv[argv.index("--write") + 1]
        status, text = export_report(argv[2])
        sys.stdout.write(text)
        if write:
            tmp = write + ".new"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(text)
            os.replace(tmp, write)
        return 0 if status == "CONTROLS HOLD" else 2
    sys.stderr.write(__doc__.split("\n")[0] + "\n")
    return 64


if __name__ == "__main__":
    sys.exit(main(sys.argv))
