#!/usr/bin/env python3
"""summarize.py smoke DIR | run RAW [--write FILE] | rules   (2026-11-12, pre-verification of ArcadeData/arcadedb PR 11524, fixes #11523)

Reads the .cases files of ExportProbe.java (one per JVM: PROBE header, per case a STATE and a CASE line, DONE line), nothing else. Every answer in the
output is copied from those files. The rule (RULES below, printed by `summarize.py rules` and pasted in README.md before any run) is applied by this
script, never by eye.

smoke DIR: DIR/{head-jdk25,base-jdk25,head-jdk21}.cases are complete (PROBE first, DONE ran=2, a CASE and a STATE line per case), and the first file of
           E02 reads as the seven names of the fixture. No verdict.
run RAW:   evaluates the pass rule on the head arm and the controls on the base arm:
  S  the claims of the PR (cases E01 to E14 and N01 to N12): every case passes in every JVM of the head, on both JDKs.
  C  compatibility of the Java API as the Python bindings call it (cases A01 to A06): every case passes in every JVM of the head, on both JDKs.
  Controls on the base (the parent of the PR), in every JVM: E01 refused and the file unchanged, E02 rewrites, E04 (`overwrite = false`) REWRITES (the
  original defect of #11523 is seen by this harness), N01, N07, N09 and A03 export. Otherwise HARNESS-FAIL: the verdict would not be attributable.
  Verdict: HARNESS-FAIL (a run is missing or incomplete, the case sets differ, a control failed) | S-FAIL | S-PASS-C-FAIL | S-PASS-C-PASS.
Exit: 0 when the evaluation is complete (any verdict but HARNESS-FAIL), 2 on HARNESS-FAIL or an incomplete smoke."""
import collections
import glob
import os
import re
import sys

ALL7 = "Ann|Bob|Cid|Xia|Yan|Vic|Wes"          # the fixture, as the first export holds it
ALL8 = "Ann|Bob|Cid|Dee|Xia|Yan|Vic|Wes"      # after Dee is inserted and the file is rewritten
DOC3 = "Ann|Bob|Cid"
NOOTHER = "Ann|Bob|Cid|Vic|Wes"

