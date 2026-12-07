"""Static check of the derived comparator-rerun stages. It only READS and PARSES text: no stage is run, no process started, nothing written.

Usage: uv run --no-project --python 3.12 python -I static_check_generated.py <stages dir> <generated dir> <RERUN_SHA>

For every row of <generated>/plan.tsv it diffs the derived stage against its real source stage line by line and requires that every removed
and every added line is one of the allowed edits (counted exactly), then checks the facts that must hold in the derived text: id, header,
RERUN_SHA, REPS, REPSTATE, the go guard, no git pull, no predecessor wait, the label filter, every run_cell line (so every cap) equal to the source,
SHA, instrument, cpuset, the DMA export, the results file name of the control group, the helper call with the same labels.
"""
import difflib
import re
import sys

CELL_CAPS = {   # label -> (backend, workload, scale, cap), the caps the ORIGINAL stage lines carry
    "l2/sf1/pgage_graph/oltp": ("pgage_graph", "oltp", "sf1", "3600"),
    "l2/sf1/pgage_graph/oltp strict": ("pgage_graph", "oltp", "sf1", "3600"),
    "l2/sf1full/pgage_graph/olap": ("pgage_graph", "olap", "sf1full", "7200"),
    "l1tpc/tpch1/sqlite/oltp": ("sqlite", "oltp", "tpch1", "1800"),
    "l1tpc/tpch1/postgres/olap": ("postgres", "olap", "tpch1", "7326"),
}
RUN_CELL = re.compile(r'^[ \t]*run_cell "([^"]+)" (\S+) (\S+) ("\$BE"|\S+) (\S+)', re.M)


def fail(msg):
    print("STATIC FAIL: " + msg)
    sys.exit(1)


