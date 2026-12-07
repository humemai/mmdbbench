"""Page-level probe of the native library's mappings (standard library only).

usage: smapsprobe.py MODE DBDIR      MODE is cum (never clears) or delta (clears the referenced bits after each checkpoint)

One process: checkpoints after the interpreter start, after `import arcadedb`, after the library is loaded and the isolate exists (only when
`import` did not do that), after `arcadedb.create_database`, after the workload (create a vertex type, insert 1,000 rows of about 100 bytes in
one transaction, one count(*), close). At each checkpoint it reads /proc/self/smaps and /proc/self/pagemap (the present bit, bit 61 file-page
or shared-anon, bit 56 exclusive) for every mapping of libarcadedb.so and maps each page to the ELF section that holds it (parsed from the
section headers, by file offset). Prints one JSON line.
"""
import array
import bisect
import json
import os
import struct
import sys

PAGE = 4096
SHF_ALLOC = 2
SHT_NOBITS = 8
KEYS = ("Size", "Rss", "Pss", "Shared_Clean", "Shared_Dirty", "Private_Clean", "Private_Dirty", "Referenced", "Anonymous", "Swap")


def read_elf(path):
    with open(path, "rb") as f:
        head = f.read(64)
        if head[:4] != b"\x7fELF" or head[4] != 2 or head[5] != 1:
            raise SystemExit("not a little-endian ELF64 file")
        (_t, _m, _v, _e, e_phoff, e_shoff, _fl, _eh, e_phentsize, e_phnum, e_shentsize, e_shnum, e_shstrndx) = struct.unpack_from("<HHIQQQIHHHHHH", head, 16)
        f.seek(e_shoff)
        sh = f.read(e_shentsize * e_shnum)
        secs = []
        for i in range(e_shnum):
            (n, typ, flags, addr, off, size, _l, _i, _a, _es) = struct.unpack_from("<IIQQQQIIQQ", sh, i * e_shentsize)
            secs.append({"name_off": n, "type": typ, "flags": flags, "addr": addr, "offset": off, "size": size})
        f.seek(secs[e_shstrndx]["offset"])
        strtab = f.read(secs[e_shstrndx]["size"])
        for s in secs:
            s["name"] = strtab[s["name_off"]:strtab.index(b"\0", s["name_off"])].decode() or "(null)"
        f.seek(e_phoff)
        ph = f.read(e_phentsize * e_phnum)
        segs = []
        for i in range(e_phnum):
            (pt, pf, po, pv, _pp, pfs, pms, _pa) = struct.unpack_from("<IIQQQQQQ", ph, i * e_phentsize)
            segs.append({"type": pt, "flags": pf, "offset": po, "vaddr": pv, "filesz": pfs, "memsz": pms})
    return secs, segs


def status():
    d = {}
    for line in open("/proc/self/status"):
        k, _, v = line.partition(":")
        if k in ("VmRSS", "VmHWM", "RssAnon", "RssFile", "RssShmem"):
            d[k] = int(v.split()[0])
    return d


def read_smaps():
    maps = []
    cur = None
    with open("/proc/self/smaps") as f:
        for line in f:
            parts = line.split(None, 5)
            if not parts[0].endswith(":"):
                lo, _, hi = parts[0].partition("-")
                cur = {"start": int(lo, 16), "end": int(hi, 16), "perms": parts[1], "offset": int(parts[2], 16), "path": parts[5].strip() if len(parts) > 5 else ""}
                maps.append(cur)
            elif parts[0][:-1] in KEYS:
                cur[parts[0][:-1]] = int(parts[1])
    return maps