# (id, group, WITH clause as written, kind, argument, substrings the refusal must carry, the rule in words)
RULES = [
    ("E01-no-with", "S", "(no WITH clause)", "refused_kept", None, [], "refused; the file is byte for byte unchanged"),
    ("E02-ow-true", "S", "overwrite = true", "rewritten", None, [], "ok; the file is rewritten (it now holds Dee)"),
    ("E03-ow-true-backtick", "S", "`overwrite` = true", "rewritten", None, [], "ok; the file is rewritten"),
    ("E04-ow-false", "S", "overwrite = false", "kept", None, [], "refused or ok, and the file is byte for byte unchanged"),
    ("E05-ow-false-backtick", "S", "`overwrite` = false", "kept", None, [], "refused or ok, and the file is byte for byte unchanged"),
    ("E06-ow-false-quoted", "S", "overwrite = 'false'", "kept", None, [], "refused or ok, and the file is byte for byte unchanged"),
    ("E07-ow-false-upper", "S", "overwrite = FALSE", "kept", None, [], "refused or ok, and the file is byte for byte unchanged"),
    ("E08-ow-yes", "S", "overwrite = 'yes'", "refused_kept", None, ["overwrite"], "refused (the message names overwrite); the file is unchanged"),
    ("E09-ow-1", "S", "overwrite = 1", "refused_kept", None, ["overwrite"], "refused (the message names overwrite); the file is unchanged"),
    ("E10-ow-flase", "S", "overwrite = 'flase'", "refused_kept", None, ["overwrite"], "refused (the message names overwrite); the file is unchanged"),
    ("E11-o-false", "S", "o = false", "refused_kept", None, ["Unknown export setting 'o'"], "refused as unknown ('o'); the file is unchanged"),
    ("E12-bogus", "S", "bogusSetting = 1", "refused_kept", None, ["Unknown export setting 'bogusSetting'"], "refused as unknown; the file is unchanged"),
    ("E13-typo-overwite", "S", "overwite = true", "refused_kept", None, ["Unknown export setting 'overwite'", "Did you mean 'overwrite'?"],
     "refused with a did-you-mean naming overwrite; the file is unchanged"),
    ("E14-typo-exludeTypes", "S", "exludeTypes = 'Other'", "refused_kept", None, ["Unknown export setting 'exludeTypes'", "Did you mean 'excludeTypes'?"],
     "refused with a did-you-mean naming excludeTypes; the file is unchanged"),
    ("N01-ow-false-new", "S", "overwrite = false (path does not exist yet)", "ok_names", ALL7, [], "ok; the file is written with all seven names"),
    ("N02-format-jsonl", "S", "format = 'jsonl'", "ok_names", ALL7, [], "ok; all seven names"),
    ("N03-includeTypes", "S", "includeTypes = 'Doc'", "ok_names", DOC3, [], "ok; only Ann, Bob, Cid"),
    ("N04-excludeTypes", "S", "excludeTypes = 'Other'", "ok_names", NOOTHER, [], "ok; Ann, Bob, Cid, Vic, Wes (not Xia, Yan)"),
    ("N05-includeRecords", "S", "includeRecords = '<rid of Ann>'", "ok_names", "Ann", [], "ok; only Ann"),
    ("N06-graphml-includeTypes", "S", "format = 'graphml', includeTypes = 'Doc'", "refused_absent", None, ["includeTypes"], "refused (the message names includeTypes); no file"),
    ("N07-graphml-control", "S", "format = 'graphml'", "ok_exists", None, [], "ok; a file is written (control for N06)"),
    ("N08-graphson-includeTypes", "S", "format = 'graphson', includeTypes = 'Doc'", "refused_absent", None, ["includeTypes"], "refused (the message names includeTypes); no file"),
    ("N09-graphson-control", "S", "format = 'graphson'", "ok_exists", None, [], "ok; a file is written (control for N08)"),
    ("N10-file-in-with", "S", "file = 'elsewhere-N.jsonl.tgz'", "refused_absent", None, ["Unknown export setting 'file'"], "refused as unknown; no file at the target, nothing written elsewhere"),
    ("N11-f-in-with", "S", "f = 'elsewhere-N.jsonl.tgz'", "refused_absent", None, ["Unknown export setting 'f'"], "refused as unknown; no file at the target, nothing written elsewhere"),
    ("N12-d-in-with", "S", "d = 'elsewhere-N.jsonl.tgz'", "refused_absent", None, ["Unknown export setting 'd'"], "refused as unknown; no file at the target, nothing written elsewhere"),
    ("A01-bindings-verbose", "C", "API: setFormat, setOverwrite(false), setSettings{verboseLevel=1} (the default call of export_database)", "ok_names", ALL7, [],
     "ok; the file is written with all seven names"),
    ("A02-bindings-include-verbose", "C", "API: as A01 plus includeTypes='Doc' (export_database(include_types=...))", "ok_names", DOC3, [], "ok; only Ann, Bob, Cid"),
    ("A03-api-no-settings", "C", "API: setFormat, setOverwrite(false), no setSettings", "ok_names", ALL7, [], "ok; all seven names"),
    ("A04-api-include-only", "C", "API: setSettings{includeTypes='Doc'}", "ok_names", DOC3, [], "ok; only Ann, Bob, Cid"),
    ("A05-api-overwrite-true-existing", "C", "API: second export, setOverwrite(true)", "rewritten", None, [], "ok; the file is rewritten"),
    ("A06-api-overwrite-false-existing", "C", "API: second export, setOverwrite(false)", "refused_kept", None, [], "refused; the file is unchanged"),
]
RULE = {r[0]: r for r in RULES}
# controls on the base arm: id -> (kind, argument, words)
BASE_CONTROLS = {
    "E01-no-with": ("refused_kept", None),
    "E02-ow-true": ("rewritten", None),
    "E04-ow-false": ("rewritten", None),        # the original defect of #11523
    "N01-ow-false-new": ("ok_names", ALL7),
    "N07-graphml-control": ("ok_exists", None),
    "N09-graphson-control": ("ok_exists", None),
    "A03-api-no-settings": ("ok_names", ALL7),
}

CASE = re.compile(r"^CASE (\S+) RESULT (.*)$")
STATE = re.compile(r"^STATE (\S+) before=(\S+) after=(\S+) elsewhere=(\S+)$")
FILE = re.compile(r"^(head|base)-jdk(25|21)-jvm(\d+)\.cases$")
ARMS = ("base", "head")
JDKS = ("25", "21")


