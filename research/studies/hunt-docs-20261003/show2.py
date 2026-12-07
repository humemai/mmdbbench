import json,sys,re
f=sys.argv[1]; pat=sys.argv[2]; sl=int(sys.argv[3]) if len(sys.argv)>3 else 150
for l in open(f):
    o=json.loads(l)
    if not re.search(pat,o['page']) or o['ok'] or o['kind']!='ok': continue
    m=(o.get('msg') or '').split(' || ')[0].replace('\n','|')
    print(f"{o['page'].split('/')[-1][:22]}:{o['line']} {o['stmt'][:sl]!r}\n    -> {o.get('exc')}: {m[:sl+60]}")
