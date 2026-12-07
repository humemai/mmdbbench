import re, json, statistics as st
t = open('post3rs_report.md').read()
rows = [[x.strip() for x in l.strip().strip('|').split('|')] for l in t.splitlines() if l.startswith('| ') and 'UPPER BOUND' in l and 'RERUN' in l]
raw = json.loads(t.split('Raw durations used (s): ')[1])
o = ['\n## Break-even saving for the begin()/commit() candidates (noise% x metric us / 100, computed from the table above): the explicit pair must save at least this much per transaction\n',
     '| cell | metric | metric us | noise % | break-even us | n_tx_empty saving us (whole with-transaction, upper bound) | break-even as share of it |\n|---|---|---|---|---|---|---|']
for r in rows:
    be = float(r[9]) * float(r[7]) / 100; sv = float(r[6])
    o.append(f'| {r[0]} | {r[1]} | {r[7]} | {r[9]} | {be:.2f} | {sv:.3f} | {100*be/sv:.0f}% |')
def h(cell, gate=0): return 3 * (st.median(raw[cell]['relaxed']) + gate) / 3600
o.append('\n## Hours sensitivity (3 reps, relaxed only)\n')
base = ['l2/oltp/sf1']; ub = ['l1tpc/oltp/tpch1', 'l1tpc/oltp/tpch10', 'l3d/search/small']
for lab, cells in (('l2 sf1 only (no upper-bound reliance)', base), ('+ l1tpc tpch1', base + ['l1tpc/oltp/tpch1']), ('+ l1tpc tpch1 + l3d small', base + ['l1tpc/oltp/tpch1', 'l3d/search/small']), ('+ all upper-bound cells (as the table above)', base + ub), ('previous + l2 sf10 (update ratio above noise only if its 24.7% noise is throttling)', base + ub + ['l2/oltp/sf10'])):
    a = sum(h(c) for c in cells); n = 3 * len(cells)
    o.append(f'- {lab}: {a:.2f} h from medians with the logged gate medians {sum(h(c, st.median(raw[c]["gate"]) if raw[c]["gate"] else 0) for c in cells):.2f} h; with the post2 runbook mean gate of 151 s per cell-run (FROM the runbook text, not these cells) {a + n*151/3600:.2f} h')
o.append('\nStage ids seen in the log for these cells (native base chain, pass 1/2/3): l2 oltp sf1+sf10 qN01/qN08/qN15; l1tpc tpch1 qN03/qN10/qN17; l3d small qN04/qN11/qN18; l1tpc tpch10 qN05/qN12/qN19. post2 twins (build-only, no one-row timers): qPN01/08/15, qPN03/10/17, qPN04/11/18, qPN05/12/19.')
open('post3rs_report.md', 'a').write('\n'.join(o) + '\n')
print('\n'.join(o))
