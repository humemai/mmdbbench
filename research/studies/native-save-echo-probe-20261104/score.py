#!/usr/bin/env python3
"""REMOVE WHEN: the TA-5 verdict (native save() echo, PR 246) is recorded in BACKLOG-bindings.md. score.py OUTDIR: reads OUTDIR/<form>-<arm>.log (probe.py), prints the table and ONE `VERDICT survive|drop ...` line by the pre-written rule (README.md).
Rule (backlog TA-5 drop rule: the echo under about 5% of a save = drop): the study is worth timing when what PR 246's Python route removes is at least 5% of a save on the baseline arm A:
  merge_pct = (full_first_us - chg_first_us) / save_us of the update forms (small or medium); survive if either is >= 5.0.
  The reply echo itself is printed too: echo_pct = (cmd_first_us - cmd_noread_us) / save_us for the insert forms, (full_first_us - full_noread_us) / save_us for the update forms. The insert echo cannot be cut in Python (the record adopts the stored row because the engine converts values to the declared types),
  so it only decides whether a Java plan (native image rebuild, NEED_GB 13) is worth writing: java_plan=worth when an insert echo_pct is >= 5.0, else not_worth. It never makes the line survive.
Exit 0 when every log has CHECK ok probe and the line was printed, 1 otherwise."""
import os, re, sys
O = sys.argv[1]; FORMS = ["insert_small", "insert_medium", "update_small", "update_medium"]
def read(form, arm):
    p = os.path.join(O, f"{form}-{arm}.log")
    if not os.path.exists(p): return None
    t = open(p, errors="replace").read()
    if not re.search(r"^CHECK ok probe\s*$", t, re.M): return None
    return {m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) us", t, re.M)}
R = {(f, a): read(f, a) for f in FORMS for a in "AB"}
rows, miss = [], [f"{f}-{a}" for (f, a), v in R.items() if v is None]
print("| form | arm | save us | statement with reply read | reply unread | echo us | echo % of save | merge-all minus merge-changed us | merge % of save |"); print("|---|---|---|---|---|---|---|---|---|")
out = {}
for f in FORMS:
    for a in "AB":
        v = R[(f, a)]
        if v is None: print(f"| {f} | {a} | n/a (no CHECK ok probe) | | | | | | |"); continue
        s = v["save_us"]
        if f.startswith("insert"): first, nor, chg = v["cmd_first_us"], v["cmd_noread_us"], None
        else: first, nor, chg = v["full_first_us"], v["full_noread_us"], v["chg_first_us"]
        echo = first - nor; merge = None if chg is None else first - chg
        out[(f, a)] = (s, echo, merge)
        print(f"| {f} | {a} | {s:.1f} | {first:.1f} | {nor:.1f} | {echo:.1f} | {100 * echo / s:.1f} | {'-' if merge is None else '%.1f' % merge} | {'-' if merge is None else '%.1f' % (100 * merge / s)} |")
for f in ("update_small", "update_medium"):
    if (f, "A") in out and (f, "B") in out: print(f"INFO {f}: save_us B/A {out[(f, 'B')][0] / out[(f, 'A')][0]:.3f} (untimed, one process each: indicative only)")
if miss:
    print("VERDICT incomplete missing " + ",".join(miss)); sys.exit(1)
mp = {f: 100 * out[(f, "A")][2] / out[(f, "A")][0] for f in ("update_small", "update_medium")}
ep = {f: 100 * out[(f, "A")][1] / out[(f, "A")][0] for f in FORMS}
survive = max(mp.values()) >= 5.0; java = max(ep["insert_small"], ep["insert_medium"]) >= 5.0
print(f"VERDICT {'survive' if survive else 'drop'} merge_pct_update_small={mp['update_small']:.1f} merge_pct_update_medium={mp['update_medium']:.1f} echo_pct_insert_small={ep['insert_small']:.1f} echo_pct_insert_medium={ep['insert_medium']:.1f} "
      f"echo_pct_update_small={ep['update_small']:.1f} echo_pct_update_medium={ep['update_medium']:.1f} java_plan={'worth' if java else 'not_worth'} rule=merge_pct>=5.0_on_update_small_or_medium")
