# REMOVE WHEN: see run-decl.sh. classify_decl.py VARIANT: the differing cases of out-decl/np.VARIANT against np.plain, split into those whose
# query writes a relationship property (a lightweight type refuses it: expected) and the rest (each printed in full).
import json, re, sys
exec(open('compare_decl.py').read().split('base = {')[0])   # strip(), ms(), errc()
P = {r['id']: r for r in map(json.loads, open('out-decl/np.plain.arc.jsonl'))}; D = {r['id']: r for r in map(json.loads, open(f'out-decl/np.{sys.argv[1]}.arc.jsonl'))}
C = {c['id']: c for c in map(json.loads, open('out-decl/w1-noprop.jsonl'))}
RELPROP = re.compile(r'\[\w*(:\w+)?\s*\{|SET\s+r\d?\b|SET [^R]*\br\d?\.\w+\s*=|\br\d?\s*\+=|REMOVE\s+r\d?\.|SET\s+\w+\s*=\s*properties\(r')
exp = rest = 0
for cid, d in D.items():
    b = P[cid]; diff = errc(b) != errc(d) or (b.get('ok') and ms(b.get('rows')) != ms(d.get('rows'))) or ms(b.get('nodes')) != ms(d.get('nodes')) or ms(b.get('rels')) != ms(d.get('rels')) or ms(d.get('rels_in')) != ms(b.get('rels'))
    if not diff: continue
    q = C[cid]['q']
    if RELPROP.search(q) and not d.get('ok'): exp += 1; continue
    rest += 1
    print(f'\n## {cid} [{C[cid]["tmpl"]}]\nsetup: {C[cid]["setup"]}\nq: {q}\nplain: {errc(b)} rows={ms(b.get("rows"))[:3]}\n  rels={ms(b.get("rels"))}\ndecl:  {errc(d)} rows={ms(d.get("rows"))[:3]} err={str(d.get("err"))[:200]}\n  rels={ms(d.get("rels"))}\n  rels_in={ms(d.get("rels_in"))}')
print(f'\nSUMMARY {sys.argv[1]}: {exp} refused relationship-property writes (expected), {rest} other differences')
