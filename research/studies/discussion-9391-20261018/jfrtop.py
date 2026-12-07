import sys,re,collections,datetime
f,start=sys.argv[1],sys.argv[2]   # start ISO instant
st=datetime.datetime.fromisoformat(start.replace('Z','+00:00')).time()
txt=open(f).read()
evs=txt.split('jdk.ExecutionSample')[1:]
top=collections.Counter();inc=collections.Counter();n=0
for e in evs:
    m=re.search(r'startTime = (\d+):(\d+):(\d+)\.(\d+)',e)
    t=datetime.time(int(m[1]),int(m[2]),int(m[3]),int(m[4])*1000)
    if t<st: continue
    fr=re.findall(r'^\s+([\w.$<>]+)\(.*?\)\s+line:',e.split('stackTrace = [')[1].split(']')[0],re.M)
    if not fr: continue
    n+=1;top[fr[0]]+=1
    for x in set(fr):inc[x]+=1
print('samples',n)
print('TOP SELF FRAMES');[print(f'{c/n*100:5.1f}% {k}') for k,c in top.most_common(14)]
print('TOP INCLUSIVE (com.arcadedb)');[print(f'{c/n*100:5.1f}% {k}') for k,c in inc.most_common(80) if k.startswith('com.arcadedb')][:0]
k=0
for x,c in inc.most_common(400):
    if x.startswith('com.arcadedb') and k<22: print(f'{c/n*100:5.1f}% {x}');k+=1
