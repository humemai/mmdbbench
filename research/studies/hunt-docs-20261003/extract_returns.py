import json,re,base64
rx=re.compile(r'^\s*((?:RETURN|SELECT|WITH|UNWIND)\b.*?)\s*(?://|--)\s*(?:Returns?|Result|=>|->)\s*:?\s*(.+?)\s*$', re.I)
n=0
with open('returns.tsv','w') as f:
    for l in open('blocks.jsonl'):
        b=json.loads(l)
        if b['lang'] not in ('cypher','sql'): continue
        for i,ln in enumerate(b['body'].split('\n')):
            m=rx.match(ln)
            if m:
                lang='opencypher' if b['lang']=='cypher' else 'sql'
                f.write('\t'.join([b['page'],str(b['line']+i),lang,base64.b64encode(m.group(1).encode()).decode(),base64.b64encode(m.group(2).encode()).decode()])+'\n'); n+=1
print(n)
