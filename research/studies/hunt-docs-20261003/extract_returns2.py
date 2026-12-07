import json,re,base64
n=0
with open('returns2.tsv','w') as f:
    for l in open('blocks.jsonl'):
        b=json.loads(l)
        if b['lang']!='cypher': continue
        lines=b['body'].split('\n'); cur=[]; i=0
        while i<len(lines):
            ln=lines[i]
            if not ln.strip(): cur=[]; i+=1; continue
            m=re.match(r'^\s*//\s*(Returns?|Result|Output|Yields?)\b[:\s]*(.*)$',ln,re.I)
            if m and cur:
                exp=m.group(2); j=i+1
                while j<len(lines) and re.match(r'^\s*//\s{2,}',lines[j]): exp+=' '+lines[j].strip()[2:].strip(); j+=1
                st='\n'.join(cur)
                if re.match(r'^\s*(RETURN|WITH|UNWIND)\b',st):
                    f.write('\t'.join([b['page'],str(b['line']+i),'opencypher',base64.b64encode(st.encode()).decode(),base64.b64encode(exp.encode()).decode()])+'\n'); n+=1
                cur=[]; i=j; continue
            if ln.strip().startswith('//'): i+=1; continue
            cur.append(ln); i+=1
print(n)
