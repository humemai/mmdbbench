import sys,os,json,shutil,subprocess,math,tempfile
K=sys.argv[1]; S=tempfile.mkdtemp(dir=sys.argv[2])
rows=[l.rstrip('\n').split('\t') for l in open(K+'/arms.tsv') if not l.startswith('#')]
kit=S+'/kit'; os.makedirs(kit)
for f in ('arms.tsv','stages.tsv'): shutil.copy(K+'/'+f,kit)
open(kit+'/arms.lock','w').write(''.join(f'{r[0]}\t{r[2]}\tx\n' for r in rows))
pos={r[0]:int(r[1]) for r in rows}
def scen(name,steps,aa=1.0,maxrun=80):
    out=S+'/'+name; os.makedirs(out); ran=[]
    for i in range(maxrun):
        line=subprocess.run([sys.executable,'-I',K+'/plan.py',kit,out],capture_output=True,text=True,check=True).stdout.strip()
        if line=='DONE': break
        _,st,ref,test=line.split(); ran.append(st)
        r=aa if st=='aa' else math.prod([v for p,v in steps.items() if pos[ref]<p<=pos[test]] or [1.0])
        d=out+'/'+st; os.makedirs(d)
        pr={'n':12,'ratio':r,'lo':r-0.012,'hi':r+0.012,'weak':False}
        json.dump({'ref':ref,'test':test,'primary':pr,'figures':{'MATCH geomean3':pr},'answers_differ':[]},open(d+'/result.json','w')); open(d+'/done','w').close()
    txt=open(out+'/SUMMARY.md').read()
    print(f'--- {name}: {len(ran)} stages: {" ".join(ran)}')
    print('\n'.join(l[:230] for l in txt.split('## Verdict lines')[1].split('## Stages')[0].strip().splitlines()))
scen('one-exact',{767:1.062})
scen('one-hidden',{500:1.062})
scen('two',{309:1.031,1040:1.032})
scen('spread',{40:1.012,200:1.012,400:1.012,700:1.012,900:1.012})
scen('none',{})
scen('badaa',{767:1.06},aa=1.03)