def main(stages, gen, sha):
    n_ok = 0
    for row in open(gen + "/plan.tsv"):
        p, g, src, nid, kind, labs = row.rstrip("\n").split("\t")
        labs = labs.split(";")
        s = open("%s/%s.sh" % (stages, src)).read()
        d = open("%s/%s.sh" % (gen, nid)).read()
        sl, dl = s.splitlines(), d.splitlines()
        # 1. the diff holds only allowed edits
        removed, added = [], []
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, sl, dl, autojunk=False).get_opcodes():
            if tag != "equal":
                removed += sl[i1:i2]
                added += dl[j1:j2]
        allowed_removed = [r"# %s\. .*" % src, r"ID=%s" % src, r"REPO=\$HOME/repos/humemai/arcadedb-embedded-python",
                           r'while ! grep -qx "[^"]+ ALL-DONE" "\$S" 2>/dev/null; do sleep 300; done', r'say "\$ID: [^"]* finished, taking the machine"',
                           r'cd "\$REPO" && git pull -q --ff-only \|\| \{ say "\$ID ABORT: pull"; exit 1; \}',
                           r'W="\$REPO/bindings/python/dist/[^"]+"', r"REPS=5   # fixed at generation.*", r"REPSTATE=\$HOME/rep-state-2026-11-\$PIN\.tsv"]
        if kind == "control":
            allowed_removed.append(r'RF="runs_page_\$\{PIN\}_2611\.jsonl"   # land_stage\.py pulls this exact name; the')
        if len(removed) != len(allowed_removed):
            fail("%s: %d removed source lines, expected %d: %r" % (nid, len(removed), len(allowed_removed), removed))
        for pat in allowed_removed:
            hits = [r for r in removed if re.fullmatch(pat, r)]
            if len(hits) != 1:
                fail("%s: removed-line pattern %r matched %d line(s)" % (nid, pat, len(hits)))
        helper = r'python3 -I "[^"]*/comprerun_helper\.py" count "\$R/results/\$RF" "\$PASS" ' + " ".join('"%s"' % re.escape(x) for x in labs) + r' >> "\$S" 2>&1 \|\| \{ say "\$ID ABORT: .*; exit 1; \}'
        filt = r'  case "\$label" in ' + r"\|".join('"%s"' % re.escape(x) for x in labs) + r'\) ;; \*\) return 0 ;; esac   # comparator rerun: .*'
        allowed_added = [r"# %s\. .*" % nid, r"ID=%s" % nid, r"# COMPARATOR RERUN \(derived by stage-comparator-reruns\.sh from %s, pass %s, group %s\).*" % (src, p, g),
                         r"export BENCH_CPU_DMA_LATENCY_US=\$\{BENCH_CPU_DMA_LATENCY_US:-10\}  # DECISIONS #234.*", r"exec < /dev/null   # .*",
                         r"REPO=\$HOME/comprerun-wt   # .*", r"LIVE_REPO=\$HOME/repos/humemai/arcadedb-embedded-python   # .*", r"RERUN_SHA=%s" % sha,
                         r'\[ -e "\$HOME/COMPRERUN\.go" \] \|\| \{ say "\$ID NOSTART: no \$HOME/COMPRERUN\.go .*; exit 0; \}', r'say "\$ID: comparator rerun stage, run by the post2 driver"',
                         r'cd "\$REPO" \|\| \{ say "\$ID ABORT: no worktree \$REPO"; exit 1; \}',
                         r'\[ "\$\(git -C "\$REPO" rev-parse HEAD 2>/dev/null\)" = "\$RERUN_SHA" \] \|\| \{ say "\$ID ABORT: .*; exit 1; \}',
                         r'\[ -z "\$\(git -C "\$REPO" status --porcelain --untracked-files=no 2>/dev/null\)" \] \|\| \{ say "\$ID ABORT: .*; exit 1; \}',
                         r'say "\$ID: harness HEAD \$\(git -C "\$REPO" rev-parse HEAD\) in \$REPO .*"',
                         r'W="\$LIVE_REPO/bindings/python/dist/[^"]+"', r"REPS=3   # comparator rerun.*", r"REPSTATE=\$HOME/rep-state-2026-11-\$PIN-comprerun\.tsv   # .*",
                         filt, helper]
        if kind == "control":
            allowed_added.append(r'RF="control_\$\{PIN\}_2611\.jsonl"   # CONTROL \(FAIRNESS F9\).*')
        extra_overlay = [a for a in added if a == '  case "$label" in "") ;; *) return 0 ;; esac   # comparator rerun: no overlay']
        if len(extra_overlay) != 1:
            fail("%s: the run_overlay filter line is missing or repeated" % nid)
        added = [a for a in added if a not in extra_overlay]
        if len(added) != len(allowed_added):
            fail("%s: %d added lines, expected %d:\n%s" % (nid, len(added), len(allowed_added), "\n".join(added)))
        for pat in allowed_added:
            hits = [a for a in added if re.fullmatch(pat, a)]
            if len(hits) != 1:
                fail("%s: added-line pattern %r matched %d line(s)" % (nid, pat, len(hits)))
        # 2. facts of the derived text
        def one(pat):
            n = len(re.findall(pat, d, re.M))
            if n != 1:
                fail("%s: %r found %dx, expected 1" % (nid, pat, n))
        one(r"^ID=%s$" % nid)
        one(r"^# %s\. " % nid)
        one(r"^RERUN_SHA=%s$" % sha)
        one(r"^REPS=3 ")
        one(r"^REPSTATE=\$HOME/rep-state-2026-11-\$PIN-comprerun\.tsv ")
        one(r"^exec < /dev/null ")
        one(r"^export BENCH_CPU_DMA_LATENCY_US=")
        one(r"^SHA=e854692736b48971f92dff78a1e727bc570bb6a2$")
        one(r"^export BENCH_INSTRUMENT=2026-11$")
        one(r"^export BENCH_CPUSET=0-11 BENCH_GRAPH_SOURCE=ldbc$")
        one(r"^trap 'echo \"\$ID ALL-DONE\" >> \"\$S\"' EXIT$")
        if re.search(r"git pull -q|^while ! grep -qx|CENSORED_AT\[[^$]|--only-reps\s+[0-9]", d, re.M):
            fail("%s: a git pull, a predecessor wait, a censoring seed or a hard-coded rep is present" % nid)
        if kind == "control":
            one(r'^RF="control_\$\{PIN\}_2611\.jsonl" ')
        else:
            one(r'^RF="runs_page_\$\{PIN\}_2611\.jsonl" ')
        if [x for x in re.findall(r"^RF=.*$", d, re.M) if "control_e85469273_2611" in x.replace("${PIN}", "e85469273")] and kind != "control":
            fail("%s: a runs group names the control file" % nid)
        # 3. every run_cell line (so every cap) is the source's, and each planned label resolves to exactly one line with the expected cap
        if RUN_CELL.findall(s) != RUN_CELL.findall(d) or [l for l in sl if "run_cell \"" in l] != [l for l in dl if "run_cell \"" in l]:
            fail("%s: the run_cell lines differ from the source" % nid)
        if s.count('--timeout "$cap"') != d.count('--timeout "$cap"'):
            fail("%s: the --timeout use changed" % nid)
        bes = re.findall(r'^BACKENDS="([^"]*)"$', d, re.M)
        if len(bes) != 1:
            fail("%s: BACKENDS line found %dx" % (nid, len(bes)))
        for lab in labs:
            be, wl, scale, cap = CELL_CAPS[lab]
            hits = []
            for l, sc, cp, b, w in RUN_CELL.findall(d):
                for bb in (bes[0].split() if b == '"$BE"' else [b.strip('"')]):
                    if l.replace("$BE", bb) == lab:
                        hits.append((bb, w, sc, cp))
            if hits != [(be, wl, scale, cap)]:
                fail("%s: label %r resolves to %r, expected %r" % (nid, lab, hits, (be, wl, scale, cap)))
        # 4. syntax that bash needs is checked by bash -n elsewhere; here: the filter names exactly the planned labels, nothing else
        m = re.findall(r'^  case "\$label" in (.*)\) ;; \*\) return 0 ;; esac   # comparator rerun: only the cells', d, re.M)
        if len(m) != 1 or m[0].split("|") != ['"%s"' % x for x in labs]:
            fail("%s: the run_cell filter is %r, expected %r" % (nid, m, labs))
        print("STATIC OK   %s <- %s pass %s: %d removed, %d added line(s), labels %s, caps %s" % (
            nid, src, p, len(removed), len(added) + 1, labs, [CELL_CAPS[x][3] for x in labs]))
        n_ok += 1
    print("static check: %d stage(s) OK" % n_ok)


if __name__ == "__main__":
    if len(sys.argv) != 4 or not re.fullmatch(r"[0-9a-f]{40}", sys.argv[3]):
        fail("usage: static_check_generated.py <stages dir> <generated dir> <40-hex RERUN_SHA>")
    main(*sys.argv[1:])
