import json,sys,re
f=sys.argv[1]; pat=sys.argv[2] if len(sys.argv)>2 else ''
mode=sys.argv[3] if len(sys.argv)>3 else 'fail'
for l in open(f):
    o=json.loads(l)
    if not re.search(pat,o['page']): continue
    if mode=='fail' and o['ok']: continue
    if o['kind']!='ok' and mode=='fail': continue
    print(f"{o['page'].split('/')[-1]}:{o['line']} [{o['lang']}] {o['stmt'][:160]!r}")
    print('   ->', o.get('exc'), (o.get('msg') or o.get('result') or '')[:260].replace('\n','|'), o.get('auto',''))
