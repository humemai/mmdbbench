#!/usr/bin/env python3
"""REMOVE WHEN: the temporal candidates are filed or dropped.
gen.py [OUTDIR] -> OUTDIR/queries.jsonl (seeded, deterministic) and prints counts.

RETURN-only openCypher expressions over date/localtime/time/localdatetime/datetime/duration (constructors from strings and maps, accessors, truncate,
arithmetic, duration.between/inMonths/inDays/inSeconds, comparisons, ORDER BY, min/max, toString) plus a small stored-property set (CREATE then read back).
No clock-dependent function appears: no now(), no zero-argument constructor, no .realtime/.statement/.transaction, no time('..[Zone]') or time({timezone: <named zone>})
(both depend on today's zone rules); the default time zone is UTC in both containers.

Each expression E becomes: scalar result  -> one query  'RETURN E AS v'                                   id eNNNNN.v
                           temporal result-> two queries 'RETURN toString(E) AS v' (id .s) and a type probe (id .k):
                                              ArcadeDB 'RETURN E AS v' (Java class), Neo4j 'RETURN valueType(E) AS v' (field "qn").
Documented normalisations (see compare.py header): INTEGER/FLOAT encodings, the Java-class -> Neo4j valueType mapping for the type probe, row order only with ORDER BY,
error messages ignored. Nothing else is normalised: temporal values are compared as the text of toString() produced by each engine.
Invalid inputs are generated on purpose (Feb 30, week 53 of a 52-week year, offset +18:01, ...): both engines erroring is BOTHERR, ArcadeDB answering is a NOTE.
"""
import json, os, random, sys, collections

R = random.Random(20261017)
Q, SEEN, CNT = [], set(), collections.Counter()
EID = [0]

def P(s): return [l.strip() for l in s.strip().split("\n") if l.strip()]

def emit(tmpl, E, kind, pre="", ordered=False):
    """kind 'S' scalar, 'T' temporal."""
    key = (pre, E, kind)
    if key in SEEN: return
    SEEN.add(key); EID[0] += 1; eid = f"e{EID[0]:05d}"; CNT[tmpl] += 1
    if kind == "S":
        Q.append(dict(id=eid + ".v", tmpl=tmpl, q=f"{pre}RETURN {E} AS v"))
    else:
        Q.append(dict(id=eid + ".s", tmpl=tmpl, q=f"{pre}RETURN toString({E}) AS v"))
        Q.append(dict(id=eid + ".k", tmpl=tmpl, q=f"{pre}RETURN {E} AS v", qn=f"{pre}RETURN valueType({E}) AS v"))

def raw(tmpl, q, ordered=False, write=False):
    k = ("raw", q)
    if k in SEEN: return
    SEEN.add(k); EID[0] += 1; CNT[tmpl] += 1
    d = dict(id=f"r{EID[0]:05d}.v", tmpl=tmpl, q=q)
    if ordered: d["ordered"] = True
    if write: d["write"] = True
    Q.append(d)

def sample(l, k): return R.sample(l, min(k, len(l)))