def parse(path):
    r = {"header": None, "first_is_probe": False, "cases": collections.OrderedDict(), "states": {}, "done": None, "bad": [], "teardown": []}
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
            rest = m.group(2)
            if rest == "ok" or rest.startswith("ok EFFECT "):
                answer = "ok"
            elif rest.startswith("error:"):
                answer = rest
            else:
                r["bad"].append(line)
                continue
            if m.group(1) in r["cases"]:
                r["bad"].append("duplicate " + line)
            r["cases"][m.group(1)] = answer
        elif line.startswith("STATE "):
            m = STATE.match(line)
            if m:
                r["states"][m.group(1)] = (m.group(2), m.group(3), m.group(4))
            else:
                r["bad"].append(line)
        elif line.startswith("DONE "):
            m = re.match(r"^DONE planned=(\d+) ran=(\d+)$", line)
            r["done"] = (int(m.group(1)), int(m.group(2))) if m else None
            if not m:
                r["bad"].append(line)
        elif line.startswith("TEARDOWN "):
            r["teardown"].append(line)
        else:
            r["bad"].append(line)
    return r


def file_state(token):
    """absent | n/a | unreadable:X | SIZE/SHA256/NAMES -> dict(kind, raw, size, sha, names)"""
    if token in ("absent", "n/a") or token.startswith("unreadable:"):
        return {"kind": token.split(":")[0], "raw": token}
    parts = token.split("/")
    if len(parts) != 3 or not parts[0].isdigit() or not re.fullmatch(r"[0-9a-f]{64}", parts[1]):
        return {"kind": "bad", "raw": token}
    return {"kind": "file", "raw": token, "size": int(parts[0]), "sha": parts[1], "names": parts[2]}


def short(s, n=110):
    return s if len(s) <= n else s[: n - 3] + "..."


def esc(s):
    return s.replace("|", "\\|")


def code(s):
    s = s.replace("|", "\\|")
    return "`` %s ``" % s if "`" in s else "`%s`" % s


def facts(answer, before, after, elsewhere):
    b, a = file_state(before), file_state(after)
    refused = answer.startswith("error:")
    identical = b["kind"] == "file" and a["kind"] == "file" and a["sha"] == b["sha"] and a["size"] == b["size"]
    rewritten = b["kind"] == "file" and a["kind"] == "file" and not identical and "Dee" in a["names"].split("|")
    return refused, b, a, identical, rewritten


def check(kind, arg, msgs, answer, before, after, elsewhere):
    """-> (ok, why). The rule of README.md, one function per kind."""
    refused, b, a, identical, rewritten = facts(answer, before, after, elsewhere)
    has_msgs = all(m in answer for m in msgs)
    if kind == "refused_kept":
        ok = refused and identical and has_msgs
    elif kind == "rewritten":
        ok = (not refused) and rewritten
    elif kind == "kept":
        ok = identical
    elif kind == "ok_names":
        ok = (not refused) and b["kind"] == "absent" and a["kind"] == "file" and a["names"] == arg
    elif kind == "refused_absent":
        ok = refused and a["kind"] == "absent" and elsewhere in ("-", "none") and has_msgs
    elif kind == "ok_exists":
        ok = (not refused) and a["kind"] != "absent"
    else:
        raise ValueError(kind)
    return ok, observe(answer, before, after, elsewhere)


def observe(answer, before, after, elsewhere):
    """what the case showed, in words (never a verdict)"""
    refused, b, a, identical, rewritten = facts(answer, before, after, elsewhere)
    if a["kind"] == "absent":
        s = "refused, no file" if refused else "ok but no file"
    elif b["kind"] == "absent":
        s = ("refused, a file appeared (%s)" if refused else "ok, new file with %s") % (a.get("names") or a["raw"])
    elif identical:
        s = "refused, file unchanged" if refused else "ok, file unchanged"
    elif rewritten:
        s = "refused, file rewritten" if refused else "ok, file rewritten"
    else:
        s = "%s, file changed (%s)" % ("refused" if refused else "ok", a.get("names") or a["raw"])
    if elsewhere not in ("-", "none"):
        s += "; also wrote " + elsewhere
    return s


def rules_table():
    out = ["| case | group | WITH clause (or call) | pass rule on the head |", "|---|---|---|---|"]
    for cid, group, clause, kind, arg, msgs, words in RULES:
        out.append("| %s | %s | %s | %s |" % (cid, group, code(clause), words))
    out.append("")
    out.append("Controls on the base (every JVM): " + "; ".join("%s %s%s" % (cid, kind, " (%s)" % arg if arg else "") for cid, (kind, arg) in BASE_CONTROLS.items()) + ".")
    return "\n".join(out)


