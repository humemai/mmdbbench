#!/usr/bin/env python3
"""summarize.py smoke DIR | run RAW [--write FILE] | rules   (2026-11-12, RE-VERIFICATION of ArcadeData/arcadedb PR 11524 at its third head, fixes #11523)

Copy of the summarizer of repros/export-overwrite-pr11524-head2-20261112 (untouched), which was a copy of the first study's with the groups L and I added. Third head: L grows by the five empty-list refusals (commit 446b031c85), the new group G (a LIGHTWEIGHT edge is selected by its own type, commit 40e4b717a4) gates, and I keeps only the cases nobody claimed anything about.

Reads the .cases files of ExportProbe.java (one per JVM: PROBE header, per case a STATE and a CASE line, DONE line), nothing else. Every answer in the
output is copied from those files. The rule (RULES below, printed by `summarize.py rules` and pasted in README.md before any run) is applied by this
script, never by eye.

smoke DIR: DIR/{head-jdk25,base-jdk25,head-jdk21}.cases are complete (PROBE first, DONE ran=4, a CASE and a STATE line per case), and the first file of
           E02 reads as the seven names of the fixture. No verdict.
run RAW:   evaluates the pass rule on the head arm and the controls on the base arm:
  S  the claims of the PR (cases E01 to E14 and N01 to N12): every case passes in every JVM of the head, on both JDKs.
  C  compatibility of the Java API as the Python bindings call it (cases A01 to A06): every case passes in every JVM of the head, on both JDKs.
  Controls on the base (the parent of the PR), in every JVM: E01 refused and the file unchanged, E02 rewrites, E04 (`overwrite = false`) REWRITES (the
  original defect of #11523 is seen by this harness), N01, N07, N09 and A03 export. Otherwise HARNESS-FAIL: the verdict would not be attributable.
  L  the claims about filter lists and setting names (commits 9a622f417c and 446b031c85, cases L01 to L20): every case passes in every JVM of the head, on both JDKs.
  G  the claims of commit 40e4b717a4 about lightweight edges (cases G01 to G14, a graph fixture): every case passes in every JVM of the head, on both JDKs.
  I  information (cases I01, I04, I06): the answer is compared with the expectation written before the run (MATCH or DIFFERS), never gating.
  The base column of the L and I cases says whether the base behaved as predicted from the diff (a prediction, not a control, never gating).
  Verdict: HARNESS-FAIL (a run is missing or incomplete, the case sets differ, a control failed) | S-<PASS|FAIL>-C-<PASS|FAIL>-L-<PASS|FAIL>-G-<PASS|FAIL>.
  Only S-PASS-C-PASS-L-PASS-G-PASS allows "OK to merge".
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
DOCOTHER = "Ann|Bob|Cid|Xia|Yan"
ANNBOB = "Ann|Bob"
# the graph fixture of the G cases (Person Vic Wes and Doc Ann Bob are vertices; Follows LIGHTWEIGHT 4 edges, Rated regular 3 edges): the names the file holds, then e:<edge type>=<edge lines>
GV = "Ann|Bob|Vic|Wes"
GALL = GV + "|e:Follows=4|e:Rated=3"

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
    # ---- commit 9a622f417c: the filter lists (new-path exports; fixture Doc Ann Bob Cid, Other Xia Yan, Person Vic Wes) ----
    ("L01-inc-space", "L", "includeTypes = 'Doc, Other'", "ok_names", DOCOTHER, [], "ok; Ann, Bob, Cid, Xia, Yan (the blank after the comma is trimmed)"),
    ("L02-inc-blanks-both-sides", "L", "includeTypes = ' Doc ,  Other '", "ok_names", DOCOTHER, [], "ok; Ann, Bob, Cid, Xia, Yan"),
    ("L03-inc-repeat", "L", "includeTypes = 'Doc,Doc'", "ok_names", DOC3, [], "ok; only Ann, Bob, Cid (a repeat is tolerated)"),
    ("L04-inc-space-repeat-trailing", "L", "includeTypes = 'Doc, Other,Doc,'", "ok_names", DOCOTHER, [], "ok; Ann, Bob, Cid, Xia, Yan (lvca's own example 'A, B,A,')"),
    ("L05-inc-empty-entry", "L", "includeTypes = 'Doc,,Other'", "ok_names", DOCOTHER, [], "ok; Ann, Bob, Cid, Xia, Yan (the empty entry is dropped)"),
    ("L06-inc-trailing-comma", "L", "includeTypes = 'Doc,'", "ok_names", DOC3, [], "ok; only Ann, Bob, Cid"),
    ("L07-exc-space", "L", "excludeTypes = 'Other, Person'", "ok_names", DOC3, [], "ok; only Ann, Bob, Cid (Other and Person both excluded)"),
    ("L08-exc-repeat", "L", "excludeTypes = 'Other,Other'", "ok_names", NOOTHER, [], "ok; Ann, Bob, Cid, Vic, Wes"),
    ("L09-rec-space", "L", "includeRecords = '<rid of Ann>, <rid of Bob>'", "ok_names", ANNBOB, [], "ok; only Ann and Bob"),
    ("L10-rec-repeat", "L", "includeRecords = '<rid of Ann>,<rid of Ann>'", "ok_names", "Ann", [], "ok; only Ann"),
    ("L11-name-lower", "L", "includetypes = 'Doc'", "refused_absent", None, ["Unknown export setting 'includetypes'", "Did you mean 'includeTypes'?"],
     "refused with a did-you-mean naming includeTypes; no file"),
    ("L12-name-upper", "L", "INCLUDETYPES = 'Doc'", "refused_absent", None, ["Unknown export setting 'INCLUDETYPES'", "Did you mean 'includeTypes'?"],
     "refused with a did-you-mean naming includeTypes; no file"),
    ("L13-overwrite-cap-false-existing", "L", "Overwrite = false (existing file)", "refused_kept", None, ["Unknown export setting 'Overwrite'", "Did you mean 'overwrite'?"],
     "refused with a did-you-mean naming overwrite; the file is unchanged"),
    ("L14-api-two-types", "L", "API: setSettings{includeTypes='Doc,Other', verboseLevel=1} (export_database(include_types=['Doc','Other']))", "ok_names", DOCOTHER, [],
     "ok; Ann, Bob, Cid, Xia, Yan"),
    ("L15-api-repeated-type", "L", "API: setSettings{includeTypes='Doc,Doc', verboseLevel=1} (include_types=['Doc','Doc'])", "ok_names", DOC3, [], "ok; only Ann, Bob, Cid"),
    # ---- commit 446b031c85: a list with no entry at all is refused (head2 had these as the information cases I02, I03, I05) ----
    ("L16-inc-empty-value", "L", "includeTypes = ''", "refused_absent", None, ["Invalid value '' for -includeTypes: the list is empty"],
     "refused (Invalid value '' for -includeTypes: the list is empty); no file"),
    ("L17-inc-only-blanks-and-comma", "L", "includeTypes = ' , '", "refused_absent", None, ["Invalid value ' , ' for -includeTypes: the list is empty"],
     "refused (the list is empty); no file"),
    ("L18-inc-only-comma", "L", "includeTypes = ','", "refused_absent", None, ["Invalid value ',' for -includeTypes: the list is empty"], "refused (the list is empty); no file"),
    ("L19-exc-empty-value", "L", "excludeTypes = ''", "refused_absent", None, ["Invalid value '' for -excludeTypes: the list is empty"], "refused (the list is empty); no file"),
    ("L20-rec-only-blanks-and-comma", "L", "includeRecords = ' , '", "refused_absent", None, ["Invalid value ' , ' for -includeRecords: the list is empty"],
     "refused (the list is empty); no file"),
    # ---- commit 40e4b717a4: a lightweight edge is selected by its own edge type, whichever vertex types the filters kept (graph fixture, new-path exports) ----
    ("G01-graph-nofilter", "G", "(no WITH clause), graph fixture", "ok_names", GALL, [], "ok; all four vertices, Follows 4 and Rated 3 (the fixture works)"),
    ("G02-inc-lightweight-type-alone", "G", "includeTypes = 'Follows'", "ok_names", "e:Follows=4", [], "ok; the 4 Follows edges and no vertex (selected by their own type)"),
    ("G03-inc-regular-type-alone", "G", "includeTypes = 'Rated'", "ok_names", "e:Rated=3", [], "ok; the 3 Rated edges and no vertex"),
    ("G04-inc-both-edge-types", "G", "includeTypes = 'Follows,Rated'", "ok_names", "e:Follows=4|e:Rated=3", [], "ok; Follows 4 and Rated 3, no vertex"),
    ("G05-inc-person-only", "G", "includeTypes = 'Person'", "ok_names", "Vic|Wes", [], "ok; Vic and Wes, no edge (no edge type selected)"),
    ("G06-inc-doc-only", "G", "includeTypes = 'Doc'", "ok_names", "Ann|Bob", [], "ok; Ann and Bob, no edge (Person-owned edges are not exported, nor any other)"),
    ("G07-inc-person-and-follows", "G", "includeTypes = 'Person,Follows'", "ok_names", "Vic|Wes|e:Follows=4", [],
     "ok; Vic, Wes and all 4 Follows edges, also the one owned by a Doc vertex (selected by edge type, not by owner)"),
    ("G08-inc-person-and-rated", "G", "includeTypes = 'Person,Rated'", "ok_names", "Vic|Wes|e:Rated=3", [], "ok; Vic, Wes and all 3 Rated edges (the regular edges, the same rule)"),
    ("G09-exc-person", "G", "excludeTypes = 'Person'", "ok_names", "Ann|Bob|e:Follows=4|e:Rated=3", [],
     "ok; Ann, Bob and every edge: the vertex type excluded, the edges kept (lvca's own test: all edges)"),
    ("G10-exc-doc", "G", "excludeTypes = 'Doc'", "ok_names", "Vic|Wes|e:Follows=4|e:Rated=3", [], "ok; Vic, Wes and every edge (also the Follows edge a Doc vertex owns)"),
    ("G11-exc-lightweight-type", "G", "excludeTypes = 'Follows'", "ok_names", "Ann|Bob|Vic|Wes|e:Rated=3", [], "ok; every vertex and the 3 Rated edges"),
    ("G12-exc-regular-type", "G", "excludeTypes = 'Rated'", "ok_names", "Ann|Bob|Vic|Wes|e:Follows=4", [], "ok; every vertex and the 4 Follows edges"),
    ("G13-exc-both-edge-types", "G", "excludeTypes = 'Follows,Rated'", "ok_names", GV, [], "ok; every vertex, no edge"),
    ("G14-inc-doc-and-follows", "G", "includeTypes = 'Doc,Follows'", "ok_names", "Ann|Bob|e:Follows=4", [],
     "ok; Ann, Bob and all 4 Follows edges, also the three Person-owned ones"),
    # ---- information, written before the run, never gating ----
    ("I01-inc-value-lower", "I", "includeTypes = 'doc'", "ok_names", "none", [], "expected: ok; the file holds none of the names (type names are case-sensitive, the commits do not change the case)"),
    ("I04-format-upper-value", "I", "format = 'JSONL'", "ok_names", ALL7, [], "expected: ok; all seven names (the format value is lower-cased)"),
    ("I06-graph-rec-source-vertex", "I", "includeRecords = '<rid of Vic>' (graph fixture)", "ok_names", "Vic|e:Follows=2", [],
     "expected: ok; Vic and 2 Follows edges (a lightweight edge has no record id of its own: it is selected by the id of its SOURCE vertex; the 3 Rated edges, whose ids are not listed, are not exported)"),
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
    "G01-graph-nofilter": ("ok_names", GALL),    # the graph fixture itself works on the base (a regular edge and a lightweight edge type, both exported with no filter)
}

# what the BASE (Set.of(value.split(",")), the code before 9a622f417c and before the PR) is predicted to do with the added cases, read from the code: id -> (kind, argument, msgs).
# A prediction, not a control: it is printed beside the base answer ("as predicted" or "NOT as predicted") and never gates a verdict.
BASE_PREDICT = {
    "L01-inc-space": ("ok_names", DOC3, []),                       # {"Doc", " Other"}: the type " Other" does not exist
    "L02-inc-blanks-both-sides": ("ok_names", "none", []),         # {" Doc ", "  Other "}: neither type exists
    "L03-inc-repeat": ("refused_absent", None, ["duplicate"]),     # Set.of("Doc", "Doc") throws
    "L04-inc-space-repeat-trailing": ("refused_absent", None, ["duplicate"]),
    "L05-inc-empty-entry": ("ok_names", DOCOTHER, []),             # {"Doc", "", "Other"}: no repeat
    "L06-inc-trailing-comma": ("ok_names", DOC3, []),              # "Doc,".split(",") drops the trailing empty string
    "L07-exc-space": ("ok_names", NOOTHER, []),                    # {"Other", " Person"}: Person is not excluded
    "L08-exc-repeat": ("refused_absent", None, ["duplicate"]),
    "L09-rec-space": ("ok_names", "Ann", []),                      # {"#x:y", " #x:z"}: the second never matches
    "L10-rec-repeat": ("refused_absent", None, ["duplicate"]),
    "L11-name-lower": ("ok_names", ALL7, []),                      # an unknown name was ignored: nothing filtered
    "L12-name-upper": ("ok_names", ALL7, []),
    "L13-overwrite-cap-false-existing": ("refused_kept", None, []),  # the name is ignored, the default refuses an existing file
    "L14-api-two-types": ("ok_names", DOCOTHER, []),
    "L15-api-repeated-type": ("refused_absent", None, ["duplicate"]),
    "L16-inc-empty-value": ("ok_names", "none", []),                # Set.of("") never matches a type
    "L17-inc-only-blanks-and-comma": ("refused_absent", None, ["duplicate"]),  # {" ", " "}
    "L18-inc-only-comma": ("ok_names", "none", []),                 # ",".split(",") is empty: an empty include set
    "L19-exc-empty-value": ("ok_names", ALL7, []),                  # Set.of(""): nothing excluded
    "L20-rec-only-blanks-and-comma": ("refused_absent", None, ["duplicate"]),
    # the old walk of lightweight edges read the SELECTED vertex types only, then filtered each edge by the include/exclude set
    "G01-graph-nofilter": ("ok_names", GALL, []),
    "G02-inc-lightweight-type-alone": ("ok_names", "none", []),     # no vertex type selected: no vertex walked, no lightweight edge found
    "G03-inc-regular-type-alone": ("ok_names", "e:Rated=3", []),    # regular edges come from the edge type's own buckets
    "G04-inc-both-edge-types": ("ok_names", "e:Rated=3", []),
    "G05-inc-person-only": ("ok_names", "Vic|Wes", []),
    "G06-inc-doc-only": ("ok_names", "Ann|Bob", []),
    "G07-inc-person-and-follows": ("ok_names", "Vic|Wes|e:Follows=3", []),   # only Person is walked: the Follows edge Ann>Bob is lost
    "G08-inc-person-and-rated": ("ok_names", "Vic|Wes|e:Rated=3", []),
    "G09-exc-person": ("ok_names", "Ann|Bob|e:Follows=1|e:Rated=3", []),     # only Doc is walked: Ann>Bob only
    "G10-exc-doc": ("ok_names", "Vic|Wes|e:Follows=3|e:Rated=3", []),
    "G11-exc-lightweight-type": ("ok_names", "Ann|Bob|Vic|Wes|e:Rated=3", []),
    "G12-exc-regular-type": ("ok_names", GV + "|e:Follows=4", []),
    "G13-exc-both-edge-types": ("ok_names", GV, []),
    "G14-inc-doc-and-follows": ("ok_names", "Ann|Bob|e:Follows=1", []),
    "I01-inc-value-lower": ("ok_names", "none", []),
    "I04-format-upper-value": ("ok_names", ALL7, []),
    "I06-graph-rec-source-vertex": ("ok_names", "Vic|e:Follows=2", []),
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
        if r["done"] is None or r["done"][1] != 4:
            problems.append("DONE line is %r, need ran=4" % (r["done"],))
        if sorted(r["cases"]) != ["A03-api-no-settings", "E02-ow-true", "G07-inc-person-and-follows", "L09-rec-space"] or set(r["states"]) != set(r["cases"]):
            problems.append("CASE lines %r and STATE lines %r are not the four smoke cases" % (sorted(r["cases"]), sorted(r["states"])))
        g07 = r["states"].get("G07-inc-person-and-follows")
        if g07 is not None:
            ga = file_state(g07[1])
            if ga["kind"] != "file" or not ga["names"].startswith("Vic|Wes|e:Follows="):
                problems.append("the graph fixture of G07 did not export Vic, Wes and lightweight Follows edges: %r" % (g07[1],))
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
                pred = BASE_PREDICT.get(cid)
                if pred is not None:
                    pok, _ = check(pred[0], pred[1], pred[2], answer, before, after, elsewhere)
                    seen += " (as predicted)" if pok else " (NOT as predicted)"
            else:
                ok, seen = check(kind, arg, msgs, answer, before, after, elsewhere)
            results.setdefault((arm, cid), []).append((jdk, k, ok, seen, answer))

    ctl_fail = [cid for cid in BASE_CONTROLS if any(not x[2] for x in results.get(("base", cid), [])) or not results.get(("base", cid))]
    fail = {"S": [], "C": [], "L": [], "G": [], "I": []}   # I never gates: it lists the cases that DIFFER from the expectation written before the run
    for cid, group, clause, kind, arg, msgs, words in RULES:
        rs = results.get(("head", cid), [])
        if not rs or any(not x[2] for x in rs):
            fail[group].append(cid)
    if harness:
        verdict = "HARNESS-FAIL"
    elif ctl_fail:
        verdict = "HARNESS-FAIL"
        harness.append("control(s) on the base failed: %s (this harness does not see the original defect, or a control export does not work)" % ", ".join(ctl_fail))
    else:
        verdict = "S-%s-C-%s-L-%s-G-%s" % tuple("FAIL" if fail[g] else "PASS" for g in ("S", "C", "L", "G"))

    ns = sum(1 for r_ in RULES if r_[1] == "S")
    nc = sum(1 for r_ in RULES if r_[1] == "C")
    nl = sum(1 for r_ in RULES if r_[1] == "L")
    ng = sum(1 for r_ in RULES if r_[1] == "G")
    ni = sum(1 for r_ in RULES if r_[1] == "I")
    P("# Re-verification of ArcadeData/arcadedb PR 11524 (fixes #11523) at its third head, RESULTS")
    P("")
    P("Generated by `summarize.py run` from the `.cases` files of `%s` (the answers below are copied from them, not typed). The rule is the one in README.md, written before the run." % os.path.basename(raw.rstrip("/")))
    P("")
    P("**Verdict: %s**" % verdict)
    P("")
    for h in harness:
        P("- HARNESS: " + h)
    P("- S, the claims of the PR on the head (%d cases, every JVM of both JDKs): %s" % (ns, "%d of %d pass" % (ns - len(fail["S"]), ns) + ("; FAIL: " + ", ".join(fail["S"]) if fail["S"] else "")))
    P("- C, the Java API as the Python bindings call it, on the head (%d cases): %s" % (nc, "%d of %d pass" % (nc - len(fail["C"]), nc) + ("; FAIL: " + ", ".join(fail["C"]) if fail["C"] else "")))
    P("- L, the filter lists, empty lists and setting names in another case, on the head (%d cases): %s" % (nl, "%d of %d pass" % (nl - len(fail["L"]), nl) + ("; FAIL: " + ", ".join(fail["L"]) if fail["L"] else "")))
    P("- G, lightweight edges selected by their own type (graph fixture), on the head (%d cases): %s" % (ng, "%d of %d pass" % (ng - len(fail["G"]), ng) + ("; FAIL: " + ", ".join(fail["G"]) if fail["G"] else "")))
    P("- I, information, not gating (%d cases): %s" % (ni, "%d of %d match the expectation written before the run" % (ni - len(fail["I"]), ni) + ("; DIFFER: " + ", ".join(fail["I"]) if fail["I"] else "")))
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

    for title, group in (("S: the claims of the PR, on the head", "S"), ("C: the Java API as the Python bindings call it, on the head", "C"),
                         ("L: the filter lists, empty lists and setting names in another case (commits 9a622f417c and 446b031c85), on the head", "L"),
                         ("G: lightweight edges selected by their own type (commit 40e4b717a4), graph fixture, on the head", "G"),
                         ("I: information, not gating (MATCH or DIFFERS from the expectation written before the run)", "I")):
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
            if group == "I":
                res = "n/a" if not hr else ("MATCH" if all(x[2] for x in hr) else "DIFFERS")
            else:
                res = "n/a" if not hr else ("PASS" if all(x[2] for x in hr) else "FAIL")
            P("| %s | %s | %s | %s | **%s** | %s |" % (cid, code(clause), words, cell(hr), res, cell(br)))
    P("")
    P("## Answers on the head for the cases that failed (or, for I, differ)")
    P("")
    any_fail = False
    for cid in fail["S"] + fail["C"] + fail["L"] + fail["G"] + fail["I"]:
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
