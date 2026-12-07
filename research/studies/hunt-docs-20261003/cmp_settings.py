import re,os
cfg={}
for l in open(os.path.expanduser('~/build-scratch/hunt-docs/out/config-b22b.tsv')):
    n,k,t,d,h=l.rstrip('\n').split('\t')
    cfg[k.replace('arcadedb.','',1)]=(n,t,d,h)
rows=[]
for ln,l in enumerate(open(os.path.expanduser('~/build-scratch/arcadedb-docs-wt/src/main/asciidoc/reference/settings.adoc')),1):
    if l.startswith('|`') :
        parts=re.split(r'(?<!\\)\|',l.rstrip('\n'))
        if len(parts)>=5:
            rows.append((ln,parts[1].strip('` '),parts[2],parts[3].strip(),parts[4].strip()))
print(len(rows),'doc rows')
miss=[r for r in rows if r[1] not in cfg]
print('documented not in enum (%d):'%len(miss));
for r in miss: print('  ',r[0],r[1])
doc=set(r[1] for r in rows)
print('enum not documented:',[k for k in cfg if k not in doc and cfg[k][3]=='false'])
print('--- default/type mismatches')
for ln,k,desc,t,d in rows:
    if k in cfg:
        n,ct,cd,h=cfg[k]
        if t!=ct or (d.strip('` ')!=cd and not (d=='' and cd=='null')):
            print(ln,k,'doc:',t,repr(d),'| enum:',ct,repr(cd))
