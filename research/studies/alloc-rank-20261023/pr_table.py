#!/usr/bin/env python3
"""pr_table.py BRANCH PHASE,PHASE...: markdown rows of exact B/unit, main vs branch, from out-pr-main/phases.tsv and out-pr-BRANCH/phases.tsv (alloc-rank-20261023, 2026-10-23)."""
import sys
def load(d):
    return {l.split('\t')[0]: (int(l.split('\t')[3]), int(l.split('\t')[4])) for l in open(f'{d}/phases.tsv') if l.strip()}
m, b = load('out-pr-main'), load(f'out-pr-{sys.argv[1]}')
unit = {'docs':'B per inserted row','graph':'B per vertex or edge','reads_point':'B per point query','reads_expand':'B per expand query','reads_scan':'B per scanned row','vec_load':'B per vector loaded','vec_build':'B per vector indexed','vec_search':'B per search'}
print('| phase | unit | main | this branch | change |\n|---|---|---|---|---|')
for p in sys.argv[2].split(','):
    x, y = m[p][0]/m[p][1], b[p][0]/b[p][1]
    print(f'| {p} | {unit[p]} | {x:,.0f} | {y:,.0f} | {100*(y-x)/x:+.1f}% |')
