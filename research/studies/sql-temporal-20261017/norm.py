import re
TS = re.compile(r"^(-?\d{4,})-(\d\d)-(\d\d)(?:[T ](\d\d):(\d\d)(?::(\d\d)(?:\.(\d+))?)?)?(?:\[Date\])?$")
def norm(v):
    if isinstance(v, str):
        w = v
        for p in ("#LocalDate:", "#LocalDateTime:"): w = w[len(p):] if w.startswith(p) else w
        m = TS.match(w)
        if m:
            y, mo, d, h, mi, s, fr = m.groups()
            if h is None: return ("d", f"{y}-{mo}-{d}")
            return ("t", f"{y}-{mo}-{d} {h}:{mi}:{s or '00'}" + ("." + fr.rstrip("0") if fr and fr.rstrip("0") else ""))
        return ("s", v)
    if isinstance(v, bool): return ("n", int(v))
    if isinstance(v, (int, float)): return ("n", float(v) if isinstance(v, float) and not v.is_integer() else int(v))
    if v is None: return None
    return ("?", repr(v))
