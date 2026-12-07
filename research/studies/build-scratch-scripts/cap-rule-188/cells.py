import json, re, collections, statistics as st, sys
D = sys.argv[1]
rows = [json.loads(l) for f in ('runs_page_d36b4ca3a.jsonl', 'runs_page_417314c18.jsonl') for l in open(f'{D}/{f}') if l.strip()]
backs = sorted({r['backend'] for r in rows} | {'surrealdb_lifecycle'}, key=len, reverse=True)
scales = sorted({str(r.get('scale')) for r in rows} | {'lc10k', 'lc100k', 'lc1m', 'lc10m', 'tpch1', 'tpch10', 'ts100', 'ts1000', 'small', 'deep10m', 'sf1', 'sf10'}, key=len, reverse=True)
lanes = ['lifecycle', 'restart', 'l1tpc', 'l2', 'l3d', 'l3s', 'l4', 'e2', 'e4']
pat = re.compile(r"^\s+\[\d+/\d+\] (\S+) ([\d.]+)s \([^)]*\) -> (\S+)")
cells, unk = [], collections.Counter()
lines = open(f'{D}/STATUS.txt').read().splitlines()[45557:]
stage = None
for ln in lines:
    m = re.search(r"\] (qP\d+) START", ln)
    if m: stage = m.group(1)
    m = pat.match(ln)
    if not m: continue
    name, secs, status = m.group(1), float(m.group(2)), m.group(3)
    lane = next((l for l in lanes if name.startswith(l + '_')), None)
    rest = name[len(lane) + 1:] if lane else name
    be = next((b for b in backs if rest.startswith(b + '_')), None)
    if not lane or not be: unk[name[:40]] += 1; continue
    rest = rest[len(be) + 1:]
    mm = re.match(r"(.*?)_?(" + "|".join(map(re.escape, scales)) + r")_r(\d+)(.*)$", rest)
    if not mm: unk[name[:40]] += 1; continue
    wl, sc, rep, suf = mm.group(1), mm.group(2), int(mm.group(3)), mm.group(4)
    cells.append(dict(stage=stage, lane=lane, be=be, wl=wl, sc=sc, rep=rep, suf=suf, s=secs, ok=status.startswith('ok')))
json.dump(cells, open(f'{D}/cells.json', 'w'))
print(len(cells), 'cell-runs;', sum(unk.values()), 'unparsed', unk.most_common(5))
print('total h', round(sum(c['s'] for c in cells) / 3600, 1), '| arcadedb h', round(sum(c['s'] for c in cells if c['be'].startswith('arcadedb')) / 3600, 1))