def smoke(d):
    ok = True
    for name in ("head-jdk25", "base-jdk25", "head-jdk21"):
        p = os.path.join(d, name + ".cases")
        if not os.path.exists(p):
            print("smoke: %s missing" % p)
            ok = False
            continue
        r = parse(p)
        problems = []
        if not r["first_is_probe"] or r["header"] is None or "engine=" not in r["header"]:
            problems.append("no PROBE header with an engine as the first line")
        if r["done"] is None or r["done"][1] != 2:
            problems.append("DONE line is %r, need ran=2" % (r["done"],))
        if sorted(r["cases"]) != ["A03-api-no-settings", "E02-ow-true"] or set(r["states"]) != set(r["cases"]):
            problems.append("CASE lines %r and STATE lines %r are not the two smoke cases" % (sorted(r["cases"]), sorted(r["states"])))
        e02 = r["states"].get("E02-ow-true")
        if e02 is not None:
            fb = file_state(e02[0])
            if fb["kind"] != "file" or fb["names"] != ALL7:
                problems.append("the first file of E02 does not read as the seven names of the fixture: %r" % (e02[0],))
        if r["bad"]:
            problems.append("unparsable lines: %r" % r["bad"][:3])
        if r["teardown"]:
            problems.append("teardown errors: %r" % r["teardown"][:2])
        print("smoke %s: %s" % (name, r["header"]))
        for cid, answer in r["cases"].items():
            st = r["states"].get(cid, ("n/a", "n/a", "n/a"))
            print("   %s: %s | before=%s after=%s" % (cid, short(answer, 160), short(st[0], 90), short(st[1], 90)))
        if problems:
            ok = False
            print("smoke %s: PROBLEMS: %s" % (name, "; ".join(problems)))
    print("smoke complete" if ok else "smoke INCOMPLETE")
    return 0 if ok else 2