# ---------------------------------------------------------------- value pools (valid in Neo4j unless the pool name says STR/BAD)
DATE_OK = P("""2024-02-29
2023-02-28
2000-02-29
1900-03-01
2024-12-31
2020-12-31
2021-01-01
2021-01-03
2024-12-30
2026-01-01
2015-12-31
1999-12-31
0000-02-29
0000-12-31
0000-01-01
-0001-12-31
-0001-01-01
-0004-02-29
-0100-03-01
9999-12-31
+10000-01-01
+999999999-12-31
1970-01-01
1969-12-31
1582-10-15
1582-10-04
2100-02-28
2020-W53-7
2024-W01-1
2024-366
2024-04-30
2024-01-31""")
DATE_STR = DATE_OK + P("""2023-02-29
1900-02-29
2100-02-29
2024-04-31
2024-13-01
2024-00-10
2024-01-00
20240229
20240230
2024-02
202402
2024
2024-060
2024060
2023-366
2023-365
2024-000
2024-367
2024-W09-4
2024W094
2024-W09
2024W09
2024-W53-1
2020-W53
2021-W53-1
2021-W52-7
2021-W01-1
2026-W01-4
2020-W00-1
2024-W09-0
2024-W09-8
2015-Q2-60
2015-Q3
2015Q3
2015-Q3-92
2015-Q3-93
2015-Q4-92
2016-Q1-91
2016-Q1-92
-0001-02-29
-4712-01-01
-10000-06-15
-999999999-01-01
+1000000000-01-01
2024-2-29
 2024-02-29
2024-02-29T10:00
2024-02-29T10:00Z
2024-02-29+01:00
2024-02-29[Europe/Paris]
24
abc
""" + "x")
LT_OK = P("""00:00
23:59:59.999999999
12:30:45.123456789
12:30:45.1
00:00:00.000000001
06:07:08.009
12:30
23:59:59""")
LT_STR = LT_OK + P("""23:59
12:30:45.12
12:30:45.123
12:30:45.123456
12:30:45.1234567891
12:30:45,5
123045
1230
12
T12:30
T123045.5
24:00
24:00:00
23:60
23:59:60
25:00
1:30
12:3
12:30:4
12:30Z
12:30+01:00
12:30:45.5+05:30
12:30:45.
12.5
x""")
T_OK = P("""12:30:45.123456789+01:00
00:00Z
23:59:59.999999999-12:00
12:30+05:45
12:30:45-00:30
12:30+14:00
12:30-18:00
23:30+05:30
00:30-05:00
12:00:00.5Z""")
T_STR = T_OK + P("""12:30Z
12:30+01:00
12:30:45Z
12:30+18:00
12:30+18:01
12:30+19:00
12:30+0100
12:30+01
12:30+01:00:30
12:30-0000
12:30+00:00
12:30z
12:30
12:30:45
123045+0530
T12:30+01:00
24:00Z
T12:30:45.5Z
12:30+1:00
12:30 +01:00""")
LDT_OK = P("""2024-02-29T12:30:45.123456789
2024-12-31T23:59:59.999999999
0000-01-01T00:00
-0001-12-31T23:59:59
1969-12-31T23:59:59.5
1970-01-01T00:00:00.000000001
2021-01-03T00:00
2024-12-30T00:00
2020-12-31T12:00
2015-W53-7T23:59
2024-01-31T10:00
2023-02-28T23:59
+10000-01-01T00:00
1582-10-04T12:00
2000-02-29T00:00""")
LDT_STR = LDT_OK + P("""2024-02-29T12:30
2024-02-29T00:00
2024-02-29T24:00
2023-02-29T12:00
20240229T123045
20240229T1230
2024-W09-4T12:30
2024-060T12:30
2024-366T23:59
2023-366T00:00
2024-02-29
2024-02-29T
2024-02-29t12:30
2024-02-29 12:30
2024-02-29T12:30Z
2024-02-29T12:30+01:00
2024-02-29T12:30[Europe/Paris]
2024-Q1-60T10:00
2024-02-29T12:30:45.1234567891
x""")
DT_OK = P("""2024-02-29T12:30:45.123456789+01:00
2024-02-29T12:30:45Z
2024-02-29T12:30+05:30
2024-02-29T12:30[Europe/Paris]
2024-02-29T12:30+01:00[Europe/Paris]
2024-03-31T02:30[Europe/Paris]
2024-03-31T01:59:59.999999999[Europe/Paris]
2024-03-31T03:00[Europe/Paris]
2024-10-27T02:30[Europe/Paris]
2024-10-27T02:30+02:00[Europe/Paris]
2024-10-27T02:30+01:00[Europe/Paris]
2024-10-27T01:59[Europe/Paris]
2024-10-27T03:00[Europe/Paris]
2024-11-03T01:30[America/New_York]
2024-03-10T02:30[America/New_York]
2024-03-10T12:00[America/New_York]
2024-06-15T12:00[Asia/Kolkata]
2024-06-15T12:00[Asia/Kathmandu]
2024-06-15T12:00[Pacific/Chatham]
2024-01-15T12:00[Pacific/Chatham]
2024-01-15T12:00[Australia/Lord_Howe]
2024-07-15T12:00[Australia/Lord_Howe]
2024-04-07T01:45[Australia/Lord_Howe]
2024-10-06T02:15[Australia/Lord_Howe]
2024-06-15T12:00[America/St_Johns]
2011-12-30T12:00[Pacific/Apia]
2011-12-31T12:00[Pacific/Apia]
1900-01-01T00:00[Europe/Amsterdam]
1800-06-15T12:00[Europe/Paris]
1970-01-01T00:00[Europe/London]
1968-06-15T12:00[Europe/London]
1971-10-31T01:30[Europe/London]
1945-06-01T12:00[Europe/Berlin]
1919-04-01T12:00[Europe/Moscow]
2024-06-15T12:00[UTC]
2024-06-15T12:00[Etc/GMT+5]
2024-06-15T12:00[Asia/Tokyo]
2016-06-15T12:00[America/Sao_Paulo]
2024-02-29T12:30+14:00
2024-02-29T12:30-12:00
0000-01-01T00:00Z
0000-01-01T00:00[Europe/Paris]
-0001-12-31T23:59:59Z
+10000-01-01T00:00Z
9999-12-31T23:59:59.999999999+14:00
1969-12-31T23:59:59.999999999Z
1969-12-31T23:59:59.5+01:00
1970-01-01T00:00:00Z
1900-01-01T00:00Z
2024-01-31T12:00[Europe/Paris]
2023-12-31T23:30-05:00
2024-12-31T23:59:59Z""")
DT_STR = DT_OK + P("""2024-02-29T12:30
2024-02-29T12:30+05:00[Europe/Paris]
2024-02-29T12:30Z[Europe/Paris]
2024-06-15T12:00[GMT]
2024-06-15T12:00[Z]
2024-06-15T12:00[Nowhere/Land]
2024-06-15T12:00[US/Pacific]
2024-06-15T12:00[EST]
2019-02-16T23:30[America/Sao_Paulo]
2024-02-29T12:30+18:00
2024-02-29T12:30-18:00
2024-02-29T12:30+18:01
2024-02-29T12:30:00+01:00:30
2024-02-29T12:30-00:00
+999999999-12-31T23:59:59Z
2024-W09-4T12:30+01:00
2024-060T12:30Z
2024-02-29T12:30:45.5+0100
20240229T123045Z
2024-02-29t12:30Z
2024-02-29
2024-02-29T12:30:45.1234567891Z
2024-02-30T12:30Z
2024-02-29T25:30Z
2024-02-29T12:30[Europe/Paris
2024-02-29T12:30+01:00[]
x""")
DUR_OK = P("""P1Y2M3DT4H5M6.789S
P1Y
P1M
P1W
P2W
P1D
PT1H
PT1M
PT1S
PT0S
P0D
PT0.000000001S
P1.5D
P0.5M
P0.75M
P1.5Y
PT1.5H
PT0.5M
P1Y2M3W4DT5H6M7S
P-1Y
P-1Y-2M
PT-5M
P1Y-2M
P1DT-1H
P1Y2M3DT4H5M6S
P0001-02-03T04:05:06
P0001-02-03T04:05:06.5
PT25H
PT100000H
P400D
P12M
P13M
P100000Y
PT0,5S
P0.1D
P2.5Y
PT0.1H
P1Y0.5M
PT-0.5S
P-0D
PT-1H-30M
P1M1D
PT0.999999999S
PT-0.000000001S
P0.5W
P1.5M
P2.5M
P-1.5D
P1M-1D""")
DUR_STR = DUR_OK + P("""PT0.0000000001S
-P1D
+P1D
P00010203T040506
P0000-00-01T00:00:00
P1M1D1S
P1000000000Y
P1000000000000Y
PT9223372036854775807S
PT9223372036S
p1d
P1DT
PT
P
P1
PT1
1D
P1H
P1Y1Y
PT1M1H
P1W1D
P1.5W
PT0.5.5S
P 1D
PT1,5H""")
DUR_MAPS = P("""{years:1}
{years:1.5}
{years:0.5}
{years:-1.5}
{months:1}
{months:1.5}
{months:0.5}
{months:14}
{months:-14}
{months:12.5}
{months:-0.5}
{months:0.1}
{quarters:1}
{quarters:1.5}
{weeks:1}
{weeks:1.5}
{weeks:0.5}
{days:1}
{days:1.5}
{days:0.5}
{days:-1.5}
{days:0.1}
{days:400}
{hours:1}
{hours:25}
{hours:1.5}
{hours:-1.5}
{minutes:1}
{minutes:90}
{minutes:0.5}
{minutes:1.5}
{seconds:1}
{seconds:61}
{seconds:1.5}
{seconds:-1.5}
{seconds:0.1}
{seconds:0.123456789}
{seconds:1, nanoseconds:-1}
{seconds:-1, nanoseconds:1}
{seconds:1, nanoseconds:1000000000}
{seconds:1, nanoseconds:-1000000000}
{milliseconds:1}
{milliseconds:1500}
{milliseconds:-1500}
{milliseconds:1.5}
{microseconds:1}
{microseconds:1500000}
{microseconds:1.5}
{nanoseconds:1}
{nanoseconds:1500000000}
{nanoseconds:-1}
{nanoseconds:9223372036854775807}
{years:1, months:2, days:3, hours:4, minutes:5, seconds:6, nanoseconds:789000000}
{years:1, months:-2}
{years:1, days:-1}
{months:1, days:1.5, hours:1.5}
{years:1.5, months:1.5, weeks:1.5, days:1.5, hours:1.5, minutes:1.5, seconds:1.5}
{weeks:1, days:1}
{years:0}
{}
{years:'1'}
{years:1, bogus:1}
{years:true}
{years:1000000000}
{years:3.14159}
{days:1e0}""")
ALLOK = {"D": [f"date('{s}')" for s in DATE_OK], "LT": [f"localtime('{s}')" for s in LT_OK], "T": [f"time('{s}')" for s in T_OK],
         "LDT": [f"localdatetime('{s}')" for s in LDT_OK], "DT": [f"datetime('{s}')" for s in DT_OK], "DUR": [f"duration('{s}')" for s in DUR_OK]}

# ---------------------------------------------------------------- 1. constructors from strings
for fn, pool, tag in (("date", DATE_STR, "D"), ("localtime", LT_STR, "LT"), ("time", T_STR, "T"), ("localdatetime", LDT_STR, "LDT"), ("datetime", DT_STR, "DT"), ("duration", DUR_STR, "DUR")):
    for s in pool: emit(f"ctor-str-{fn}", f"{fn}('{s}')", "T")
