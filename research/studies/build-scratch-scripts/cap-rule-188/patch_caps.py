# Patches the waiting pass-1 stage files with the DECISIONS #188 cap rule (computed here from the pass-1 cell times).
import json, re, sys, statistics as st, collections, pathlib
D = pathlib.Path(sys.argv[1]); K, FLOOR = 10, 1800
cells = json.load(open(D.parent / "rows-20261018/cells.json"))
by = collections.defaultdict(lambda: collections.defaultdict(list))
for c in cells: by[(c["lane"], c["sc"], c["wl"], c["suf"])][c["be"]].append(c["s"] if c["ok"] else None)
def rule(k):
    med = {b: st.median([x for x in v if x is not None]) for b, v in by[k].items() if any(x is not None for x in v)}
    arc = [m for b, m in med.items() if b.startswith("arcadedb")]
    if not arc: return None
    return int(round(max(FLOOR, K * max(max(arc), st.median(list(med.values()))))))
HELPERS = '''
# THE CAP RULE (DECISIONS #188, 2026-10-18). Each run_cell cap above is min(the tier cap, max(1800 s, 10 x the slower of
# ArcadeDB's and the median engine's pass-1 median for that cell)), so no ArcadeDB arm is ever censored by it. And an arm
# censored at a smaller size is censored at every larger one of the same lane, workload and class: it is not run there,
# and its overlay at a size where its lane cell was censored is not run either.
declare -A CENSORED_AT
cap_rule_skip() {  # <label> <key>: true (and says so) when the arm was already censored in this stage
  local at=${CENSORED_AT[$2]:-}
  [ -n "$at" ] || return 1
  say "$ID: $1 not run: censored at $at, so censored here too (cap rule, DECISIONS #188)"
  return 0
}
cap_rule_note() {  # <key> <scale>: after a failed rep 1, remember a TIMEOUT (not another failure) for the larger sizes
  grep -E '^\\s+\\[[0-9]+/[0-9]+\\] ' "$S" | tail -1 | grep -q -- '-> timeout_after_' && CENSORED_AT[$1]=${CENSORED_AT[$1]:-$2}
  return 0
}
'''
changes = []
for f in sorted((D / "live").glob("qP*.sh")):
    s = f.read_text(); orig = s
    def cap_sub(m):
        lane, scale, wl, strict, sc2, cap = m.group(1), m.group(2), m.group(3), m.group(4), m.group(5), int(m.group(6))
        r = rule((lane, scale, wl, "_dstrict" if strict else ""))
        new = cap if r is None else min(cap, r)
        changes.append(f"{f.name} {lane}/{scale}/{wl}{' strict' if strict else ''}: {cap} -> {new}" + ("" if r is not None else " (no reference)"))
        return m.group(0)[: m.start(6) - m.start(0)] + str(new) + m.group(0)[m.end(6) - m.start(0):]
    s = re.sub(r'run_cell "([a-z0-9]+)/([a-z0-9_]+)/\$BE/([a-z_0-9]+)( strict)?" ([a-z0-9_]+) (\d+)', cap_sub, s)
    # helpers, once, before run_overlay (every stage defines run_overlay before run_cell)
    a = "run_overlay() {  # <label>"
    assert s.count(a) == 1, f.name; s = s.replace(a, HELPERS.lstrip("\n") + "\n" + a)
    # run_overlay: skipped when its arm's lane cell at this or a smaller size was censored
    a = "  local olast=$(( oreps < LAST_REP ? oreps : LAST_REP ))\n"
    assert s.count(a) == 1, f.name; s = s.replace(a, a + '  cap_rule_skip "$label" "$be|$wl|" && return 0\n')
    # run_cell: skip when censored at a smaller size; remember a timeout of rep 1
    a = "  local dur=${7:-}\n"
    assert s.count(a) == 1, f.name; s = s.replace(a, a + '  cap_rule_skip "$label" "$be|$wl|$dur" && return 0\n')
    a = '    say "$ID: $label rep 1 failed, not repeating it"\n'
    assert s.count(a) == 1, f.name; s = s.replace(a, '    cap_rule_note "$be|$wl|$dur" "$scale"\n' + a)
    (D / "new" / f.name).write_text(s)
print("\n".join(changes))