def main():
    mode, dbdir = sys.argv[1], sys.argv[2]
    pm = open("/proc/self/pagemap", "rb", buffering=0)
    state = {"elf": None}

    def pagemap(start, end):
        pm.seek((start // PAGE) * 8)
        a = array.array("Q")
        a.frombytes(pm.read(((end - start) // PAGE) * 8))
        return a

    def snap(label, libpath=None):
        smaps = read_smaps()
        out = {"label": label, "status": status()}
        # whole-process Rss grouped by mapping name (the issue's table)
        grp = {}
        for m in smaps:
            key = os.path.basename(m["path"]) if m["path"].startswith("/") else (m["path"] or "anonymous")
            g = grp.setdefault(key, {"Rss": 0, "Anonymous": 0, "Private_Dirty": 0, "n": 0})
            g["Rss"] += m.get("Rss", 0)
            g["Anonymous"] += m.get("Anonymous", 0)
            g["Private_Dirty"] += m.get("Private_Dirty", 0)
            g["n"] += 1
        out["groups"] = grp
        anon = sorted((m for m in smaps if not m["path"]), key=lambda m: -m.get("Rss", 0))[:6]
        out["top_anon"] = [{"start": hex(m["start"]), "size_kb": m["Size"], "perms": m["perms"], "Rss": m["Rss"], "Referenced": m.get("Referenced", 0)} for m in anon]
        if libpath is not None and state["elf"] is None:
            state["elf"] = read_elf(libpath)
        lib = [m for m in smaps if m["path"].endswith("/libarcadedb.so")]
        if lib and state["elf"]:
            secs, segs = state["elf"]
            fsecs = sorted((s for s in secs if s["flags"] & SHF_ALLOC and s["type"] != SHT_NOBITS and s["size"] > 0), key=lambda s: s["offset"])
            starts = [s["offset"] for s in fsecs]

            def owner(fo):
                a, b = fo, fo + PAGE
                i = bisect.bisect_right(starts, a) - 1
                best, name = 0, "(gap)"
                for j in range(max(i, 0), min(i + 4, len(fsecs))):
                    ov = min(b, fsecs[j]["offset"] + fsecs[j]["size"]) - max(a, fsecs[j]["offset"])
                    if ov > best:
                        best, name = ov, fsecs[j]["name"]
                return name

            nobits = [s["name"] for s in secs if s["flags"] & SHF_ALLOC and s["type"] == SHT_NOBITS and s["size"] > 0]
            last_end = max(m["end"] for m in lib)
            tail = [m for m in smaps if not m["path"] and m["start"] == last_end]  # the anonymous mapping that follows the library (.bss)
            per_sec = {}
            per_map = []
            for m in lib + tail:
                pgs = pagemap(m["start"], m["end"])
                rec = {"start": hex(m["start"]), "size_kb": m["Size"], "perms": m["perms"], "file_offset": m["offset"] if m["path"] else None,
                       "name": "lib" if m["path"] else "tail-anon", "pagemap_present": 0, "pagemap_file": 0, "pagemap_anon": 0, "pagemap_swapped": 0, "pagemap_exclusive": 0,
                       "sections": {}}
                for k in KEYS:
                    rec[k] = m.get(k, 0)
                rec["bits"] = "".join("1" if v >> 63 & 1 else "0" for v in pgs)  # the present bit of every page, for the 64 KiB window analysis
                for idx, v in enumerate(pgs):
                    own = owner(m["offset"] + idx * PAGE) if m["path"] else (nobits[0] if len(nobits) == 1 else "(anon tail)")
                    sec = per_sec.setdefault(own, {"present": 0, "file": 0, "anon": 0, "swapped": 0, "exclusive": 0})
                    rs = rec["sections"].setdefault(own, 0)
                    rec["sections"][own] = rs + 1
                    if v >> 62 & 1:
                        sec["swapped"] += 1
                        rec["pagemap_swapped"] += 1
                    if v >> 63 & 1:
                        sec["present"] += 1
                        rec["pagemap_present"] += 1
                        if v >> 61 & 1:
                            sec["file"] += 1
                            rec["pagemap_file"] += 1
                        else:
                            sec["anon"] += 1
                            rec["pagemap_anon"] += 1
                        if v >> 56 & 1:
                            sec["exclusive"] += 1
                            rec["pagemap_exclusive"] += 1
                per_map.append(rec)
            out["lib_sections"] = per_sec
            out["lib_mappings"] = per_map
        if mode == "delta":
            with open("/proc/self/clear_refs", "w") as f:
                f.write("1")
        return out

    snaps = [snap("start")]
    import arcadedb

    from arcadedb._native import lib as nlib

    libpath = str(nlib.library_path())
    snaps.append(snap("import", libpath))
    snaps[-1]["modules"] = sorted({m.split(".")[0] for m in sys.modules})
    snaps[-1]["module_count"] = len(sys.modules)
    if not nlib.loaded():
        nlib._load()
        snaps.append(snap("isolate", libpath))
    raw = arcadedb.create_database(dbdir + "/adb")
    snaps.append(snap("create", libpath))
    raw.command("sql", "CREATE VERTEX TYPE T")
    raw.command("sql", "CREATE PROPERTY T.k INTEGER")
    with raw.transaction():
        for i in range(1000):
            raw.command("sql", "INSERT INTO T SET k = ?, v = ?", i, "x" * 100)
    n = raw.query("sql", "SELECT count(*) AS n FROM T").to_list()[0]["n"]
    raw.close()
    snaps.append(snap("work", libpath))
    secs, segs = state["elf"]
    print(json.dumps({"mode": mode, "rows": n, "lib_bytes": os.path.getsize(libpath), "version": arcadedb.__version__, "snaps": snaps,
                      "elf_sections": [{k: s[k] for k in ("name", "type", "flags", "addr", "offset", "size")} for s in secs],
                      "elf_segments": segs}))


main()