allstr = DATE_STR + LT_STR + T_STR + LDT_STR + DT_STR
for fn in ("date", "localtime", "time", "localdatetime", "datetime"):
    for s in sample(allstr, 10): emit("ctor-str-cross", f"{fn}('{s}')", "T")
for s in sample(DUR_OK, 6): emit("ctor-str-cross", f"date('{s}')", "T")
for s in sample(DATE_OK, 5): emit("ctor-str-cross", f"duration('{s}')", "T")
for fn in ("date", "localtime", "time", "localdatetime", "datetime", "duration"): emit("ctor-null", f"{fn}(null)", "T")

# ---------------------------------------------------------------- 2. constructors from maps
DATE_MAPS = P("""{year:2024, month:2, day:29}
{year:2023, month:2, day:29}
{year:2024, month:2, day:30}
{year:2024, month:2}
{year:2024}
{year:2024, month:13}
{year:2024, month:0}
{year:2024, month:1, day:0}
{year:2024, month:1, day:32}
{year:2024, month:2, day:-1}
{year:0, month:2, day:29}
{year:-1, month:12, day:31}
{year:-4, month:2, day:29}
{year:999999999, month:12, day:31}
{year:-999999999}
{year:1000000000}
{year:2024, week:9, dayOfWeek:4}
{year:2024, week:9}
{year:2024, week:1}
{year:2024, week:1, dayOfWeek:1}
{year:2024, week:52}
{year:2024, week:53}
{year:2020, week:53}
{year:2020, week:53, dayOfWeek:7}
{year:2021, week:53}
{year:2021, week:1, dayOfWeek:1}
{year:2026, week:1, dayOfWeek:1}
{year:2025, week:1, dayOfWeek:1}
{year:2024, week:9, dayOfWeek:0}
{year:2024, week:9, dayOfWeek:8}
{year:2024, week:0}
{year:2024, week:54}
{year:2024, dayOfWeek:3}
{year:2024, quarter:1, dayOfQuarter:60}
{year:2024, quarter:1, dayOfQuarter:91}
{year:2024, quarter:1, dayOfQuarter:92}
{year:2023, quarter:1, dayOfQuarter:90}
{year:2023, quarter:1, dayOfQuarter:91}
{year:2024, quarter:4, dayOfQuarter:92}
{year:2024, quarter:4, dayOfQuarter:93}
{year:2024, quarter:3}
{year:2024, quarter:5}
{year:2024, quarter:0}
{year:2024, quarter:2, dayOfQuarter:0}
{year:2024, ordinalDay:1}
{year:2024, ordinalDay:60}
{year:2024, ordinalDay:366}
{year:2023, ordinalDay:366}
{year:2024, ordinalDay:367}
{year:2024, ordinalDay:0}
{year:2024, month:2, day:29, hour:5}
{year:2024.5}
{year:2024, month:1.5}
{year:'2024'}
{year:2024, month:2, day:29, week:1}
{date: date('2024-02-29')}
{date: date('2024-02-29'), day:1}
{date: date('2024-02-29'), month:3}
{date: date('2024-02-29'), year:2023}
{date: date('2024-02-29'), week:1}
{date: date('2024-02-29'), dayOfWeek:1}
{date: date('2024-02-29'), ordinalDay:1}
{date: date('2024-02-29'), quarter:1}
{date: datetime('2024-02-29T23:30-05:00')}
{date: localdatetime('2024-02-29T12:00')}
{date: datetime('2024-03-31T01:30[Europe/Paris]'), day:1}
{}""")
LT_MAPS = P("""{hour:12}
{hour:12, minute:30}
{hour:12, minute:30, second:45}
{hour:12, minute:30, second:45, millisecond:123}
{hour:12, minute:30, second:45, microsecond:123456}
{hour:12, minute:30, second:45, nanosecond:123456789}
{hour:12, minute:30, second:45, millisecond:123, microsecond:456, nanosecond:789}
{hour:12, millisecond:123}
{hour:12, minute:30, second:45, millisecond:1000}
{hour:12, minute:30, second:45, millisecond:-1}
{hour:12, minute:30, second:45, microsecond:1000000}
{hour:12, nanosecond:1000000000}
{hour:12, nanosecond:999999999}
{hour:24}
{hour:23, minute:60}
{hour:23, minute:59, second:60}
{hour:-1}
{hour:0}
{minute:30}
{second:5}
{hour:12.5}
{hour:12, minute:30.5}
{hour:12, millisecond:999, microsecond:999, nanosecond:999}
{hour:12, microsecond:999999, nanosecond:999}
{time: localtime('12:30:45.123')}
{time: time('12:30+01:00')}
{time: datetime('2024-01-01T12:30+05:00')}
{time: localtime('12:30'), hour:5}
{time: localtime('12:30'), second:9}
{time: localtime('12:30'), nanosecond:5}
{time: localtime('12:30:45.123456789'), nanosecond:5}
{time: localtime('12:30:45.123456789'), millisecond:5}
{time: localtime('12:30:45.123456789'), microsecond:5}
{time: localtime('12:30:45.123456789'), millisecond:5, microsecond:6}
{time: localdatetime('2024-01-01T12:30:45.5')}""")
T_MAPS = [m[:-1] + ", timezone:'%s'}" % tz for m in sample(LT_MAPS[:24], 9) for tz in ("+01:00",)] + P("""{hour:12, timezone:'Z'}
{hour:12, timezone:'-05:30'}
{hour:12, timezone:'+18:00'}
{hour:12, timezone:'+19:00'}
{hour:12, timezone:'UTC'}
{hour:12, timezone:'+01'}
{hour:12, timezone:'+0100'}
{hour:12, timezone:'+01:00:30'}
{hour:12, timezone:'Nowhere/Land'}
{hour:12, timezone:'+05:45'}
{time: time('12:30+01:00'), timezone:'+05:00'}
{time: time('12:30+01:00'), timezone:'Z'}
{time: time('23:30+01:00'), timezone:'-05:00'}
{time: time('00:30+05:00'), timezone:'-05:00'}
{time: localtime('12:30'), timezone:'+05:00'}
{time: datetime('2024-01-01T12:30+05:00'), timezone:'Z'}
{time: datetime('2024-06-01T12:30[Europe/Paris]')}
{time: time('12:30+01:00'), hour:3}
{time: time('12:30+01:00')}
{time: time('12:30:45.123456789+01:00'), nanosecond:5}
{time: datetime('2024-06-01T12:30[Europe/Paris]'), timezone:'+00:00'}
{hour:12, minute:30, timezone:'+01:00', nanosecond:1}""")
LDT_MAPS = P("""{year:2024, month:2, day:29, hour:12, minute:30, second:45, nanosecond:123456789}
{year:2024, month:2, day:29}
{year:2024, month:2, day:29, hour:24}
{year:2024, week:9, dayOfWeek:4, hour:12}
{year:2024, week:53, hour:12}
{year:2024, quarter:1, dayOfQuarter:60, hour:1}
{year:2024, ordinalDay:60, hour:1}
{date: date('2024-02-29'), time: localtime('12:30')}
{date: date('2024-02-29'), time: time('12:30+01:00')}
{date: date('2024-02-29')}
{date: date('2024-02-29'), hour:3}
{datetime: datetime('2024-02-29T12:30+01:00')}
{datetime: datetime('2024-02-29T12:30+01:00'), hour:1}
{datetime: localdatetime('2024-02-29T12:30'), day:1}
{datetime: datetime('2024-02-29T23:30-05:00')}
{date: date('2024-02-29'), time: localtime('12:30'), day:1}
{date: date('2024-02-29'), time: localtime('12:30'), nanosecond:7}
{year:2024, month:2, day:29, hour:12, minute:30, second:45, millisecond:5, microsecond:6, nanosecond:7}
{year:-1, month:12, day:31, hour:23, minute:59, second:59, nanosecond:999999999}
{year:0, month:1, day:1}
{year:2024, month:2, day:29, hour:12, timezone:'+01:00'}
{year:2024, month:2, day:30, hour:12}
{year:2024, month:1, day:1, hour:12, minute:30, second:45, millisecond:1500}
{date: datetime('2024-03-31T01:30[Europe/Paris]'), time: localtime('02:30')}""")
DT_MAPS = P("""{year:2024, month:2, day:29, hour:12, minute:30, second:45, nanosecond:123456789, timezone:'+01:00'}
{year:2024, month:2, day:29, hour:12, minute:30, second:45, nanosecond:123456789, timezone:'Europe/Paris'}
{year:2024, month:2, day:29, hour:12, minute:30, second:45, nanosecond:123456789, timezone:'America/New_York'}
{year:2024, month:2, day:29, hour:12, minute:30, second:45, nanosecond:123456789, timezone:'Asia/Kolkata'}
{year:2024, month:2, day:29, hour:12, minute:30, timezone:'Z'}
{year:2024, month:2, day:29, hour:12, minute:30, timezone:'UTC'}
{year:2024, month:2, day:29, hour:12, minute:30, timezone:'Etc/GMT+5'}
{year:2024, month:2, day:29, hour:12, minute:30, timezone:'Pacific/Chatham'}
{year:2024, month:2, day:29, hour:12, minute:30, timezone:'Australia/Lord_Howe'}
{year:2024, month:2, day:29, hour:12, minute:30, timezone:'Nowhere/Land'}
{year:2024, month:2, day:29, hour:12, minute:30, timezone:'+18:00'}
{year:2024, month:2, day:29, hour:12, minute:30, timezone:'+18:01'}
{year:2024, month:2, day:29, hour:12, minute:30, timezone:'-00:00'}
{year:2024, month:2, day:29, hour:12, minute:30, timezone:'+01:00:30'}
{year:2024, month:2, day:29, hour:12, minute:30, timezone:'GMT'}
{year:2024, month:2, day:29, hour:12, minute:30, timezone:'+1'}
{year:2024, month:2, day:29, hour:12, minute:30, timezone:'EST'}
{year:2024, month:2, day:29, hour:12, minute:30, timezone:'US/Pacific'}
{year:2024, month:2, day:29, hour:12, minute:30, timezone:''}
{year:2024, month:3, day:31, hour:2, minute:30, timezone:'Europe/Paris'}
{year:2024, month:3, day:31, hour:1, minute:59, second:59, nanosecond:999999999, timezone:'Europe/Paris'}
{year:2024, month:10, day:27, hour:2, minute:30, timezone:'Europe/Paris'}
{year:2024, month:3, day:10, hour:2, minute:30, timezone:'America/New_York'}
{year:2024, month:11, day:3, hour:1, minute:30, timezone:'America/New_York'}
{year:2024, month:4, day:7, hour:1, minute:45, timezone:'Australia/Lord_Howe'}
{year:2024, month:10, day:6, hour:2, minute:15, timezone:'Australia/Lord_Howe'}
{year:2011, month:12, day:30, hour:12, timezone:'Pacific/Apia'}
{year:1900, month:1, day:1, timezone:'Europe/Amsterdam'}
{year:1800, month:1, day:1, timezone:'Europe/Paris'}
{year:1970, month:1, day:1, timezone:'Europe/London'}
{year:1968, month:6, day:15, timezone:'Europe/London'}
{year:0, month:1, day:1, timezone:'Europe/Paris'}
{year:-1, month:1, day:1, timezone:'+01:00'}
{year:2024, week:9, dayOfWeek:4, hour:12, timezone:'Europe/Paris'}
{year:2024, quarter:1, dayOfQuarter:60, timezone:'+01:00'}
{year:2024, ordinalDay:60, timezone:'Asia/Tokyo'}
{date: date('2024-02-29'), time: localtime('12:30'), timezone:'Europe/Paris'}
{date: date('2024-02-29'), time: time('12:30+05:00')}
{date: date('2024-02-29'), time: time('12:30+05:00'), timezone:'+01:00'}
{date: date('2024-02-29'), time: time('12:30+05:00'), timezone:'Europe/Paris'}
{date: date('2024-02-29'), time: localtime('12:30'), timezone:'Z'}
{date: date('2024-02-29'), timezone:'Europe/Paris'}
{date: date('2024-03-31'), time: localtime('02:30'), timezone:'Europe/Paris'}
{datetime: datetime('2024-02-29T12:30+05:00'), timezone:'Europe/Paris'}
{datetime: datetime('2024-02-29T12:30+05:00')}
{datetime: datetime('2024-02-29T12:30+05:00'), hour:1}
{datetime: localdatetime('2024-02-29T12:30'), timezone:'Asia/Tokyo'}
{datetime: datetime('2024-02-29T12:30[Europe/Paris]'), timezone:'Asia/Tokyo'}
{datetime: datetime('2024-06-29T12:30[Europe/Paris]'), timezone:'+00:00'}
{datetime: localdatetime('2024-03-31T02:30'), timezone:'Europe/Paris'}
{epochSeconds:0}
{epochSeconds:1700000000}
{epochSeconds:-1}
{epochSeconds:-1, nanosecond:999999999}
{epochSeconds:1700000000, nanosecond:123456789}
{epochSeconds:1700000000, nanosecond:1000000000}
{epochSeconds:1700000000, nanosecond:-1}
{epochSeconds:1700000000, timezone:'Europe/Paris'}
{epochSeconds:1700000000, timezone:'+05:30'}
{epochSeconds:253402300799}
{epochSeconds:253402300800}
{epochSeconds:-62167219200}
{epochSeconds:-62167219201}
{epochSeconds:-62135596800}
{epochSeconds:9223372036854775807}
{epochSeconds:-9223372036854775808}
{epochSeconds:1.5}
{epochMillis:0}
{epochMillis:1700000000123}
{epochMillis:-1}
{epochMillis:-1500}
{epochMillis:1700000000123, timezone:'Asia/Kolkata'}
{epochMillis:9223372036854775807}
{epochSeconds:1, epochMillis:1}
{year:2024, month:2, day:29}
{year:2024}""")
for m in DATE_MAPS: emit("ctor-map-date", f"date({m})", "T")
for m in LT_MAPS: emit("ctor-map-localtime", f"localtime({m})", "T")
for m in T_MAPS: emit("ctor-map-time", f"time({m})", "T")
for m in sample(LT_MAPS, 10) + sample(DATE_MAPS, 5): emit("ctor-map-cross", f"localdatetime({m})", "T")
for m in LDT_MAPS: emit("ctor-map-localdatetime", f"localdatetime({m})", "T")
for m in DT_MAPS: emit("ctor-map-datetime", f"datetime({m})", "T")
for m in sample(LDT_MAPS, 8): emit("ctor-map-datetime-nozone", f"datetime({m})", "T")
for m in DUR_MAPS: emit("ctor-map-duration", f"duration({m})", "T")
for m in sample(DATE_MAPS + LT_MAPS, 6): emit("ctor-map-cross", f"duration({m})", "T")
for s, n in ((0, 0), (1700000000, 123456789), (-1, 999999999), (-1, 1), (1700000000, 1000000000), (1700000000, -1), (253402300799, 999999999), (253402300800, 0), (-62167219200, 0), (-62167219201, 0), (0, 1999999999), (9223372036854775807, 0), (-9223372036854775808, 0), (1, -1)):
    emit("fromepoch", f"datetime.fromepoch({s}, {n})", "T")
