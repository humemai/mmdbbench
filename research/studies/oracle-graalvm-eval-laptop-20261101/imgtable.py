#!/usr/bin/env python3
"""REMOVE WHEN: the oracle-graalvm-eval-laptop study is finished. imgtable.py: the shared image table of score.py (OUT=ab) and score_x.py (OUT=vec, OUT=wb). stdlib only; imported by explicit path (python -I does not put the script folder on sys.path).
table(img_dir, arms, cache_path) -> markdown lines. Everything is read at report time from img/<arm>/info.txt and the image FILE itself, never from an older table (the native-opt score's image table was stale, the old pin's builds):
  raw size   = os.stat of img/<arm>/libarcadedb.so (bytes and MiB);
  deflated   = the size a wheel would store: zipfile.ZIP_DEFLATED, default level, one member holding the file (computed here, never in a timed run; cached per sha256 in cache_path so a rescore does not recompress);
  generation = image_generation / build_s of img/<arm>/info.txt (the build record; '-' when the record has none, as the copied native-opt reference has not);
  GraalVM    = the version string found inside the image bytes (regex on the file), next to the info.txt line; a mismatch is printed as MISMATCH.
Ratios against A (CE -O3) and, when arm C (CE -O2) is present, against C."""
import hashlib, io, json, os, re, zipfile

VER = re.compile(rb"(?:Oracle )?GraalVM [^\x00(]{3,40}\([^)\x00]{0,60}gc[^)\x00]{0,60}\)")


def _read(p):
    d = {}
    try:
        for l in open(p, errors="replace"):
            if "=" in l: k, v = l.rstrip("\n").split("=", 1); d[k] = v
    except OSError: pass
    return d


def _facts(img, a, cache):
    f = os.path.join(img, a, "libarcadedb.so")
    if not os.path.isfile(f): return None
    raw = open(f, "rb").read(); sha = hashlib.sha256(raw).hexdigest(); m = VER.search(raw); ver = m.group(0).decode("latin-1") if m else "?"
    z = cache.get(sha)
    if z is None:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf: zf.writestr("arcadedb/_native/libarcadedb.so", raw)
        z = len(buf.getvalue()); cache[sha] = z
    info = _read(os.path.join(img, a, "info.txt")); gen = info.get("build_s", "").strip()
    return {"size": len(raw), "z": z, "sha": sha, "ver": ver, "ver_info": info.get("version", ""), "gen": float(gen) if gen else None, "gen_txt": info.get("image_generation", "")}


def table(img, arms, cache_path=None):
    cache = {}
    if cache_path and os.path.exists(cache_path):
        try: cache = json.load(open(cache_path))
        except Exception: cache = {}
    fx = {a: _facts(img, a, cache) for a in arms}
    if cache_path:
        try: json.dump(cache, open(cache_path, "w"))
        except OSError: pass
    ref = [r for r in ("A", "C") if fx.get(r)]
    def rt(a, key, r):
        x, y = fx.get(a), fx.get(r)
        return "-" if not (x and y and x.get(key) and y.get(key)) else "%.3f" % (x[key] / y[key])
    hdr = ["arm", "raw bytes", "raw MiB", "deflated bytes (wheel)", "deflated MiB"] + [f"raw/{r}" for r in ref] + [f"deflated/{r}" for r in ref] + ["image generation s"] + [f"gen/{r}" for r in ref] + ["GraalVM version string in the image", "sha256"]
    out = ["| " + " | ".join(hdr) + " |", "|" + "---|" * len(hdr)]
    for a in arms:
        x = fx.get(a)
        if not x:
            sk = os.path.join(img, a, "SKIP")
            out.append(f"| {a} | " + (f"SKIPPED: {open(sk).readline().strip()}" if os.path.exists(sk) else "no image") + " |" + " |" * (len(hdr) - 2)); continue
        mism = "" if not x["ver_info"] or x["ver_info"].strip() == x["ver"] else f" (MISMATCH: info.txt says '{x['ver_info'].strip()}')"
        row = [a, f"{x['size']}", "%.1f" % (x["size"] / 1048576), f"{x['z']}", "%.1f" % (x["z"] / 1048576)] + [rt(a, "size", r) for r in ref] + [rt(a, "z", r) for r in ref]
        row += [("%.0f" % x["gen"]) if x["gen"] is not None else ("- (" + x["gen_txt"] + ")" if x["gen_txt"] else "-")] + [rt(a, "gen", r) for r in ref] + [x["ver"] + mism, x["sha"][:12]]
        out.append("| " + " | ".join(row) + " |")
    return out
