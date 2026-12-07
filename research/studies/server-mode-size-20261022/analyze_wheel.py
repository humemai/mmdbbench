#!/usr/bin/env python3
"""analyze_wheel.py WHEEL OUT.json: classify every jar in arcadedb_embedded/jars of the wheel as core embedded or server-mode-only.
Method: constant-pool class references of every class file (Class entries plus L...; types in NameAndType descriptors), a class-level
closure, and META-INF/services providers (a provider is reached when its service interface is). Core roots = all classes of
arcadedb-engine, arcadedb-integration and the python bridge jar. Server roots = arcadedb-server, -studio, -postgresw, -redisw, -bolt,
-graphql, -mcp, -console, -network. core: reached from the core roots; server-only: reached only from the server roots;
unreached: no static path from either (needs a manual note). Sizes: compressed = the jar's entry in the wheel, uncompressed = file size."""
import io, json, re, struct, sys, zipfile, collections

def refs(data):
    """class names a class file refers to (internal form)"""
    if data[:4] != b"\xca\xfe\xba\xbe": return set()
    n = struct.unpack(">H", data[8:10])[0]; i = 10; utf = {}; cls = []; nat = []; strs = []; k = 1
    while k < n:
        t = data[i]
        if t == 1:
            l = struct.unpack(">H", data[i+1:i+3])[0]; utf[k] = data[i+3:i+3+l]; i += 3 + l
        elif t in (3, 4): i += 5
        elif t in (5, 6): i += 9; k += 1
        elif t == 7: cls.append(struct.unpack(">H", data[i+1:i+3])[0]); i += 3
        elif t in (8, 16, 19, 20): i += 3
        elif t in (9, 10, 11, 17, 18): i += 5
        elif t == 12: nat.append(struct.unpack(">H", data[i+3:i+5])[0]); i += 5
        elif t == 15: i += 4
        else: raise ValueError(t)
        k += 1
    out = set()
    for c in cls:
        s = utf.get(struct.unpack(">H", data[0:2])[0] if False else c)  # placeholder, replaced below
    return out

def parse(data):
    """(this_name, refs) with the real name_index lookup"""
    if data[:4] != b"\xca\xfe\xba\xbe": return None, set()
    n = struct.unpack(">H", data[8:10])[0]; i = 10; utf = {}; cls = []; nat = []; strs = []; k = 1
    while k < n:
        t = data[i]
        if t == 1:
            l = struct.unpack(">H", data[i+1:i+3])[0]; utf[k] = data[i+3:i+3+l]; i += 3 + l
        elif t in (3, 4): i += 5
        elif t in (5, 6): i += 9; k += 1
        elif t == 7: cls.append(struct.unpack(">H", data[i+1:i+3])[0]); i += 3
        elif t == 8: strs.append(struct.unpack(">H", data[i+1:i+3])[0]); i += 3
        elif t in (16, 19, 20): i += 3
        elif t in (9, 10, 11, 17, 18): i += 5
        elif t == 12: nat.append(struct.unpack(">H", data[i+3:i+5])[0]); i += 5
        elif t == 15: i += 4
        else: raise ValueError(t)
        k += 1
    out = set()
    for sidx in strs:  # class names held in string constants (Class.forName by name)
        m = re.fullmatch(rb"([a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+\.[A-Z][A-Za-z0-9_$]*)", utf.get(sidx, b""))
        if m: out.add(m.group(1).decode().replace(".", "/"))
    for c in cls:
        s = utf.get(c, b"").decode("utf-8", "replace").lstrip("[")
        if s.startswith("L") and s.endswith(";"): s = s[1:-1]
        if s: out.add(s)
    for d in nat:
        for m in re.finditer(rb"L([A-Za-z0-9_/$.]+);", utf.get(d, b"")):
            out.add(m.group(1).decode())
    return None, out