for ms in (0, 1, -1, -1500, 1700000000123, 253402300799999, 253402300800000, -62167219200001, 9223372036854775807, -9223372036854775808, 1500):
    emit("fromepoch", f"datetime.fromepochmillis({ms})", "T")

# ---------------------------------------------------------------- 3. conversions between temporal types (constructor applied to a temporal value)
SRC = ALLOK["D"][:4] + ALLOK["LT"][:2] + ALLOK["T"][:3] + ALLOK["LDT"][:3] + ALLOK["DT"][:4] + ALLOK["DT"][5:9]
for fn in ("date", "localtime", "time", "localdatetime", "datetime"):
    for s in SRC: emit("convert", f"{fn}({s})", "T")
for fn in ("date", "localtime", "localdatetime", "datetime"):
    for s in sample(ALLOK["DUR"], 2): emit("convert", f"{fn}({s})", "T")

# ---------------------------------------------------------------- 4. accessors
DATE_ACC = "year quarter month week weekYear day ordinalDay weekDay dayOfWeek dayOfQuarter".split()
LT_ACC = "hour minute second millisecond microsecond nanosecond".split()
T_ACC = LT_ACC + "timezone offset offsetMinutes offsetSeconds".split()
LDT_ACC = DATE_ACC + LT_ACC
DT_ACC = LDT_ACC + "timezone offset offsetMinutes offsetSeconds epochSeconds epochMillis".split()
DUR_ACC = "years quarters months weeks days hours minutes seconds milliseconds microseconds nanoseconds quartersOfYear monthsOfQuarter monthsOfYear daysOfWeek minutesOfHour secondsOfMinute millisecondsOfSecond microsecondsOfSecond nanosecondsOfSecond".split()
def acc(tmpl, vals, accs, direct=0.12):
    for v in vals:
        for a in accs:
            if R.random() < direct: emit(tmpl, f"{v}.{a}", "S")
            else: emit(tmpl, f"x.{a}", "S", pre=f"WITH {v} AS x ")
