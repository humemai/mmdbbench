#!/usr/bin/env python3
"""mkwheel.py OUT.whl JRE_DIR [extra_dir=pkgsubdir ...]  : base wheel tree w0 with its jre replaced (+ extra files)"""
import sys, os, zipfile, hashlib, base64, shutil, stat
S=os.path.dirname(os.path.abspath(__file__))
out, jre = sys.argv[1], sys.argv[2]
extras=[a.split("=",1) for a in sys.argv[3:]]
base=S+"/w0"; pkg="arcadedb_embedded"
files=[]  # (arcname, path)
for root,_,fs in os.walk(base):
    for f in fs:
        p=os.path.join(root,f); a=os.path.relpath(p,base)
        if a.startswith(pkg+"/jre/") or a.endswith("RECORD"): continue
        files.append((a,p))
for root,_,fs in os.walk(jre):
    for f in fs:
        p=os.path.join(root,f); files.append((pkg+"/jre/"+os.path.relpath(p,jre),p))
for src,sub in extras:
    if os.path.isfile(src): files.append((pkg+"/"+sub,src)); continue
    for root,_,fs in os.walk(src):
        for f in fs:
            p=os.path.join(root,f); files.append((pkg+"/"+sub+"/"+os.path.relpath(p,src),p))
di=[d for d in os.listdir(base) if d.endswith(".dist-info")][0]
rec=[]
with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for a,p in sorted(files):
        data=open(p,"rb").read(); st=os.stat(p)
        zi=zipfile.ZipInfo(a, date_time=__import__("time").gmtime(st.st_mtime)[:6])
        zi.external_attr=(stat.S_IMODE(st.st_mode)|0o100000)<<16; zi.compress_type=zipfile.ZIP_DEFLATED
        z.writestr(zi,data,compresslevel=9)
        rec.append(f"{a},sha256={base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b'=').decode()},{len(data)}")
    rec.append(f"{di}/RECORD,,")
    z.writestr(di+"/RECORD","\n".join(rec)+"\n")
print(out, round(os.path.getsize(out)/1e6,1),"MB wheel")
