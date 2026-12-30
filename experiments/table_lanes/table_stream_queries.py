"""Translate the checked qgen parameters of one client, using the existing validation forms."""

from decimal import Decimal
import re

import table_arango_queries as aq
import table_native as nat
import table_surreal_queries as sq


def aql(n, values):
    a = values[0]
    bind = {}
    replacements = {}

    def add(literal, key, value, count=1):
        replacements[literal] = ("@" + key, count)
        bind[key] = value

    def dates(start, end, index, months):
        value = values[index]
        add(f'"{start}"', "start", value)
        add(f'"{end}"', "end", nat.date_plus(value, months=months))

    if n == 1:
        add('"1998-09-02"', "cutoff", nat.date_plus("1998-12-01", days=-int(a)))
    elif n == 2:
        add("15", "size", int(a))
        add('"%BRASS"', "suffix", "%" + values[1])
        add('"EUROPE"', "region", values[2])
    elif n == 3:
        add('"BUILDING"', "segment", a)
        add('"1995-03-15"', "cutoff", values[1], 2)
    elif n == 4:
        dates("1993-07-01", "1993-10-01", 0, 3)
    elif n == 5:
        add('"ASIA"', "region", a)
        dates("1994-01-01", "1995-01-01", 1, 12)
    elif n == 6:
        dates("1994-01-01", "1995-01-01", 0, 12)
        rate = Decimal(values[1])
        add("0.05", "low", float(rate - Decimal("0.01")))
        add("0.07", "high", float(rate + Decimal("0.01")))
        add("24", "quantity", int(values[2]))
    elif n == 7:
        add('"FRANCE"', "first", a, 3)
        add('"GERMANY"', "second", values[1], 3)
    elif n == 8:
        add('"BRAZIL"', "nation", a)
        add('"AMERICA"', "region", values[1])
        add('"ECONOMY ANODIZED STEEL"', "kind", values[2])
    elif n == 9:
        add('"%green%"', "pattern", "%" + a + "%")
    elif n == 10:
        dates("1993-10-01", "1994-01-01", 0, 3)
    elif n == 11:
        add('"GERMANY"', "nation", a, 2)
        add("0.0001", "threshold", float(values[1]))
    elif n == 12:
        add('["MAIL", "SHIP"]', "modes", list(values[:2]))
        dates("1994-01-01", "1995-01-01", 2, 12)
    elif n == 13:
        add('"%special%requests%"', "pattern", "%" + a + "%" + values[1] + "%")
    elif n == 14:
        dates("1995-09-01", "1995-10-01", 0, 1)
    elif n == 15:
        dates("1996-01-01", "1996-04-01", 0, 3)
    elif n == 16:
        add('"Brand#45"', "brand", a)
        add('"MEDIUM POLISHED%"', "prefix", values[1] + "%")
        add("[49, 14, 23, 45, 19, 3, 36, 9]", "sizes", list(map(int, values[2:])))
    elif n == 17:
        add('"Brand#23"', "brand", a)
        add('"MED BOX"', "container", values[1])
    elif n == 18:
        add("300", "quantity", int(a))
    elif n == 19:
        for i, lo in enumerate((1, 10, 20)):
            brand = (12, 23, 34)[i]
            add(f'"Brand#{brand}"', f"brand{i}", values[i])
            number = int(values[i + 3])
            for op, old, key, value in ((">=", lo, "low", number), ("<=", lo + 10, "high", number + 10)):
                literal = f"l.l_quantity {op} {old}"
                name = f"{key}{i}"
                replacements[literal] = (f"l.l_quantity {op} @{name}", 1)
                bind[name] = value
    elif n == 20:
        add('"forest%"', "prefix", a + "%")
        dates("1994-01-01", "1995-01-01", 1, 12)
        add('"CANADA"', "nation", values[2])
    elif n == 21:
        add('"SAUDI ARABIA"', "nation", a)
    elif n == 22:
        add(aq.CODES, "codes", list(values), 2)
    else:
        raise ValueError(n)

    query = aq.AQL[n]
    for literal, (replacement, expected) in replacements.items():
        pattern = re.escape(literal) + (r"(?!\d)" if literal[-1].isdigit() else "")
        query, count = re.subn(pattern, replacement, query)
        if count != expected:
            raise ValueError((n, literal))
    if set(re.findall(r"@(\w+)", query)) != bind.keys():
        raise ValueError(f"Q{n}: bind mismatch")
    return query, bind