acc("acc-date", sample(ALLOK["D"], 14), DATE_ACC)
acc("acc-localtime", sample(ALLOK["LT"], 5), LT_ACC)
acc("acc-time", sample(ALLOK["T"], 6), T_ACC)
acc("acc-localdatetime", sample(ALLOK["LDT"], 8), LDT_ACC)
acc("acc-datetime", sample(ALLOK["DT"], 14), DT_ACC)
acc("acc-duration", [f"duration('{s}')" for s in sample(DUR_OK, 10)] + [f"duration({m})" for m in sample(DUR_MAPS[:58], 4)], DUR_ACC)
for v, wrong in ((ALLOK["D"][0], LT_ACC + ["timezone", "offset", "epochSeconds"]), (ALLOK["LT"][2], DATE_ACC + ["timezone", "epochSeconds"]), (ALLOK["T"][0], DATE_ACC + ["epochSeconds"]),
                 (ALLOK["LDT"][0], ["timezone", "offset", "epochSeconds", "epochMillis"]), (ALLOK["DT"][3], ["bogus"]), (ALLOK["DUR"][0], ["year", "month", "day", "hour", "bogus"]),
                 ("null", ["year"]), ("1", ["year"]), ("'abc'", ["year"])):
    for a in wrong: emit("acc-wrong-kind", f"x.{a}", "S", pre=f"WITH {v} AS x ")
for v in ("date('2024-02-29')", "localtime('12:30')", "time('12:30+01:00')", "localdatetime('2024-02-29T12:30')", "datetime('2024-02-29T12:30[Europe/Paris]')", "duration('P1Y')"):
    emit("acc-map-key", f"{{a: {v}}}.a", "T")
    emit("acc-list-index", f"[{v}][0]", "T")
    emit("acc-coalesce", f"coalesce(null, {v})", "T")
    emit("acc-case", f"CASE WHEN true THEN {v} ELSE null END", "T")

# ---------------------------------------------------------------- 5. truncate
DU = "millennium century decade year weekYear quarter month week day".split()
TU = DU + "hour minute second millisecond microsecond".split()
TRD = ALLOK["D"][:26]
for u in DU + ["hour", "BOGUS", "Year", "DAY"]:
    for v in sample(TRD, 6): emit("trunc-date", f"date.truncate('{u}', {v})", "T")
for u in DU:
    for v in sample(TRD, 3):
        for m in ("{day:5}", "{month:2, day:5}", "{dayOfWeek:3}", "{}", "{year:2000}", "{day:31}", "{month:2, day:30}"):
            if R.random() < 0.35: emit("trunc-date-map", f"date.truncate('{u}', {v}, {m})", "T")
for v in sample(ALLOK["DT"], 6) + sample(ALLOK["LDT"], 3): emit("trunc-date-from-dt", f"date.truncate('week', {v})", "T")
for fn, vals in (("localdatetime", ALLOK["LDT"] + ALLOK["DT"][:8] + ALLOK["D"][:4]), ("datetime", ALLOK["DT"] + ALLOK["LDT"][:6] + ALLOK["D"][:3])):
    for u in TU:
        for v in sample(vals, 5): emit(f"trunc-{fn}", f"{fn}.truncate('{u}', {v})", "T")
for v in ALLOK["DT"][5:14] + ALLOK["DT"][21:24]:
    for u in ("hour", "minute", "day"): emit("trunc-datetime-dst", f"datetime.truncate('{u}', {v})", "T")
for fn, vals, units in (("localtime", ALLOK["LT"] + ALLOK["T"][:4] + ALLOK["LDT"][:3] + ALLOK["DT"][:4], "day hour minute second millisecond microsecond".split()),
                        ("time", ALLOK["T"] + ALLOK["LT"][:4] + ALLOK["DT"][:6], "day hour minute second millisecond microsecond".split())):
    for u in units:
        for v in sample(vals, 5): emit(f"trunc-{fn}", f"{fn}.truncate('{u}', {v})", "T")
    for u in ("year", "month", "bogus"): emit(f"trunc-{fn}", f"{fn}.truncate('{u}', {vals[0]})", "T")
