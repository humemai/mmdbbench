#!/usr/bin/env python3
"""REMOVE WHEN: the temporal candidates are filed or dropped.
min_gen.py -> min.jsonl: the smallest expression found for each distinct CANDIDATE pattern, plus controls (marked 'control').
Line format: pattern | kind (T temporal -> toString(E); S scalar; R raw query, ordered when it has ORDER BY) | expression."""
import json
L = """
C01 toString omits :00 seconds|T|localtime('12:30')
C01 toString omits :00 seconds|T|time('12:30+01:00')
C01 toString omits :00 seconds|T|localdatetime('2024-02-29T12:30')
C01 toString omits :00 seconds|T|datetime('2024-02-29T12:30Z')
C01b toString pads the fraction to 3/6/9 digits|T|localtime('12:30:45.1')
C01b toString pads the fraction to 3/6/9 digits|T|time('12:00:00.5Z')
C01b toString pads the fraction to 3/6/9 digits|T|datetime.fromepochmillis(1500)
C02 duration < > <= >=|S|duration('P1D') < duration('P2D')
C02 duration < > <= >=|S|duration('P1D') > duration('PT24H')
C02 control|S|duration('P1D') = duration('PT24H')
C03 duration ordering|R|UNWIND [duration('P1D'), duration('PT25H')] AS x RETURN toString(max(x)) AS v
C03 duration ordering|R|UNWIND [duration('P1D'), duration('PT25H')] AS x RETURN toString(x) AS v ORDER BY x
C03 duration ordering|R|UNWIND [duration('P1M'), duration('P31D')] AS x RETURN toString(x) AS v ORDER BY x
C03 duration ordering|R|UNWIND [duration('P1D'), duration('PT23H')] AS x RETURN toString(x) AS v ORDER BY x
C04 localdatetime against datetime|S|localdatetime('2024-01-01T12:00') = datetime('2024-01-01T12:00Z')
C04 localdatetime against datetime|S|localdatetime('2024-01-01T12:00') < datetime('2024-01-01T13:00Z')
C04 localdatetime against datetime|S|localdatetime('2024-01-01T12:00') IN [datetime('2024-01-01T12:00Z')]
C04 control|S|date('2024-01-01') < datetime('2024-01-01T13:00Z')
C04 control|S|localtime('12:00') < time('13:00Z')
C05 same local time, other offset, same region|S|datetime('2024-10-27T02:30+02:00[Europe/Paris]') = datetime('2024-10-27T02:30+01:00[Europe/Paris]')
C06 order of equal instants Z against [UTC]|S|datetime('2024-01-01T12:00Z') < datetime('2024-01-01T12:00[UTC]')
C06 order of equal instants Z against [UTC]|R|UNWIND [datetime('2024-01-01T12:00Z'), datetime('2024-01-01T12:00[UTC]')] AS x RETURN toString(x) AS v ORDER BY x
C07 duration times or over a number|T|duration('P1D') / 24
C07 duration times or over a number|T|duration('PT1H') * 0.3333333333333333
C07 duration times or over a number|T|duration('PT0.000000001S') * 9223372036854775807
C07 duration times or over a number|T|duration('P1M') / 100
C07 duration times or over a number|T|duration('P1M') * 0.1
C07 control|T|duration('P1D') / 2
C08 duration over zero|T|duration('P1D') / 0.0
C08 duration over zero|T|duration('P1D') / 0
C09 duration.between with zoned datetimes|T|duration.between(datetime('2024-03-30T12:00[Europe/Paris]'), datetime('2024-03-31T12:00[Europe/Paris]'))
C09 duration.between with zoned datetimes|T|duration.between(datetime('2024-10-26T12:00[Europe/Paris]'), datetime('2024-10-27T12:00[Europe/Paris]'))
C09 duration.between with zoned datetimes|T|duration.between(datetime('2024-01-01T00:00[Europe/Paris]'), datetime('2024-07-01T00:00[Europe/Paris]'))
C09 duration.between with zoned datetimes|T|duration.between(datetime('2024-01-01T00:00+01:00'), datetime('2024-07-01T00:00+02:00'))
C09 duration.between with zoned datetimes|T|duration.between(datetime('2024-01-15T12:00[Australia/Lord_Howe]'), datetime('2024-06-15T12:00[UTC]'))
C09 duration.between with zoned datetimes|T|duration.between(date('2024-01-31'), datetime('2024-10-27T01:59[Europe/Paris]'))
C09 duration.between with zoned datetimes|T|duration.between(datetime('2024-01-01T00:00Z'), datetime('2024-07-01T00:00[Europe/Paris]'))
C09 control|T|duration.between(datetime('2024-01-01T00:00Z'), datetime('2024-07-01T00:00Z'))
C10 duration.inDays across a DST change|T|duration.inDays(datetime('2024-03-30T12:00[Europe/Paris]'), datetime('2024-03-31T12:00[Europe/Paris]'))
C10 duration.inDays across a DST change|T|duration.inDays(datetime('2024-10-27T01:59[Europe/Paris]'), datetime('2024-02-29T12:30-12:00'))
C10 duration.inDays across a DST change|T|duration.inDays(datetime('1945-06-01T12:00[Europe/Berlin]'), datetime('9999-12-31T23:59:59.999999999+14:00'))
C10b duration.inMonths at month end|T|duration.inMonths(datetime('2024-01-31T12:00Z'), datetime('2024-03-01T11:59:59Z'))
C10b duration.inMonths at month end|T|duration.inMonths(localdatetime('2024-01-31T23:59:59.999999999'), localdatetime('2024-03-01T00:00'))
C10b duration.inMonths at month end|T|duration.inMonths(date('2024-01-31'), date('2024-03-01'))
C10b control|T|duration.inMonths(date('2024-01-31'), date('2024-02-29'))
C11 map with time: plus nanosecond/millisecond/microsecond|T|localtime({time: localtime('12:30:45.123456789'), nanosecond:5})
C11 map with time: plus nanosecond/millisecond/microsecond|T|localtime({time: localtime('12:30:45.123456789'), millisecond:5})
C11 map with time: plus nanosecond/millisecond/microsecond|T|localtime({time: localtime('12:30:45.123456789'), microsecond:5})
C11 map with time: plus nanosecond/millisecond/microsecond|T|time({time: time('12:30:45.123456789+01:00'), nanosecond:5})
C12 datetime epoch map with timezone|T|datetime({epochSeconds:1700000000, timezone:'Europe/Paris'})
C12 datetime epoch map with timezone|T|datetime({epochSeconds:0, timezone:'+05:30'})
C12 datetime epoch map with timezone|T|datetime({epochMillis:1700000000123, timezone:'Asia/Kolkata'})
C12 control|T|datetime.fromepoch(0, 0)
C13 date map with date: plus dayOfWeek|T|date({date: date('2024-02-29'), dayOfWeek:1})
C13 control|T|date({date: date('2024-02-29'), week:1})
C14 epochSeconds before 1970 with a fraction|S|datetime('1969-12-31T23:59:59.999999999Z').epochSeconds
C14 epochSeconds before 1970 with a fraction|S|datetime('1969-12-31T23:59:59.5Z').epochSeconds
C14 control|S|datetime('1969-12-31T23:59:59.5Z').epochMillis
C15 ORDER BY across temporal types|R|UNWIND [date('2024-01-01'), datetime('2024-01-01T00:00Z')] AS x RETURN toString(x) AS v ORDER BY x
C15 ORDER BY across temporal types|R|UNWIND [time('12:00Z'), localtime('12:00')] AS x RETURN toString(x) AS v ORDER BY x
C15 ORDER BY across temporal types|R|UNWIND [localdatetime('2024-01-01T12:00'), datetime('2024-01-01T12:00Z')] AS x RETURN toString(x) AS v ORDER BY x
C16 sum and avg of durations|R|UNWIND [duration('P1M'), duration('P1D')] AS x RETURN toString(sum(x)) AS v
C16 sum and avg of durations|R|UNWIND [duration('P1M'), duration('P1D')] AS x RETURN toString(avg(x)) AS v
C17 datetime() string with a negative or 5-digit year|T|datetime('-0001-12-31T23:59:59Z')
C17 datetime() string with a negative or 5-digit year|T|datetime('+10000-01-01T00:00Z')
C17 control|T|localdatetime('-0001-12-31T23:59:59')
C17 control|T|date('-0001-12-31')
C17 control|T|datetime({year:-1, month:12, day:31, timezone:'Z'})
C18 date() string forms|T|date('2015-Q3')
C18 date() string forms|T|date('2015-Q2-60')
C18 date() string forms|T|date('2015Q3')
C18 date() string forms|T|date('2024-2-29')
C18 date() string forms|T|date('-0000-01-01')
C19 other time string forms|T|localtime('T12:30')
C19 other time string forms|T|localtime('12:30:45,5')
C19 other time string forms|T|localtime('1:30')
C19 other time string forms|T|localtime('12:3')
C19 other time string forms|T|localtime('12:30:4')
C19 other time string forms|T|time('T12:30+01:00')
C19 other time string forms|T|localdatetime('2024-02-29t12:30')
C19 other time string forms|T|datetime('2024-02-29t12:30Z')
C19 other time string forms|T|localdatetime('2024-Q1-60T10:00')
C19 other time string forms|T|duration('P00010203T040506')
C19 other time string forms|T|duration('p1d')
C20 time() with a zone name|T|time({hour:12, timezone:'UTC'})
C20 time() with a zone name|T|time({hour:12, timezone:'Asia/Tokyo'})
C20 time() with a zone name|T|time.truncate('minute', time('12:30+05:45'), {timezone:'Asia/Tokyo'})
"""
out = []
for i, l in enumerate([x for x in L.strip().split("\n") if x.strip()]):
    pat, kind, e = l.split("|", 2)
    d = dict(id=f"m{i:03d}.v", tmpl=pat)
    if kind == "T": d["q"] = f"RETURN toString({e}) AS v"
    elif kind == "S": d["q"] = f"RETURN {e} AS v"
    else:
        d["q"] = e
        if "ORDER BY" in e: d["ordered"] = True
    out.append(d)
open("min.jsonl", "w").write("".join(json.dumps(d) + "\n" for d in out))
print("min queries:", len(out))