def surrealql(n, values):
    """Replace all original tokens in one pass so new values are never replaced again."""
    sql = sq.SURREALQL[n]
    a = values[0]

    def dates(start, end, i, months):
        return {start: values[i], end: nat.date_plus(values[i], months=months)}

    if n == 1:
        replacements = {"1998-09-02": nat.date_plus("1998-12-01", days=-int(a))}
    elif n == 2:
        replacements = {"p_size = 15": "p_size = " + a, "BRASS": values[1], "EUROPE": values[2]}
    elif n == 3:
        replacements = {"BUILDING": a, "1995-03-15": values[1]}
    elif n == 4:
        replacements = dates("1993-07-01", "1993-10-01", 0, 3)
    elif n == 5:
        replacements = {"ASIA": a, **dates("1994-01-01", "1995-01-01", 1, 12)}
    elif n == 6:
        x = Decimal(values[1])
        replacements = {
            **dates("1994-01-01", "1995-01-01", 0, 12),
            "0.05dec": f"{x - Decimal('0.01')}dec",
            "0.07dec": f"{x + Decimal('0.01')}dec",
            "l_quantity < 24": "l_quantity < " + values[2],
        }
    elif n == 7:
        replacements = {"FRANCE": a, "GERMANY": values[1]}
    elif n == 8:
        replacements = {"BRAZIL": a, "AMERICA": values[1], "ECONOMY ANODIZED STEEL": values[2]}
    elif n == 9:
        replacements = {"green": a}
    elif n == 10:
        replacements = dates("1993-10-01", "1994-01-01", 0, 3)
    elif n == 11:
        replacements = {"GERMANY": a, "0.0001dec": values[1] + "dec"}
    elif n == 12:
        replacements = {"'MAIL'": repr(a), "'SHIP'": repr(values[1]), **dates("1994-01-01", "1995-01-01", 2, 12)}
    elif n == 13:
        replacements = {"special.*requests": a + ".*" + values[1]}
    elif n == 14:
        replacements = dates("1995-09-01", "1995-10-01", 0, 1)
    elif n == 15:
        replacements = dates("1996-01-01", "1996-04-01", 0, 3)
    elif n == 16:
        replacements = {
            "Brand#45": a,
            "MEDIUM POLISHED": values[1],
            "49, 14, 23, 45, 19, 3, 36, 9": ", ".join(values[2:]),
        }
    elif n == 17:
        replacements = {"Brand#23": a, "MED BOX": values[1]}
    elif n == 18:
        replacements = {"sum_qty > 300": "sum_qty > " + a}
    elif n == 19:
        replacements = dict(zip(["Brand#12", "Brand#23", "Brand#34"], values[:3], strict=True))
        for lo, num in zip([1, 10, 20], map(int, values[3:]), strict=True):
            replacements[f"q >= {lo} AND q <= {lo + 10}"] = f"q >= {num} AND q <= {num + 10}"
    elif n == 20:
        replacements = {"forest": a, "CANADA": values[2], **dates("1994-01-01", "1995-01-01", 1, 12)}
    elif n == 21:
        replacements = {"SAUDI ARABIA": a}
    elif n == 22:
        replacements = {sq.CODES: repr(list(values))}
    else:
        raise ValueError(n)
    if not all(k in sql for k in replacements):
        raise ValueError(f"Q{n}: unexpected SurrealQL template")
    return re.sub("|".join(map(re.escape, replacements)), lambda match: replacements[match[0]], sql)