for fn, vals in (("localdatetime", ALLOK["LDT"]), ("datetime", ALLOK["DT"]), ("localtime", ALLOK["LT"]), ("time", ALLOK["T"])):
    for m in ("{nanosecond:5}", "{timezone:'Asia/Tokyo'}", "{timezone:'+05:00'}", "{hour:3}", "{day:15}", "{minute:7}", "{second:9, nanosecond:1}", "{millisecond:5}", "{timezone:'Z'}", "{}", "{year:2000}"):
        for u in ("day", "hour", "month", "minute"):
            for v in sample(vals, 2):
                if R.random() < 0.3: emit(f"trunc-{fn}-map", f"{fn}.truncate('{u}', {v}, {m})", "T")

# ---------------------------------------------------------------- 6. arithmetic
AD = [f"duration('{s}')" for s in ("P1M", "P1D", "PT1H", "P1Y2M3DT4H5M6.789S", "PT24H", "P-1M", "PT-1H", "P1M1D", "PT0.000000001S", "P1Y", "PT25H", "P31D", "P0D", "PT0S", "P1W", "PT1M", "P-1D", "PT-0.5S", "P1M-1D", "P1.5M")] + \
     ["duration({months:1, days:-1})", "duration({months:12})", "duration({days:30})", "duration({seconds:86400})", "duration({days:1, hours:-24})", "duration({months:1.5})", "duration({days:0.5})",
      "duration({years:0.5})", "duration({months:-1, seconds:-1})", "duration({days:1, seconds:1.5})", "duration({seconds:1, nanoseconds:-1})", "duration({hours:1.5})"]
AOP = {
 "D": [f"date('{s}')" for s in ("2024-01-31", "2024-02-29", "2023-02-28", "2024-03-31", "2024-12-31", "0000-02-29", "-0001-12-31", "9999-12-31", "2000-02-29", "1582-10-04", "+999999999-12-31", "2024-05-31", "2023-03-31", "2024-10-31")],
 "LT": [f"localtime('{s}')" for s in ("00:00", "23:59:59.999999999", "12:30", "00:00:00.000000001", "23:30")],
 "T": [f"time('{s}')" for s in ("12:30+01:00", "23:30+05:30", "00:30-05:00", "23:59:59.999999999Z", "12:00:00.5+14:00")],
 "LDT": [f"localdatetime('{s}')" for s in ("2024-01-31T10:00", "2024-02-29T23:59:59.999999999", "0000-01-01T00:00", "-0001-12-31T23:59:59", "2024-03-31T02:30", "2024-10-27T02:30", "9999-12-31T23:59:59.999999999")],
 "DT": [f"datetime('{s}')" for s in ("2024-03-30T12:00[Europe/Paris]", "2024-03-31T01:30[Europe/Paris]", "2024-10-26T12:00[Europe/Paris]", "2024-10-27T01:30[Europe/Paris]", "2024-10-27T02:30+02:00[Europe/Paris]",
        "2024-10-27T02:30+01:00[Europe/Paris]", "2024-11-02T12:00[America/New_York]", "2024-03-09T02:30[America/New_York]", "2024-01-31T12:00[Europe/Paris]", "2024-01-31T12:00+05:00", "2024-02-29T23:30Z",
        "2024-06-15T12:00[Asia/Kolkata]", "2024-04-06T01:45[Australia/Lord_Howe]", "1900-01-01T00:00[Europe/Amsterdam]", "0000-02-29T00:00Z", "9999-12-31T23:59:59.999999999Z", "2011-12-29T12:00[Pacific/Apia]", "2024-02-29T12:00+14:00")],
}
for tg, vals in AOP.items():
    for v in vals:
        for d in sample(AD, 5):
            emit(f"arith-{tg}-plus-dur", f"{v} + {d}", "T"); emit(f"arith-{tg}-minus-dur", f"{v} - {d}", "T")
            if R.random() < 0.25: emit(f"arith-dur-plus-{tg}", f"{d} + {v}", "T")
            if R.random() < 0.08: emit(f"arith-dur-minus-{tg}", f"{d} - {v}", "T")
for tg in AOP:
    for _ in range(2): emit("arith-temporal-minus-temporal", f"{R.choice(AOP[tg])} - {R.choice(AOP[tg])}", "T")
    emit("arith-temporal-plus-temporal", f"{AOP[tg][0]} + {AOP[tg][1]}", "T")
for a in AD:
    for b in sample(AD, 6):
        emit("arith-dur-plus-dur", f"{a} + {b}", "T"); emit("arith-dur-minus-dur", f"{a} - {b}", "T")
    emit("arith-dur-neg", f"-{a}", "T")
NUMS = "0 1 2 3 -1 -2 7 24 0.5 1.5 2.5 0.1 0.25 -0.5 1.0 0.3333333333333333 1000000 0.001 10 100 2.0 1e10 9223372036854775807".split()
for a in AD:
    for n in sample(NUMS, 6):
        emit("arith-dur-mul", f"{a} * {n}", "T")
        if R.random() < 0.4: emit("arith-num-mul-dur", f"{n} * {a}", "T")
    for n in sample([x for x in NUMS if x not in ("0", "0.0")] + ["0", "0.0"], 6): emit("arith-dur-div", f"{a} / {n}", "T")
emit("arith-dur-div", "duration('P1D') / duration('P1D')", "T"); emit("arith-dur-mul", "duration('P1D') * duration('P1D')", "T"); emit("arith-dur-mul", "duration('P1D') * null", "T")
for v in ("date('2024-01-31')", "datetime('2024-01-31T10:00Z')"): emit("arith-null", f"{v} + null", "T")

# ---------------------------------------------------------------- 7. between / inMonths / inDays / inSeconds
BP = {"D": ALLOK["D"], "LT": ALLOK["LT"], "T": ALLOK["T"], "LDT": ALLOK["LDT"], "DT": ALLOK["DT"]}
ALLV = [(t, v) for t, vs in BP.items() for v in vs]
for fn in ("between", "inMonths", "inDays", "inSeconds"):
    for _ in range(110):
        (ta, a), (tb, b) = R.choice(ALLV), R.choice(ALLV)
        if R.random() < 0.55: tb = ta; b = R.choice(BP[ta])
        emit(f"dur-{fn}", f"duration.{fn}({a}, {b})", "T")
    for a, b in (("date('2024-01-31')", "date('2024-02-29')"), ("date('2024-02-29')", "date('2024-01-31')"), ("date('2023-01-31')", "date('2023-02-28')"), ("date('2024-02-29')", "date('2025-02-28')"),
                 ("date('2024-03-31')", "date('2024-02-29')"), ("date('0000-03-01')", "date('-0001-03-01')"), ("datetime('2024-03-30T12:00[Europe/Paris]')", "datetime('2024-03-31T12:00[Europe/Paris]')"),
                 ("datetime('2024-10-26T12:00[Europe/Paris]')", "datetime('2024-10-27T12:00[Europe/Paris]')"), ("datetime('2024-01-31T12:00Z')", "datetime('2024-03-01T11:59:59Z')"),
                 ("localdatetime('2024-01-31T23:59:59.999999999')", "localdatetime('2024-03-01T00:00')"), ("date('2024-01-31')", "localdatetime('2024-02-29T12:00')"), ("localtime('23:00')", "localtime('01:00')")):
        emit(f"dur-{fn}", f"duration.{fn}({a}, {b})", "T")
    emit(f"dur-{fn}", f"duration.{fn}(null, date('2024-01-01'))", "T"); emit(f"dur-{fn}", f"duration.{fn}(date('2024-01-01'), 1)", "T")

