import sys,re
tot=0; fs=0; byname={}
keys=["getFreeSpaceInPage","getRecordPositionInPage","contentEndOffset","getAvailableSpaceInPage","findAvailableSpace","createRecordInternal","isDeletedInTransaction","commit","LocalBucket.deleteRecord"]
c={k:0 for k in keys}; selfgf=0
for line in open(sys.argv[1]):
    st,_,n=line.rstrip().rpartition(' '); n=int(n)
    if not st.startswith('[main'): continue
    tot+=n
    fr=st.split(';')
    for k in keys:
        if any(k in f for f in fr): c[k]+=n
    # self time of leaf inside getFreeSpaceInPage subtree: leaf frame
    if any('getFreeSpaceInPage' in f for f in fr):
        leaf=fr[-1]; byname[leaf]=byname.get(leaf,0)+n
print("main-thread samples=%d"%tot)
for k in keys: print("  %-28s %6d  %5.1f%%"%(k,c[k],100.0*c[k]/max(tot,1)))
print("  leaves under getFreeSpaceInPage:", ", ".join("%s=%d"%(k,v) for k,v in sorted(byname.items(),key=lambda x:-x[1])[:6]))
