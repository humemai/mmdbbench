import sys,re,subprocess,json
# share of ObjectAllocationSample weight whose stack holds LSMTreeIndexMutable.get, split by top frame
out=open(sys.argv[1]).read(); out=out[out.index('{\n'):] if '{\n' in out else out
ev=json.loads(out)['recording']['events']
tot=0;get=0;rid=0;by={}
for e in ev:
    v=e['values'];w=v['weight'];tot+=w
    fr=v['stackTrace']['frames'] if v.get('stackTrace') else []
    names=[f['method']['type']['name'].replace('/','.')+'.'+f['method']['name'] for f in fr]
    if any(n=='com.arcadedb.index.lsm.LSMTreeIndexMutable.get' for n in names):
        get+=w
        k=names[0]; by[k]=by.get(k,0)+w
        if names[0].startswith('com.arcadedb.utility.RidHashSet'): rid+=w
print('total sampled weight %d'%tot)
print('under LSMTreeIndexMutable.get: %.1f%%  of which RidHashSet (init/allocate): %.1f%%'%(100*get/tot,100*rid/tot))
for k,w in sorted(by.items(),key=lambda x:-x[1])[:6]: print('  %5.1f%%  %s'%(100*w/tot,k))