# ---------------------------------------------------------------- 8. comparisons, equality, ordering, aggregates
OPS = ["<", "<=", ">", ">=", "=", "<>"]
for tg in ("D", "LT", "T", "LDT", "DT"):
    vs = BP[tg]
    for _ in range(36):
        a, b = R.choice(vs), R.choice(vs)
        emit(f"cmp-{tg}", f"{a} {R.choice(OPS)} {b}", "S")
    for a in sample(vs, 3): emit(f"cmp-{tg}-self", f"{a} = {a}", "S"); emit(f"cmp-{tg}-self", f"{a} <> {a}", "S"); emit(f"cmp-{tg}-self", f"{a} <= {a}", "S")
for _ in range(60):
    (ta, a), (tb, b) = R.choice(ALLV), R.choice(ALLV)
    if ta != tb: emit("cmp-cross-type", f"{a} {R.choice(OPS)} {b}", "S")
for _ in range(50):
    a, b = R.choice(ALLOK["DUR"]), R.choice(ALLOK["DUR"]); emit("cmp-duration", f"{a} {R.choice(OPS)} {b}", "S")
EQ = [("datetime('2024-01-01T12:00+01:00')", "datetime('2024-01-01T11:00Z')"), ("datetime('2024-01-01T12:00[Europe/Paris]')", "datetime('2024-01-01T12:00+01:00')"),
      ("datetime('2024-01-01T12:00[Europe/Paris]')", "datetime('2024-01-01T11:00[UTC]')"), ("datetime('2024-01-01T12:00Z')", "datetime('2024-01-01T12:00[UTC]')"),
      ("datetime('2024-10-27T02:30+02:00[Europe/Paris]')", "datetime('2024-10-27T02:30+01:00[Europe/Paris]')"), ("time('12:00+01:00')", "time('11:00Z')"), ("time('12:00Z')", "localtime('12:00')"),
      ("localdatetime('2024-01-01T12:00')", "datetime('2024-01-01T12:00Z')"), ("date('2024-01-01')", "localdatetime('2024-01-01T00:00')"), ("date('2024-01-01')", "datetime('2024-01-01T00:00Z')"),
      ("duration('P1D')", "duration('PT24H')"), ("duration('P1M')", "duration('P30D')"), ("duration('PT60M')", "duration('PT1H')"), ("duration('P1Y')", "duration('P12M')"), ("duration('P1W')", "duration('P7D')"),
      ("duration('PT0S')", "duration('P0D')"), ("duration({days:1.5})", "duration({days:1, hours:12})"), ("duration({months:1.5})", "duration({months:1, days:15})"),
      ("date('2024-W01-1')", "date('2024-01-01')"), ("date('0000-01-01')", "date('-0000-01-01')"), ("datetime('2024-06-15T12:00[Asia/Kolkata]')", "datetime('2024-06-15T12:00+05:30')"),
      ("datetime('1900-01-01T00:00[Europe/Amsterdam]')", "datetime('1900-01-01T00:00+00:19:32')")]
for a, b in EQ:
    for op in ("=", "<>", "<", ">", "<="): emit("cmp-equiv", f"{a} {op} {b}", "S")
    raw("agg-distinct-equiv", f"UNWIND [{a}, {b}] AS x RETURN count(DISTINCT x) AS v")
    raw("agg-distinct-equiv", f"UNWIND [{a}, {b}] AS x WITH x ORDER BY x RETURN collect(toString(x)) AS v")
    raw("agg-in-list", f"RETURN {a} IN [{b}] AS v")
for tg in ("D", "LT", "T", "LDT", "DT"):
    for k in range(7):
        vs = sample(BP[tg], 8)
        raw(f"order-{tg}", f"UNWIND [{', '.join(vs)}] AS x RETURN toString(x) AS v ORDER BY x", ordered=True)
        raw(f"order-{tg}-desc", f"UNWIND [{', '.join(vs)}] AS x RETURN toString(x) AS v ORDER BY x DESC", ordered=True)
        if k < 3:
            raw(f"agg-minmax-{tg}", f"UNWIND [{', '.join(vs)}] AS x RETURN toString(min(x)) AS a, toString(max(x)) AS b")
for k in range(10):
    vs = sample(ALLOK["DUR"], 8)
    raw("order-DUR", f"UNWIND [{', '.join(vs)}] AS x RETURN toString(x) AS v ORDER BY x", ordered=True)
    raw("order-DUR-desc", f"UNWIND [{', '.join(vs)}] AS x RETURN toString(x) AS v ORDER BY x DESC", ordered=True)
    raw("agg-minmax-DUR", f"UNWIND [{', '.join(vs)}] AS x RETURN toString(min(x)) AS a, toString(max(x)) AS b")
for k in range(12):
    vs = [v for _, v in sample(ALLV, 5)] + sample(ALLOK["DUR"], 2)
    raw("order-mixed", f"UNWIND [{', '.join(vs)}] AS x RETURN toString(x) AS v ORDER BY x", ordered=True)
    raw("order-mixed-desc", f"UNWIND [{', '.join(vs)}] AS x RETURN toString(x) AS v ORDER BY x DESC", ordered=True)
raw("order-with-null", "UNWIND [date('2024-01-01'), null, date('2023-01-01')] AS x RETURN toString(x) AS v ORDER BY x", ordered=True)
raw("order-with-null", "UNWIND [date('2024-01-01'), null, date('2023-01-01')] AS x RETURN toString(x) AS v ORDER BY x DESC", ordered=True)
for tg in ("D", "T", "DT"):
    raw(f"agg-sum-{tg}", f"UNWIND [{', '.join(sample(BP[tg], 3))}] AS x RETURN sum(x) AS v")
raw("agg-sum-DUR", "UNWIND [duration('P1M'), duration('P1D'), duration('PT1H')] AS x RETURN toString(sum(x)) AS v")
raw("agg-avg-DUR", "UNWIND [duration('P1M'), duration('P1D'), duration('PT1H')] AS x RETURN toString(avg(x)) AS v")
raw("agg-avg-DUR", "UNWIND [duration('P1D'), duration('P2D')] AS x RETURN toString(avg(x)) AS v")
raw("agg-sum-DUR", "UNWIND [duration('PT0.5S'), duration('PT0.5S'), duration('P-1M')] AS x RETURN toString(sum(x)) AS v")
raw("agg-group-by-temporal", "UNWIND [date('2024-01-01'), date('2024-01-01'), date('2024-01-02')] AS x RETURN toString(x) AS d, count(*) AS c ORDER BY d", ordered=True)
raw("agg-group-by-temporal", "UNWIND [datetime('2024-01-01T12:00+01:00'), datetime('2024-01-01T11:00Z'), datetime('2024-01-01T11:00+01:00')] AS x RETURN toString(x) AS d, count(*) AS c ORDER BY d", ordered=True)
raw("agg-group-by-temporal", "UNWIND [duration('P1D'), duration('PT24H'), duration('P1D')] AS x RETURN toString(x) AS d, count(*) AS c ORDER BY d", ordered=True)
raw("list-of-temporal", "RETURN [date('2024-02-29'), date('2024-03-01')] AS v")
raw("list-of-temporal", "RETURN size([date('2024-02-29'), date('2024-03-01')]) AS v")
raw("list-of-temporal", "RETURN toString([date('2024-02-29')][0]) AS v")
raw("list-of-temporal", "RETURN date('2024-03-01') IN [date('2024-02-29'), date('2024-03-01')] AS v")
raw("list-of-temporal", "RETURN [x IN [date('2024-02-29'), date('2024-03-01')] | toString(x + duration('P1D'))] AS v")
raw("list-of-temporal", "RETURN [x IN [date('2024-02-29'), date('2024-03-01')] WHERE x > date('2024-02-29') | toString(x)] AS v")
raw("list-of-temporal", "RETURN toString(date('2024-02-29')) + ' ' + toString(duration('P1D')) AS v")
raw("list-of-temporal", "RETURN date('2024-02-29') + '' AS v")
raw("list-of-temporal", "RETURN '' + date('2024-02-29') AS v")
raw("list-of-temporal", "RETURN toStringOrNull(date('2024-02-29')) AS v")