wheel, outp = sys.argv[1], sys.argv[2]
zw = zipfile.ZipFile(wheel)
jars = {}  # name -> dict
for zi in zw.infolist():
    if "/jars/" in zi.filename and zi.filename.endswith(".jar"):
        jars[zi.filename.rsplit("/", 1)[1]] = {"compressed": zi.compress_size, "uncompressed": zi.file_size, "data": zw.read(zi)}
cls_jar = collections.defaultdict(list); cls_refs = {}; cls_size = {}; services = []  # (jar, iface, [providers])
for jn, j in jars.items():
    z = zipfile.ZipFile(io.BytesIO(j.pop("data")))
    j["classes"] = 0; j["class_bytes"] = 0
    for zi in z.infolist():
        f = zi.filename
        if f.endswith(".class") and not f.endswith("module-info.class"):
            name = re.sub(r"^META-INF/versions/\d+/", "", f)[:-6]
            _, r = parse(z.read(zi))
            key = (jn, name)
            cls_refs[key] = cls_refs.get(key, set()) | r; cls_size[key] = cls_size.get(key, 0) + zi.file_size
            if jn not in cls_jar[name]: cls_jar[name].append(jn)
            j["classes"] += 1; j["class_bytes"] += zi.file_size
        elif f.startswith("META-INF/services/") and not f.endswith("/"):
            prov = [l.split("#")[0].strip().replace(".", "/") for l in z.read(zi).decode("utf-8", "replace").splitlines()]
            services.append((jn, f.rsplit("/", 1)[1].replace(".", "/"), [p for p in prov if p]))

def closure(root_jars):
    seen = set(); todo = [k for k in cls_refs if k[0] in root_jars]
    while todo:
        k = todo.pop()
        if k in seen: continue
        seen.add(k)
        for r in cls_refs.get(k, ()):
            for jn in cls_jar.get(r, ()):
                if (jn, r) not in seen: todo.append((jn, r))
        # providers whose service interface is now reached
        for sj, iface, provs in services:
            if k[1] == iface:
                for p in provs:
                    for jn in cls_jar.get(p, ()):
                        todo.append((jn, p))
    return seen

def pick(prefixes): return {n for n in jars if any(n.startswith(p) for p in prefixes)}
core_roots = pick(["arcadedb-engine-", "arcadedb-integration-", "arcadedb-python-bridge"])
server_roots = pick(["arcadedb-server-", "arcadedb-studio-", "arcadedb-postgresw-", "arcadedb-redisw-", "arcadedb-bolt-", "arcadedb-graphql-", "arcadedb-mcp-", "arcadedb-console-", "arcadedb-network-"])
core = closure(core_roots); server = closure(server_roots)
rows = []
for jn, j in sorted(jars.items()):
    cb = sum(cls_size[k] for k in core if k[0] == jn); sb = sum(cls_size[k] for k in server if k[0] == jn)
    allb = j["class_bytes"] or 1
    if jn in core_roots: klass = "core"
    elif cb: klass = "core"
    elif sb: klass = "server-only"
    else: klass = "unreached"
    mixed = jn in server_roots and cb > 0 and cb < 0.5 * allb
    rows.append({"jar": jn, "compressed": j["compressed"], "uncompressed": j["uncompressed"], "classes": j["classes"], "class": klass,
                 "core_reached_pct": round(100 * cb / allb, 1), "server_reached_pct": round(100 * sb / allb, 1),
                 "mixed": mixed, "server_root": jn in server_roots, "core_root": jn in core_roots})
json.dump({"wheel": wheel, "wheel_bytes": __import__("os").path.getsize(wheel), "rows": rows,
           "services": [(a, b, c) for a, b, c in services if b.startswith("com/arcadedb") or "slf4j" in b or "lucene" in b.lower()],
           "entries": [{"name": zi.filename, "compressed": zi.compress_size, "uncompressed": zi.file_size} for zi in zw.infolist()]},
          open(outp, "w"), indent=1)
for r in rows: print(f"{r['class']:11s} {r['jar']:52s} {r['compressed']:>10d} core%={r['core_reached_pct']:5.1f} srv%={r['server_reached_pct']:5.1f}{' MIXED' if r['mixed'] else ''}")
