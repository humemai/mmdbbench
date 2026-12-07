import json, collections, re, importlib.util, sys
spec=importlib.util.spec_from_file_location('cmp','cmp.py'); cmp=importlib.util.module_from_spec(spec); spec.loader.exec_module(cmp)
def load(p): return {json.loads(l)['id']: json.loads(l)['res'] for l in open(p) if l.strip()}
def bucket(q, a, b, c):
    t=q['q']; ea=a.get('err',''); eb=b.get('err','')
    if 'Single node pattern' in ea: return 'D5 parenthesized literal (parse error)'
    if 'Pattern expressions are not allowed' in ea: return 'R pattern expression in RETURN (intentional error)'
    if 'Mixing label expression symbols' in eb: return 'R Neo4j rejects mixed label syntax'
    if re.search(r':!|:%|!R|!S', t): return 'D2 label expressions'
    if 'allShortestPaths' in t: return 'D6 allShortestPaths'
    if re.search(r'CASE n\.tags WHEN', t): return 'D7 simple CASE list'
    if re.search(r'\)-\[r\]-\(b\) RETURN a\.id AS a, count\(\*\)|OPTIONAL MATCH \(a\)--\(b\) WITH a, count\(b\)|COUNT \{ \(a\)-\[:R\]-\(\) \}', t): return 'D9 self-loop counts'
    if 'DeleteConnectedNode' in ea: return 'D8 delete (r, n) / R delete connected node (Neo4j checks at commit, harness rolled back)'
    if '\U0001F600' in t: return 'D10 code units'
    if re.search(r'toString\((datetime|localdatetime|time|datetime\.truncate)', t): return 'R temporal string format'
    if re.search(r"0x1F|' true '|9223372036854775808'|valueType|exists\(\{a", t): return 'R implementation-defined function'
    if 'percentileCont' in t: return 'R percentileCont int/float'
    if '9223372036854775807, 1' in t: return 'dup #8974 sum overflow'
    if 'shortestPath((a)-[*0..]-(a))' in t: return 'R shortestPath same endpoints (Neo4j error)'
    if '5001, l: [1, 2.5]' in t: return 'R Neo4j coerces mixed list'
    if 'LIMIT 3 CREATE' in t: return 'R LIMIT without ORDER BY'
    if c=='numtype': return 'R grouping representative 2 vs 2.0'
    if re.search(r'n\.f', t) and 'NaN' in json.dumps(a): return 'R NaN distinct/grouping'
    return 'UNEXPLAINED'
rounds={'s1':['plain'],'s2':['plain','idx','idxpre','gav'],'s3':['plain','gav'],'s4':['plain','idxpre','gav'],'s5':['plain'],'t1':['plain','idxpre','gav'],'t2':['plain','idx','gav'],'t3':['plain','gav'],'t4':['plain','gav'],'t5':['plain','gav']}
tot=collections.Counter(); unexpl=[]
for r,modes in rounds.items():
    qs=[json.loads(l) for l in open(f'rounds/{r}/all.jsonl') if l.strip()]
    nb=load(f'out/{r}-neo4j.jsonl'); pl=load(f'out/{r}-plain.jsonl')
    for m in modes:
        a=load(f'out/{r}-{m}.jsonl')
        for q in qs:
            k=q['id']
            c=cmp.compare(q,a[k],nb[k])
            if c is None: continue
            if m!='plain' and cmp.compare(q,a[k],pl[k]) is None: continue  # same as plain: already counted
            bk=bucket(q,a[k],nb[k],c) if m=='plain' else ('D1 GAV far-node map' if m=='gav' and re.search(r'\(\w*(:[\w|&!%:]*)? \{', q['q']) else ('D3 index-first int/float' if m=='idxpre' and ('3.0' in q['q'] or '$p' in q['q']) else ('D4/write coercion after inferred type' if m=='idx' else 'UNEXPLAINED-'+m)))
            if m=='idxpre' and 'LIMIT 3 CREATE' in q['q']: bk='R LIMIT without ORDER BY'
            tot[bk]+=1
            if bk.startswith('UNEXPLAINED'): unexpl.append((r,m,k,q['q'][:160]))
for k,v in sorted(tot.items()): print(f'{v:5d}  {k}')
print('unexplained:', len(unexpl))
for u in unexpl[:40]: print(u)