# ---------------------------------------------------------------- 9. toString of every type (also directly on literals, in lists/maps)
for fn, vals in (("date", DATE_OK), ("localtime", LT_OK), ("time", T_OK), ("localdatetime", LDT_OK), ("datetime", DT_OK), ("duration", DUR_OK)):
    for s in vals[:6]: emit("tostring-direct", f"toString({fn}('{s}'))", "S")
    for s in sample(vals, 3): raw("tostring-in-map", f"RETURN toString({{a: {fn}('{s}')}}.a) AS v")
emit("tostring-null", "toString(null)", "S")

# ---------------------------------------------------------------- 10. stored properties (CREATE, then read back)
NS = 60
nodes = []
for i in range(NS):
    pr = dict(d=R.choice(ALLOK["D"]), lt=R.choice(ALLOK["LT"]), t=R.choice(ALLOK["T"]), ldt=R.choice(ALLOK["LDT"]), dt=R.choice([x for x in ALLOK["DT"] if not x.startswith(("datetime('+", "datetime('-"))]), du=R.choice(ALLOK["DUR"]))  # extended-year datetime strings do not parse in ArcadeDB (pattern C17); keep the stored set free of them
    nodes.append(pr)
    raw("stored-create", f"CREATE (:T {{id:{i}, d:{pr['d']}, lt:{pr['lt']}, t:{pr['t']}, ldt:{pr['ldt']}, dt:{pr['dt']}, du:{pr['du']}, l:[{pr['d']}, {R.choice(ALLOK['D'])}]}})", write=True)
for i in range(NS):
    raw("stored-tostring", f"MATCH (n:T {{id:{i}}}) RETURN toString(n.d) AS a, toString(n.lt) AS b, toString(n.t) AS c, toString(n.ldt) AS d, toString(n.dt) AS e, toString(n.du) AS f, toString(n.l[0]) AS g, toString(n.l[1]) AS h")
    raw("stored-accessors", f"MATCH (n:T {{id:{i}}}) RETURN n.d.year AS a, n.d.week AS b, n.d.weekYear AS c, n.d.dayOfWeek AS d, n.d.ordinalDay AS e, n.lt.nanosecond AS f, n.t.offset AS g, n.t.hour AS h, n.ldt.quarter AS i, n.dt.timezone AS j, n.dt.offset AS k, n.dt.epochSeconds AS l, n.dt.epochMillis AS m, n.dt.hour AS n, n.du.months AS o, n.du.days AS p, n.du.seconds AS q, n.du.nanosecondsOfSecond AS r, n.dt.nanosecond AS s, n.t.minute AS t")
    if i % 2 == 0:
        raw("stored-arith", f"MATCH (n:T {{id:{i}}}) RETURN toString(n.d + n.du) AS a, toString(n.dt + n.du) AS b, toString(n.ldt - n.du) AS c, toString(n.t + n.du) AS d, toString(n.lt - n.du) AS e, toString(duration.between(n.dt, datetime('2024-06-15T12:00[Europe/Paris]'))) AS f, toString(n.du * 2) AS g")
for p in ("d", "lt", "t", "ldt", "dt", "du"):
    raw("stored-order", f"MATCH (n:T) RETURN n.id AS id ORDER BY n.{p}, n.id", ordered=True)
    raw("stored-order", f"MATCH (n:T) RETURN n.id AS id ORDER BY n.{p} DESC, n.id", ordered=True)
    raw("stored-agg", f"MATCH (n:T) RETURN toString(min(n.{p})) AS a, toString(max(n.{p})) AS b, count(DISTINCT n.{p}) AS c, count(n.{p}) AS d")
    raw("stored-group", f"MATCH (n:T) RETURN toString(n.{p}) AS k, count(*) AS c ORDER BY k", ordered=True)
for p, ths in (("d", ["date('2020-01-01')", "date('2024-02-29')", "date('0000-01-01')"]), ("lt", ["localtime('12:30')", "localtime('00:00')"]), ("t", ["time('12:30+01:00')", "time('00:00Z')"]),
               ("ldt", ["localdatetime('2024-01-01T00:00')", "localdatetime('0000-01-01T00:00')"]), ("dt", ["datetime('2024-06-15T12:00Z')", "datetime('1970-01-01T00:00Z')", "datetime('2024-06-15T12:00[Europe/Paris]')"]),
               ("du", ["duration('P1D')", "duration('PT0S')"])):
    for th in ths:
        for op in ("<", ">=", "=", "<>"):
            raw("stored-filter", f"MATCH (n:T) WHERE n.{p} {op} {th} RETURN n.id AS id ORDER BY n.id", ordered=True)
for i in range(0, NS, 3):
    raw("stored-set", f"MATCH (n:T {{id:{i}}}) SET n.dt = n.dt + duration('P1D'), n.d = n.d + duration('P1M'), n.lt = n.lt + duration('PT1H'), n.t = n.t + duration('PT1H') RETURN count(n) AS c", write=True)
    raw("stored-set", f"MATCH (n:T {{id:{i}}}) RETURN toString(n.dt) AS a, toString(n.d) AS b, toString(n.lt) AS c, toString(n.t) AS d")
raw("stored-index-null", "MATCH (n:T) WHERE n.nope IS NULL RETURN count(n) AS c")
raw("stored-collect", "MATCH (n:T) WHERE n.id < 3 RETURN [x IN collect(n.dt) | toString(x)] AS v")
raw("stored-collect", "MATCH (n:T) WHERE n.id < 3 RETURN [x IN collect(n.du) | toString(x)] AS v")
raw("stored-collect", "MATCH (n:T) WHERE n.id < 3 RETURN [x IN collect(n.t) | toString(x)] AS v")
raw("stored-props-map", "MATCH (n:T {id:0}) RETURN [k IN keys(n) WHERE k <> 'id' | k] AS v")

out = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(out, "queries.jsonl"), "w", encoding="utf-8") as f:
    for q in Q: f.write(json.dumps(q, ensure_ascii=False) + "\n")
print("expressions+raw statements:", EID[0], "queries:", len(Q))
print("by template:", dict(sorted(CNT.items())))