def evaluate(raw):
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
        if set(r["states"]) != set(r["cases"]):
            harness.append("%s: STATE lines and CASE lines differ" % tag)
        if r["bad"]:
            harness.append("%s has unparsable lines: %r" % (tag, r["bad"][:2]))
        if r["teardown"]:
            harness.append("%s teardown errors: %r" % (tag, r["teardown"][:2]))
        keysets.add(frozenset(r["cases"]))
    if len(keysets) > 1:
        harness.append("the case sets differ between runs")
    if all_runs and set(next(iter(keysets))) != set(RULE):
        harness.append("the case set of the probe is not the case set of the rule: %s" % sorted(set(next(iter(keysets))) ^ set(RULE)))
    if not all_runs:
        harness.append("no .cases files in %s" % raw)

    def rec(r, cid):
        st = r["states"].get(cid, ("n/a", "n/a", "n/a"))
        return r["cases"].get(cid, "error:missing"), st[0], st[1], st[2]

    results = {}  # (arm, cid) -> [(jdk, jvm, ok, observed, answer)]
    for arm, jdk, k, r in all_runs:
        for cid, group, clause, kind, arg, msgs, words in RULES:
            if cid not in r["cases"]:
                continue
            answer, before, after, elsewhere = rec(r, cid)
            if arm == "base":
                ctl = BASE_CONTROLS.get(cid)
                if ctl is None:
                    ok, seen = None, observe(answer, before, after, elsewhere)
                else:
                    ok, seen = check(ctl[0], ctl[1], [], answer, before, after, elsewhere)
            else:
                ok, seen = check(kind, arg, msgs, answer, before, after, elsewhere)
            results.setdefault((arm, cid), []).append((jdk, k, ok, seen, answer))

    ctl_fail = [cid for cid in BASE_CONTROLS if any(not x[2] for x in results.get(("base", cid), [])) or not results.get(("base", cid))]
    fail = {"S": [], "C": []}
    for cid, group, clause, kind, arg, msgs, words in RULES:
        rs = results.get(("head", cid), [])
        if not rs or any(not x[2] for x in rs):
            fail[group].append(cid)
    if harness:
        verdict = "HARNESS-FAIL"
    elif ctl_fail:
        verdict = "HARNESS-FAIL"
        harness.append("control(s) on the base failed: %s (this harness does not see the original defect, or a control export does not work)" % ", ".join(ctl_fail))
    elif fail["S"]:
        verdict = "S-FAIL"
    elif fail["C"]:
        verdict = "S-PASS-C-FAIL"
    else:
        verdict = "S-PASS-C-PASS"

    ns = sum(1 for r_ in RULES if r_[1] == "S")
    nc = sum(1 for r_ in RULES if r_[1] == "C")
    P("# Pre-verification of ArcadeData/arcadedb PR 11524 (fixes #11523), RESULTS")
    P("")
    P("Generated by `summarize.py run` from the `.cases` files of `%s` (the answers below are copied from them, not typed). The rule is the one in README.md, written before the run." % os.path.basename(raw.rstrip("/")))
    P("")
    P("**Verdict: %s**" % verdict)
    P("")
    for h in harness:
        P("- HARNESS: " + h)
    P("- S, the claims of the PR on the head (%d cases, every JVM of both JDKs): %s" % (ns, "%d of %d pass" % (ns - len(fail["S"]), ns) + ("; FAIL: " + ", ".join(fail["S"]) if fail["S"] else "")))
    P("- C, the Java API as the Python bindings call it, on the head (%d cases): %s" % (nc, "%d of %d pass" % (nc - len(fail["C"]), nc) + ("; FAIL: " + ", ".join(fail["C"]) if fail["C"] else "")))
    P("- controls on the base (%s): %s" % (", ".join(BASE_CONTROLS), "all hold" if not ctl_fail else "FAILED: " + ", ".join(ctl_fail)))
    P("")
    P("JVMs per arm and JDK: %d. Identity (first PROBE line per arm and JDK):" % jvms)
    P("")
    for arm in ARMS:
        for jdk in JDKS:
            first = runs.get((arm, jdk), {})
            if first:
                P("- %s jdk%s: %s" % (arm, jdk, code(first[min(first)]["header"] or "no PROBE line")))
    if os.path.exists(envp):
        P("")
        for line in open(envp, encoding="utf-8").read().split("\n"):
            if line.startswith("arm ") and ("commit" in line or "sha256" in line):
                P("- " + code(short(line, 200)))

    def cell(rs):
        seen = collections.Counter(x[3] for x in rs)
        if not rs:
            return "n/a"
        if len(seen) == 1:
            return esc(next(iter(seen)))
        return "VARIES: " + esc("; ".join("jdk%s jvm%d: %s" % (j, k, s) for j, k, _, s, _ in sorted(rs)))

    for title, group in (("S: the claims of the PR, on the head", "S"), ("C: the Java API as the Python bindings call it, on the head", "C")):
        P("")
        P("## " + title)
        P("")
        P("| case | WITH clause or call | pass rule | head: %d runs | result | base: what it showed |" % (2 * jvms))
        P("|---|---|---|---|---|---|")
        for cid, g, clause, kind, arg, msgs, words in RULES:
            if g != group:
                continue
            hr = results.get(("head", cid), [])
            br = results.get(("base", cid), [])
            res = "n/a" if not hr else ("PASS" if all(x[2] for x in hr) else "FAIL")
            P("| %s | %s | %s | %s | **%s** | %s |" % (cid, code(clause), words, cell(hr), res, cell(br)))
    P("")
    P("## Answers on the head for the cases that failed")
    P("")
    any_fail = False
    for cid in fail["S"] + fail["C"]:
        any_fail = True
        for j, k, ok, seen, answer in sorted(results.get(("head", cid), [])):
            if not ok:
                P("- %s jdk%s jvm%d: %s" % (cid, j, k, code(short(answer, 300))))
                break
    if not any_fail:
        P("None.")
    P("")
    P("Cells say what the case showed (`refused` is an error answer; `file unchanged` is size and sha256 equal before and after; `file rewritten` is a different file holding Dee). A cell is `VARIES` when the runs disagree.")
    return verdict, "\n".join(out) + "\n"


def main(argv):
    if len(argv) >= 3 and argv[1] == "smoke":
        return smoke(argv[2])
    if len(argv) >= 3 and argv[1] == "run":
        write = argv[argv.index("--write") + 1] if "--write" in argv else None
        verdict, text = evaluate(argv[2])
        sys.stdout.write(text)
        if write:
            tmp = write + ".new"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(text)
            os.replace(tmp, write)
        return 0 if verdict != "HARNESS-FAIL" else 2
    if len(argv) >= 2 and argv[1] == "rules":
        print(rules_table())
        return 0
    sys.stderr.write(__doc__.split("\n")[0] + "\n")
    return 64


if __name__ == "__main__":
    sys.exit(main(sys.argv))
