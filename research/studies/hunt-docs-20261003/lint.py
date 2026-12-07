import glob,re
bad=0
for f in sorted(glob.glob('draft-*.md')):
    t=open(f,encoding='utf-8').read()
    body=re.sub(r'<!--.*?-->','',t,flags=re.S)
    prose=re.sub(r'```.*?```','',body,flags=re.S)
    issues=[]
    if not t.startswith('Title: '): issues.append('no Title first line')
    if ', ' in prose or '–' in prose: issues.append('em/en dash in prose')
    if re.search(r'/home/|~/|\.notes|hunt-docs|/tmp/',body): issues.append('local path')
    if re.search(r'\bdraft\b|Ours:|Level:',body): issues.append('internal remark')
    # code-block bytes: java block equals file
    m=re.search(r'```java\n(.*?)\n```',t,flags=re.S)
    if m:
        # find name
        cls=re.search(r'public class (\w+)',m.group(1)).group(1)
        if open('repro/%s.java'%cls,encoding='utf-8').read().rstrip('\n')!=m.group(1): issues.append('java block differs from file '+cls)
    if '<!--' not in t: issues.append('no evidence comment')
    if not t.rstrip().endswith('-->'): issues.append('comment not at the very end')
    if issues: bad+=1; print(f,issues)
print('drafts',len(glob.glob('draft-*.md')),'with issues',bad)
