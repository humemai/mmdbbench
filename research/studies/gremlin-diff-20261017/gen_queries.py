# REMOVE WHEN: the gremlin-diff candidates are filed or dropped.
# gen_queries.py OUT.tsv N SEED  -> lines "id<TAB>mode<TAB>query"; mode m = multiset (default), o = ordered, om = ordered incl. map order.
# Deterministic traversals only: no sample/coin/random, no id(), order-dependent output only after order() with a unique tie-break (uid).
import random, sys
from pools import NAMES, TAGS, KINDS, BIGS, DATES

out, N, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
R = random.Random(seed)
ch = R.choice
VP = [("age", "i"), ("score", "d"), ("name", "s"), ("flag", "b"), ("tag", "t"), ("uid", "u"), ("big", "l"), ("ratio", "F"), ("born", "D")]
EP = [("w", "w"), ("ew", "f"), ("kind", "k"), ("ok", "b"), ("uid", "e"), ("since", "D")]
LABS = ["", "", "", '"knows"', '"likes"', '"knows","likes"', '"nope"']
VL = ["person", "thing", "nope"]


NUM = "idufwelF"


def f(x, dbl):
    return repr(float(x)) if dbl else str(x)


def p_num(lo, hi, dbl):
    a, b, c = sorted(R.randint(lo * 2, hi * 2) / 2 if dbl else R.randint(lo, hi) for _ in range(3))
    s = lambda x: f(x, dbl)                                   # same type as the property
    o = lambda x: (str(int(x)) if x == int(x) else repr(x)) if dbl else repr(float(x))   # other numeric type
    n = lambda x: s(x) if R.random() < .75 else o(x)
    return ch([f"P.eq({n(a)})", f"P.neq({n(a)})", f"P.lt({n(b)})", f"P.lte({n(b)})", f"P.gt({n(a)})", f"P.gte({n(b)})",
               f"P.within({n(a)},{n(b)},{n(c)})", f"P.without({n(a)},{n(c)})", f"P.within([{n(a)},{n(b)}])", f"P.within()", f"P.without()",
               f"P.between({n(a)},{n(c)})", f"P.inside({n(a)},{n(c)})", f"P.outside({n(a)},{n(c)})",
               f"P.gt({n(a)}).and(P.lt({n(c)}))", f"P.lt({n(a)}).or(P.gt({n(c)}))", f"P.eq({n(b)}).negate()", f"P.not(P.within({n(a)},{n(b)}))",
               f"P.between({n(a)},{n(a)})", f"P.inside({n(c)},{n(a)})"])


def p_str(pool):
    q = lambda: '"' + ch(pool + ["zed", "Red", "al", "", "x"]) + '"'
    a, b = sorted([q(), q()])
    return ch([f"P.eq({q()})", f"P.neq({q()})", f"P.lt({q()})", f"P.lte({q()})", f"P.gt({q()})", f"P.gte({q()})", f"P.within({a},{b})", f"P.without({a},{b})",
               f"P.between({a},{b})", f"P.inside({a},{b})", f"P.outside({a},{b})",
               f'TextP.startingWith("{ch("aAbcdehgmx")}")', f'TextP.endingWith("{ch("eblnd1 ü")}")', f'TextP.containing("{ch(["li", "a", "ar", "ü", "e", " ", "-", "d", ""])}")',
               f'TextP.notStartingWith("{ch("abcx")}")', f'TextP.notEndingWith("{ch("ebd")}")', f'TextP.notContaining("{ch("aei")}")',
               f'TextP.regex("{ch(["^a.*", ".*e$", "[bc].*", "^$", ".*a.*", "x-[12]"])}")', f'TextP.notRegex("{ch(["^a.*", ".*e$", "^$"])}")',
               f'TextP.startingWith("a").and(TextP.endingWith("e"))', f'TextP.containing("a").or(P.eq({q()}))', f'TextP.startingWith("a").negate()',
               f'P.within({a},{b}).negate()', f'P.gt({a}).and(P.lt({b}))'])


def dt(): return f'datetime("{ch(DATES)}")'


def p_dt():
    a, b = sorted([dt(), dt()])
    return ch([f"P.eq({a})", f"P.neq({a})", f"P.lt({a})", f"P.lte({b})", f"P.gt({a})", f"P.gte({b})", f"P.within({a},{b})", f"P.without({a})", f"P.between({a},{b})", f"P.inside({a},{b})", f"P.outside({a},{b})", f"P.gt({a}).and(P.lt({b}))"])


def p_long():
    a, b = sorted(R.choice(BIGS) for _ in range(2)); n = lambda x: f"{x}L" if R.random() < .6 else (str(x) if abs(x) < 2**31 else f"{x}.0")
    return ch([f"P.eq({n(a)})", f"P.neq({n(a)})", f"P.lt({n(b)})", f"P.lte({n(b)})", f"P.gt({n(a)})", f"P.gte({n(a)})", f"P.within({n(a)},{n(b)})", f"P.without({n(a)})", f"P.between({n(a)},{n(b)})", f"P.inside({n(a)},{n(b)})", f"P.outside({n(a)},{n(b)})", f"P.gt({a}L).and(P.lt({b + 1}L))"])


def p_float():
    a, b = sorted(R.randint(-10, 20) / 2 for _ in range(2)); n = lambda x: f"{x}f" if R.random() < .5 else repr(x)
    return ch([f"P.eq({n(a)})", f"P.neq({n(a)})", f"P.lt({n(b)})", f"P.lte({n(b)})", f"P.gt({n(a)})", f"P.gte({n(a)})", f"P.within({n(a)},{n(b)})", f"P.between({n(a)},{n(b)})", f"P.inside({n(a)},{n(b)})", f"P.outside({n(a)},{n(b)})", f"P.eq({int(a)})"])


def p_bool():
    return ch(["P.eq(true)", "P.eq(false)", "P.neq(true)", "P.neq(false)", "P.within(true)", "P.without(false)", "P.eq(true).negate()", "P.gt(false)"])


def p_for(c):
    return {"i": lambda: p_num(0, 30, False), "d": lambda: p_num(-5, 10, True), "s": lambda: p_str(NAMES), "t": lambda: p_str(TAGS), "k": lambda: p_str(KINDS),
            "b": p_bool, "u": lambda: p_num(0, 199, False), "e": lambda: p_num(1000, 1999, False), "w": lambda: p_num(0, 9, False), "f": lambda: p_num(0, 5, True), "l": p_long, "F": p_float, "D": p_dt}[c]()


def const_for(c):
    return {"i": lambda: str(R.randint(0, 30)), "d": lambda: repr(R.randint(-10, 20) / 2), "s": lambda: '"' + ch(NAMES) + '"', "t": lambda: '"' + ch(TAGS) + '"',
            "k": lambda: '"' + ch(KINDS) + '"', "b": lambda: ch(["true", "false"]), "u": lambda: str(R.randint(0, 199)), "e": lambda: str(R.randint(1000, 1999)),
            "w": lambda: str(R.randint(0, 9)), "f": lambda: repr(R.randint(0, 10) / 2), "l": lambda: f"{ch(BIGS)}L", "F": lambda: f"{R.randint(-10, 20) / 2}f", "D": dt}[c]()


def has_(props, vertex=True):
    k, c = ch(props); r = R.random(); k2, c2 = ch(props)
    if r < .50: return f'.has("{k}",{p_for(c)})'
    if r < .60: return f'.has("{k}")'
    if r < .67: return f'.hasNot("{k}")'
    if r < .73: return f'.has("{k}",{const_for(c)})'
    if r < .78 and vertex: return f'.has("{ch(VL)}","{k}",{p_for(c)})'
    if r < .83: return f'.not(__.has("{k}",{p_for(c)}))'
    if r < .87: return f'.has("{k}",{ch(["P.eq(null)", "P.neq(null)", "null"])})'
    if r < .93: return f'.or(__.has("{k}",{p_for(c)}),__.has("{k2}",{p_for(c2)}))'
    return f'.and(__.has("{k}",{p_for(c)}),__.has("{k2}",{p_for(c2)}))'


def vf():
    r = R.random()
    if r < .55: return has_(VP)
    if r < .62: return f'.hasLabel("{ch(VL)}")'
    if r < .66: return f'.hasLabel("person","thing")'
    if r < .70: return f'.has(T.label,{ch(["P.within(\"person\")", "P.neq(\"thing\")", "\"person\""])})'
    if r < .74: return f'.hasLabel(P.within("person","nope"))'
    if r < .84: return f'.where(__.{ch(["out", "in", "both"])}({ch(LABS)}).count().is({p_num(0, 8, False)}))'
    if r < .90: return f'.where(__.{ch(["outE", "inE", "bothE"])}({ch(LABS)}){has_(EP, False)})'
    if r < .95: return f'.where(__.{ch(["out", "in", "both"])}({ch(LABS)}){has_(VP)})'
    return f'.where(__.values("{ch(["age", "score", "w"])}").is({p_num(0, 30, False)}))'


def ef():
    r = R.random()
    if r < .55: return has_(EP, False)
    if r < .70: return f'.hasLabel("{ch(["knows", "likes", "nope"])}")'
    if r < .80: return f'.where(__.outV(){has_(VP)})'
    if r < .90: return f'.where(__.inV(){has_(VP)})'
    return f'.where(__.bothV(){has_(VP)})'


def vsrc(maxf=2):
    return "g.V()" + "".join(vf() for _ in range(ch([0, 0, 1, 1, 2][:2 + maxf])))


def esrc(maxf=2):
    return "g.E()" + "".join(ef() for _ in range(ch([0, 0, 1, 1, 2][:2 + maxf])))


def sv():     # small start set (deep traversals)
    a, b, c = (R.randint(0, 199) for _ in range(3))
    return ch([f'g.V().has("uid",P.lt({R.randint(1, 8)}))', f'g.V().has("uid",P.within({a},{b},{c}))', f'g.V().has("uid",{a})',
               f'g.V().hasLabel("thing").has("uid",P.lt({R.randint(125, 135)}))', f'g.V().has("uid",P.between({a // 2},{a // 2 + 4}))'])


def mv():
    return f'.{ch(["out", "in", "both"])}({ch(LABS)})'


def ev():
    return f'.{ch(["outE", "inE", "bothE"])}({ch(LABS)})'


def vstep():
    r = R.random()
    return mv() if r < .7 else mv() + (has_(VP) if r < .85 else vf())


def chain(k):
    return "".join(vstep() for _ in range(k))


def lim(vals=True):   # ordering-dependent tail applied after a unique order
    n, m = R.randint(0, 12), R.randint(0, 6)
    return ch([f".limit({n})", f".range({m},{m + n})", f".skip({n})", f".tail({n})", f".limit(0)", f".range(0,0)", f".skip(1000)", f".tail(0)", f".range({n},{m})"])


def vprop(vertex=True):
    return ch(VP if vertex else EP)


def red(c):   # reducer valid for property code
    if c in NUM: return ch([".sum()", ".min()", ".max()", ".mean()", ".count()", ".dedup().count()", ".fold()", ".dedup().sum()", ".dedup().mean()"])
    return ch([".min()", ".max()", ".count()", ".dedup().count()", ".fold()", ".dedup().fold()"])


def default_for(c):
    return {"i": "-1", "d": "-99.0", "s": '"-"', "t": '"-"', "k": '"-"', "b": "false", "u": "-1", "e": "-1", "w": "-1", "f": "-1.0", "l": "-7L", "F": "-7.0f", "D": 'datetime("1999-01-01T00:00:00Z")'}[c]


def keyby(vertex=True):   # a "group key" by()-argument
    k, c = ch(VP if vertex else EP)
    return ch([f'T.label', '__.label()', f'__.coalesce(__.values("{k}"),__.constant({default_for(c)}))', f'__.out().count()', f'__.in().count()', f'__.both().count()',
               f'__.outE().count()', f'__.values("uid")', f'__.constant("k")']) if vertex else \
        ch([f'T.label', '__.label()', f'__.coalesce(__.values("{k}"),__.constant({default_for(c)}))', f'__.constant("k")', '__.inV().count()', '__.outV().values("uid")'])


def order_by_vertex():   # fully determined vertex order
    k, c = ch(VP); d = ch(["Order.asc", "Order.desc"]); d2 = ch(["Order.asc", "Order.desc"])
    return ch([f'.order().by("uid",{d})',
               f'.order().by(__.coalesce(__.values("{k}"),__.constant({default_for(c)})),{d}).by("uid",{d2})',
               f'.order().by(__.out().count(),{d}).by("uid",{d2})',
               f'.order().by(__.both().count(),{d}).by(__.values("uid"),{d2})',
               f'.order().by(__.label(),{d}).by("uid",{d2})',
               f'.order().by(T.label,{d}).by("uid",{d2})',
               f'.order().by(__.outE("knows").count(),{d}).by(__.inE().count(),{d2}).by("uid")',
               f'.has("{k}").order().by("{k}",{d}).by("uid",{d2})'])


F = []
def fam(w=1):
    def d(fn): F.extend([fn] * w); return fn
    return d


@fam(2)
def f_count(): return f"{vsrc()}.count()", "m"
@fam(2)
def f_countE(): return f"{esrc()}.count()", "m"
@fam(3)
def f_values_red():
    k, c = vprop(); return f'{vsrc()}.values("{k}"){red(c)}', "m"
@fam(2)
def f_values_red_e():
    k, c = vprop(False); return f'{esrc()}.values("{k}"){red(c)}', "m"
@fam(2)
def f_values_multi():
    return f'{vsrc()}.values("{ch(["age", "score"])}","{ch(["name", "uid", "flag"])}"){ch(["", ".count()", ".dedup()", ".dedup().count()", ".fold()"])}', "m"
@fam(2)
def f_values_ordered():
    k, c = vprop(); d = ch(["", "Order.asc", "Order.desc"])
    return f'{vsrc()}.values("{k}").order(){".by(" + d + ")" if d else ""}{ch(["", lim(), ".dedup()", ".dedup()" + lim()])}', "o"
@fam(3)
def f_groupcount():
    return f'{vsrc()}.groupCount().by({keyby()})', "m"
@fam(2)
def f_groupcount_e():
    return f'{esrc()}.groupCount().by({keyby(False)})', "m"
@fam(3)
def f_group():
    k, c = vprop()
    val = ch(['__.count()', f'__.values("{k}"){ch([".sum()", ".max()", ".min()", ".fold()", ".dedup().count()", ".mean()"] if c in NUM else [".max()", ".min()", ".fold()", ".dedup().count()"])}',
              '__.values("uid").fold()', '__.out().count()', '__.values("uid").max()', '__.fold()', '__.limit(1).count()', '__.out().dedup().count()', '__.groupCount().by(T.label)'])
    return f'{vsrc()}.group().by({keyby()}).by({val})', "m"
@fam(1)
def f_group_nobyval():
    return f'{vsrc()}.group().by({keyby()})', "m"
@fam(1)
def f_group_e():
    return f'{esrc()}.group().by({keyby(False)}).by({ch(["__.count()", "__.values(\"uid\").fold()", "__.values(\"w\").sum()", "__.inV().values(\"uid\").max()", "__.fold()"])})', "m"
@fam(4)
def f_order_limit():
    proj = ch(['.values("uid")', '', '.valueMap("name","age")', '.elementMap("age")', '.values("name")', '.label()', '.out().count()', '.project("u","d").by("uid").by(__.both().count())'])
    return f'{vsrc()}{order_by_vertex()}{lim()}{proj}', "o"
@fam(2)
def f_order_edges():
    d = ch(["Order.asc", "Order.desc"]); k = ch(["w", "ew"])
    return f'{esrc()}{ch([f".order().by(\"uid\",{d})", f".has(\"{k}\").order().by(\"{k}\",{d}).by(\"uid\")", f".order().by(__.coalesce(__.values(\"{k}\"),__.constant(-1)),{d}).by(\"uid\")", f".order().by(__.inV().values(\"uid\"),{d}).by(\"uid\")"])}{lim()}{ch([".values(\"uid\")", "", ".label()", ".inV().values(\"uid\")", ".outV().values(\"uid\")"])}', "o"
@fam(2)
def f_order_shuffle_dedup():
    return f'{sv()}{chain(R.randint(1, 2))}.dedup(){order_by_vertex()}{lim()}.values("uid")', "o"
@fam(4)
def f_chain_vals():
    return f'{sv()}{chain(R.randint(1, 3))}{ch([".values(\"uid\")", ".count()", ".dedup().count()", ".dedup().values(\"uid\")", ".label()", ".groupCount().by(\"uid\")", ".values(\"age\").sum()", ".values(\"name\").dedup()", ".groupCount().by(T.label)"])}', "m"
@fam(3)
def f_chain_any():
    return f'{vsrc(1)}{chain(R.randint(1, 2))}{ch([".count()", ".dedup().count()", ".values(\"uid\").sum()", ".values(\"uid\").max()", ".groupCount().by(T.label)", ".label().dedup()"])}', "m"
@fam(3)
def f_edges_nav():
    nav = ch([f'{ev()}.inV()', f'.outE({ch(LABS)[:]}).inV()', f'{ev()}.outV()', '.bothE().otherV()', '.outE().inV().outE().inV()', '.inE().outV().inE().outV()', '.bothE().bothV()', '.outE().bothV()',
              f'.outE({ch(LABS)}).otherV()'])
    return f'{sv()}{nav}{ch([".values(\"uid\")", ".count()", ".dedup().count()", ".dedup().values(\"uid\")", ".groupCount().by(\"uid\")", ".label().groupCount()"])}', "m"
@fam(3)
def f_edge_props():
    k, c = vprop(False)
    return f'{sv()}{ev()}{has_(EP, False)}{ch([f".values(\"{k}\"){red(c)}", ".count()", ".label().groupCount()", f".groupCount().by(\"{k}\")" if False else ".valueMap()", ".elementMap()", ".properties()", ".properties(\"w\",\"ew\").value().fold()"])}', "m"
@fam(4)
def f_path():
    end = ch([".path()", '.path().by("uid")', '.path().by("uid").by("name")' if False else '.path().by("uid")', '.path().by(T.label)', '.path().count(Scope.local)', '.path().unfold().count()',
              '.simplePath().path().by("uid")', '.cyclicPath().path().by("uid")', '.simplePath().count()', '.cyclicPath().count()', '.path().by("uid").unfold().dedup().count()'])
    return f'{sv()}{chain(R.randint(1, 3))}{end}', "m"
@fam(2)
def f_path_edges():
    return f'{sv()}{ev()}.inV(){chain(R.randint(0, 1))}{ch([".path()", ".path().by(\"uid\")", ".path().by(\"uid\").by(\"uid\")", ".simplePath().path().by(\"uid\")", ".cyclicPath().count()", ".tree().by(\"uid\")"])}', "m"
@fam(3)
def f_path_as():
    a = ch([('.as("a")' + mv() + '.as("b")' + mv() + '.as("c")', ['.path().by("uid")', '.path().from("a").to("b").by("uid")', '.path().from("b").by("uid")', '.path().to("b").by("uid")', '.path()', '.simplePath().from("a").to("b").path().by("uid")', '.simplePath().by("uid").path()' if False else '.path().from("a").to("c").count(Scope.local)']),
            ('.as("a")' + mv() + '.as("b")', ['.path().by("uid")', '.path()', '.cyclicPath().from("a").count()', '.path().from("a").to("b")'])])
    return f'{sv()}{a[0]}{ch(a[1])}', "m"
@fam(2)
def f_tree():
    return f'{sv()}{chain(R.randint(1, 2))}.tree().by({ch(["\"uid\"", "T.label", "__.label()"])})', "m"
@fam(5)
def f_repeat():
    n = R.randint(0, 3); body = ch([f'__.out({ch(LABS)})', f'__.in({ch(LABS)})', f'__.both({ch(LABS)})', f'__.out().out()', f'__.out().dedup()', f'__.out(){has_(VP)}', '__.both().simplePath()', '__.outE().inV()'])
    if "both()" in body and "out" not in body and n == 3: n = 2
    if (body in ('__.both().simplePath()', '__.out().out()', '__.outE().inV()') or 'both' in body) and n >= 3: n = 2
    if body == '__.out().out()' and n == 2 and R.random() < .6: n = 1
    src = sv() if n >= 2 else vsrc(1)
    r = R.random()
    if r < .35: rep = f'.repeat({body}).times({n})'
    elif r < .55: rep = f'.repeat({body}).times({n}).emit()'
    elif r < .70: rep = f'.emit().repeat({body}).times({n})'
    elif r < .80: rep = f'.repeat({body}).emit({"__.has(\"age\",P.gt(15))" if R.random() < .5 else "__.hasLabel(\"thing\")"}).times({n})'
    elif r < .90: rep = f'.repeat({body}).until(__.loops().is({max(n, 1)}))'
    else: rep = f'.repeat({body}).until({ch(["__.has(\"name\",\"alice\")", "__.hasLabel(\"thing\")", "__.has(\"tag\")", "__.out().count().is(0)"])}).limit(0)' if False else f'.times({n}).repeat({body})'
    if "until" in rep and "both" in body and "simplePath" not in body: rep = rep.replace(f"loops().is({max(n,1)})", "loops().is(2)")
    ends = ['.count()', '.dedup().count()', '.values("uid")', '.dedup().values("uid")', '.groupCount().by("uid")', '.label().groupCount()'] + ([] if "dedup" in body else ['.path().by("uid")'])
    end = ch(ends)
    return f'{src}{rep}{end}', "m"
@fam(2)
def f_repeat_until_has():
    cond = ch(['__.has("uid",P.gt(150))', '__.hasLabel("thing")', '__.has("tag")', '__.has("name","alice")', '__.out().count().is(0)', '__.has("age",P.lt(5))'])
    mode = ch(['.until(__.or(%s,__.loops().is(3))).repeat(__.out())', '.repeat(__.out()).until(__.or(%s,__.loops().is(3)))', '.repeat(__.out()).emit().until(__.or(%s,__.loops().is(3)))'])
    body = mode % cond
    return f'g.V().has("uid",P.lt({R.randint(2, 6)})){body}{ch([".count()", ".dedup().count()", ".path().by(\"uid\").count()", ".dedup().values(\"uid\")"])}', "m"
@fam(4)
def f_union():
    br = lambda: ch(['__.out()', '__.in()', '__.both()', '__.identity()', '__.out().out()', f'__.out({ch(LABS)}){has_(VP)}', '__.values("age")', '__.constant(7)', '__.outE().inV()', '__.not(__.identity())', '__.fold().unfold()'])
    # branches must be type-compatible for values(): use uid projection
    b1, b2 = br(), br()
    return f'{sv()}.union({b1},{b2}){ch([".count()", ".dedup().count()", ".groupCount()", ".fold().count(Scope.local)", ".map(__.constant(1)).sum()"])}', "m"
@fam(3)
def f_union_vals():
    br = lambda: ch(['__.out().values("uid")', '__.in().values("uid")', '__.values("uid")', '__.values("age")', '__.out().values("age")', '__.both().label()', '__.constant(-1)', '__.outE().values("w")'])
    return f'{vsrc(1)}.union({br()},{br()}{"," + br() if R.random() < .3 else ""}){ch([".count()", ".dedup()", ".groupCount()", ".fold()", ".sum()", ".max()", ".min()"])}', "m"
@fam(4)
def f_coalesce():
    br = lambda: ch(['__.out("knows")', '__.in("likes")', '__.out("likes")', '__.both()', '__.identity()', '__.not(__.identity())', f'__.out(){has_(VP)}', '__.outE().inV()', '__.constant(0)'])
    return f'{vsrc(1)}.coalesce({br()},{br()}{"," + br() if R.random() < .3 else ""}){ch([".count()", ".dedup().count()", ".groupCount()", ".map(__.constant(1)).sum()"])}', "m"
@fam(3)
def f_coalesce_vals():
    return f'{vsrc()}.coalesce(__.values("{ch(["age", "name", "score", "tag"])}"),__.values("{ch(["uid", "flag", "name"])}"),__.constant("none")){ch(["", ".count()", ".dedup()", ".groupCount()", ".fold()", ".dedup().count()"])}', "m"
@fam(3)
def f_optional():
    return f'{sv()}.optional(__.{ch(["out", "in", "both"])}({ch(LABS)}){has_(VP) if R.random() < .4 else ""}){ch([".count()", ".dedup().count()", ".values(\"uid\")", ".path().by(\"uid\")", ".groupCount().by(\"uid\")", ".dedup().values(\"uid\")"])}', "m"
@fam(1)
def f_optional_local():
    return f'{sv()}.optional(__.out().out()){ch([".count()", ".path().by(\"uid\")"])}', "m"
@fam(4)
def f_choose():
    cond = ch([f'__.has("age",{p_num(0, 30, False)})', f'__.hasLabel("person")', f'__.out().count().is({p_num(0, 6, False)})', '__.has("name")', f'__.values("age").is({p_num(0, 30, False)})', '__.out("knows")', '__.in().has("flag",true)'])
    yes = ch(['__.out()', '__.in()', '__.both()', '__.identity()']); no = ch(['__.out()', '__.in()', '__.both()', '__.identity()', '__.not(__.identity())'])
    return f'{vsrc(1)}.choose({cond},{yes},{no}){ch([".count()", ".dedup().count()", ".groupCount().by(T.label)", ".values(\"uid\").sum()"])}', "m"
@fam(2)
def f_choose_value():
    return f'{vsrc(1)}.choose({ch(["__.has(\"age\",P.gt(15))", "__.hasLabel(\"thing\")", "__.has(\"flag\",true)"])},__.constant("hi"),__.constant("lo")){ch([".groupCount()", ".count()", ".fold()"])}', "m"
@fam(3)
def f_choose_option():
    opts = ch(['.option("person",__.values("uid")).option("thing",__.constant(-1))', '.option("person",__.out().count()).option(Pick.none,__.constant(0))', '.option("person",__.values("name")).option("thing",__.values("tag"))',
               '.option("thing",__.out()).option(Pick.none,__.identity())'])
    sel = ch(['__.label()', '__.values("flag")', '__.out().count()' if False else '__.values("age")'])
    if "thing" not in opts or sel != '__.label()': sel = '__.label()'
    return f'{vsrc(1)}.choose({sel}){opts}{ch(["", ".count()", ".groupCount()", ".fold()"])}', "m"
@fam(4)
def f_where_not_and_or():
    c = ch([f'.where(__.out({ch(LABS)}){has_(VP)})', f'.not(__.out({ch(LABS)}))', f'.not(__.in({ch(LABS)}){has_(VP)})', f'.and(__.out(),__.in())', f'.or(__.out("knows"),__.in("likes"))',
            f'.and(__.has("age"),__.has("score"),__.has("name"))', f'.or(__.has("tag"),__.has("flag",true))', f'.where(__.out().out().count().is({p_num(0, 40, False)}))',
            f'.where(__.outE("knows").count().is({p_num(0, 8, False)}))', f'.where(__.both().where(__.out()))', f'.not(__.and(__.out(),__.has("age")))', f'.not(__.or(__.has("age",P.lt(10)),__.has("name")))',
            f'.where(__.not(__.out()))', f'.where(__.outE().inV().has("age",{p_num(0, 30, False)}))', f'.where(__.out().out().has("uid",P.lt(10)))'])
    return f'{vsrc(1)}{c}{ch([".count()", ".values(\"uid\")", ".label().groupCount()", ".dedup().count()"])}', "m"
@fam(5)
def f_as_where():
    cmp = ch(["P.neq", "P.eq", "P.lt", "P.gt", "P.lte", "P.gte"]); n = R.randint(1, 3)
    mids = "".join(f'{mv()}.as("{x}")' for x in "bcd"[:n])
    last = "bcd"[n - 1]
    r = R.random()
    if r < .5: w = f'.where("a",{cmp}("{last}")).by("uid")'
    elif r < .7: w = f'.where("a",{ch(["P.neq", "P.eq"])}("{last}"))'
    elif r < .85: w = f'.where({ch(["P.neq", "P.eq"])}("a"))'
    else: w = f'.where("{last}",{ch(["P.eq", "P.neq"])}("a")).where(__.as("{last}").out())'
    return f'{sv()}.as("a"){mids}{w}{ch([f".select(\"a\",\"{last}\").by(\"uid\")", ".count()", f".select(\"{last}\").by(\"uid\")", ".select(\"a\").dedup().count()"])}', "m"
@fam(4)
def f_select():
    n = R.randint(1, 3); labs = "abc"[:n + 1]
    mids = "".join(f'{mv()}.as("{x}")' for x in labs[1:])
    sel = ch([f'.select("a","{labs[-1]}")', f'.select("{labs[-1]}")', '.select("a")', f'.select(Pop.first,"a")', f'.select(Pop.last,"{labs[-1]}")'])
    by = ch(['.by("uid")', '.by(T.label)', '.by(__.out().count())', '.by(__.coalesce(__.values("age"),__.constant(-1)))', '.by(__.values("uid").fold())', ''])
    if "Pop" in sel and by == "": by = ".by('uid')".replace("'", '"')
    return f'{sv()}.as("a"){mids}{sel}{by}{ch(["", ".count()", ".dedup().count()", ".fold()"])}', "m"
@fam(2)
def f_select_pop():
    p = ch(["Pop.first", "Pop.last", "Pop.all", "Pop.mixed"]); a = f'.as("a"){mv()}.as("a"){mv()}.as("a")'
    return f'{sv()}{a}.select({p},"a"){ch([".count()", ".unfold().count()", ".unfold().values(\"uid\").sum()" if p in ("Pop.all", "Pop.mixed") else ".values(\"uid\")", ".fold().count(Scope.local)"])}', "m"
@fam(3)
def f_select_keys():
    return f'{vsrc(1)}.{ch(["groupCount().by(T.label)", "groupCount().by(__.out().count())", "group().by(T.label).by(__.count())", "valueMap(\"age\",\"name\")"])}.select({ch(["Column.keys", "Column.values"])}){ch(["", ".unfold()", ".unfold().count()", ".unfold().dedup().count()"])}', "m"
@fam(3)
def f_fold_unfold():
    k, c = vprop()
    return f'{vsrc()}.values("{k}").fold(){ch([".unfold().count()", ".count(Scope.local)", f".sum(Scope.local)" if c in NUM else ".count(Scope.local)", f".max(Scope.local)", f".min(Scope.local)", f".mean(Scope.local)" if c in NUM else ".count(Scope.local)", ".unfold().dedup().count()", ".order(Scope.local)", ".order(Scope.local).by(Order.desc)", ".order(Scope.local).limit(Scope.local,3)", ".order(Scope.local).tail(Scope.local,2)", ".order(Scope.local).range(Scope.local,1,4)", ".order(Scope.local).skip(Scope.local,2)", ".dedup(Scope.local)" if False else ".unfold().dedup().fold().count(Scope.local)"])}', "o"
@fam(2)
def f_fold_seed():
    return f'{vsrc()}.values("{ch(["age", "uid", "score"])}").fold({ch(["0", "0L", "0.0", "100"])},Operator.{ch(["sum", "max", "min"])})', "m"
@fam(2)
def f_fold_elements():
    return f'{vsrc(1)}{ch([".out()", ".in()", ""])}.fold(){ch([".unfold().count()", ".count(Scope.local)", ".unfold().dedup().count()", ".unfold().values(\"uid\").sum()", ".map(__.unfold().values(\"uid\").max())"])}', "m"
@fam(4)
def f_project():
    parts = [f'__.coalesce(__.values("{k}"),__.constant({default_for(c)}))' for k, c in VP[:5]] + ['__.out().count()', '__.in().count()', '__.both().dedup().count()', '__.outE().values("w").sum()', '__.label()', '__.values("uid")', '__.out().values("uid").fold()', '__.constant(1)']
    ks = ["p", "q", "r"][:R.randint(1, 3)]
    return f'{vsrc(1)}.project({",".join(chr(34) + k + chr(34) for k in ks)}){"".join(".by(" + ch(parts) + ")" for _ in ks)}{ch(["", ".count()", ".select(\"p\")", ".select(Column.keys)"])}', "m"
@fam(2)
def f_project_e():
    return f'{esrc(1)}.project("a","b").by({ch(["__.inV().values(\"uid\")", "__.outV().values(\"uid\")", "__.label()", "__.coalesce(__.values(\"w\"),__.constant(-1))", "__.values(\"uid\")"])}).by({ch(["__.bothV().count()", "__.outV().out().count()", "__.coalesce(__.values(\"kind\"),__.constant(\"-\"))", "__.label()"])})', "m"
@fam(3)
def f_math():
    # NaN/Infinity make sum/mean order dependent inside TinkerPop itself (checked), so domain-unsafe functions only on non-negative inputs
    prop = ch(["age", "score", "uid"])
    safe = ["_ + 1", "_ * 2", "_ - 3", "_ / 2", "_ * _", "abs(_)", "_ ^ 2", "ceil(_ / 3)", "floor(_ / 3)", "max(_, 10)", "min(_, 10)", "-_", "_ + 1.5", "(_ + 3) * 2", "_ % 3"]
    ex = ch(safe) if prop == "score" else ch(safe + ["sqrt(_)", "log(_ + 1)", "_ ^ 0.5"])
    return f'{vsrc(1)}.values("{prop}").math("{ex}"){ch(["", ".sum()", ".max()", ".count()", ".dedup().count()", ".mean()"])}', "m"
@fam(2)
def f_math_vars():
    ex = ch(["a + b", "a - b", "a * b", "a / (b + 1)", "a + b * 2", "max(a, b)", "abs(a - b)"])
    return f'{sv()}.has("age").as("a").{ch(["out", "in", "both"])}({ch(LABS)}).has("age").as("b").math("{ex}").by("age"){ch(["", ".sum()", ".count()", ".max()", ".dedup().count()"])}', "m"
@fam(2)
def f_math_count():
    return f'{vsrc(1)}.map(__.out().count()).math("{ch(["_ + 1", "_ * 3", "_ / 2", "sqrt(_)", "log(_ + 1)"])}"){ch(["", ".sum()", ".max()", ".dedup()"])}', "m"
@fam(3)
def f_aggregate():
    r = R.random(); s = "aggregate"
    if r < .25: q = f'{sv()}.{s}("x").cap("x")'
    elif r < .45: q = f'{sv()}.{s}("x"){mv()}.{s}("y").cap("x","y")'
    elif r < .70: q = f'{sv()}.aggregate("x"){mv()}.where(P.{ch(["within", "without"])}("x")){ch([".count()", ".values(\"uid\")", ".dedup().count()"])}'
    elif r < .80: q = f'{sv()}.aggregate("x").by("uid").cap("x")'
    elif r < .90: q = f'{vsrc(1)}.groupCount("m").by({ch(["T.label", "\"age\"" if False else "__.out().count()"])}).cap("m")'
    else: q = f'{vsrc(1)}.aggregate("x").by("uid").cap("x")'
    return q, "m"
@fam(2)
def f_aggregate_where():
    return f'{sv()}.aggregate("x").{ch(["out", "in", "both"])}({ch(LABS)}).{ch(["out", "in", "both"])}({ch(LABS)}).where(P.{ch(["within", "without"])}("x")).dedup().{ch(["count()", "values(\"uid\")"])}', "m"
@fam(2)
def f_sidefx():
    return f'{sv()}{mv()}.sideEffect(__.out().aggregate("x")).cap("x").unfold().dedup().count()' if R.random() < .5 else f'{vsrc(1)}.sideEffect(__.out().count()).{ch(["count()", "values(\"uid\").sum()"])}', "m"
@fam(3)
def f_local():
    inner = ch(['__.out().count()', '__.out().limit(1).count()', '__.values("age").fold()', '__.outE().values("w").sum()', '__.outE().values("w").max()', '__.both().dedup().count()',
                '__.out().values("age").mean()', '__.outE().order().by("uid").limit(2).values("uid").fold()', '__.out().order().by("uid",Order.desc).limit(1).values("uid")',
                '__.outE().order().by("uid").tail(2).values("uid").fold()', '__.out().dedup().order().by("uid").range(1,3).values("uid").fold()', '__.inE().count()', '__.out().out().dedup().count()',
                '__.out().groupCount().by("uid").unfold().count()', '__.both().label().dedup().fold()', '__.outE().order().by("uid").skip(1).values("uid").fold()'])
    return f'{vsrc(1)}.local({inner}){ch(["", ".count()", ".fold()"]) if "fold" not in inner else ch(["", ".count()"])}', "m"
@fam(2)
def f_local_order():
    return f'{vsrc(1)}.local({ch(["__.out()", "__.in()", "__.both()"])}{order_by_vertex()}{lim()}.values("uid").fold())', "m"
@fam(3)
def f_vm():
    sel = ch(['.valueMap()', '.valueMap("age","name")', '.valueMap("nope")', '.valueMap("score","flag","tag")', '.elementMap()', '.elementMap("age")', '.elementMap("age","score","name")', '.valueMap().with(WithOptions.tokens)',
              '.valueMap("age").with(WithOptions.tokens,WithOptions.labels)', '.elementMap("nope")', '.valueMap("age").by(__.unfold())', '.valueMap().unfold()', '.elementMap().unfold().count()',
              '.properties()', '.properties("age")', '.properties("age","name")', '.properties().key()', '.properties().value()', '.properties("score").value()', '.properties().hasKey("age")', '.properties().hasKey(P.within("age","name"))',
              '.properties().hasValue(P.gt(10))', '.properties("age").hasValue(P.gt(10)).count()', '.properties().key().dedup()', '.properties().count()', '.properties("age").key()', '.valueMap().count(Scope.local)',
              '.valueMap().select(Column.keys).unfold().groupCount()', '.properties().group().by(__.key()).by(__.count())' if False else '.properties().groupCount().by(__.key())', '.propertyMap("age")'])
    return f'{vsrc()}{sel}', "m"
@fam(3)
def f_vm_e():
    sel = ch(['.valueMap()', '.valueMap("w","kind")', '.elementMap()', '.elementMap("w")', '.properties()', '.properties("w")', '.properties("w","ew").value()', '.properties().key().dedup()', '.valueMap().with(WithOptions.tokens)', '.properties("w").hasValue(P.gt(3)).count()',
              '.properties().hasKey("w").count()'])
    return f'{esrc()}{sel}', "m"
@fam(2)
def f_vm_labels():
    return f'{vsrc()}.hasLabel("{ch(["person", "thing"])}").label()' + ch([".dedup()", "", ".groupCount()", ".count()"]), "m"
@fam(3)
def f_dedup():
    r = R.random()
    if r < .25: q = f'{sv()}{chain(R.randint(1, 2))}.dedup()'
    elif r < .45: q = f'{vsrc()}.dedup().by({ch(["T.label", "__.label()", "\"flag\"" if False else "__.out().count()", "__.has(\"age\")", "__.coalesce(__.values(\"age\"),__.constant(-1))"])}).count()'
    elif r < .60: q = f'{sv()}.as("a"){mv()}.as("b").dedup("a","b").count()'
    elif r < .70: q = f'{sv()}.as("a"){mv()}.as("b"){mv()}.dedup("a").count()'
    elif r < .80: q = f'{sv()}{ev()}.dedup()'
    elif r < .90: q = f'{vsrc(1)}.values("{ch(["age", "name", "score", "flag", "tag"])}").dedup()'
    else: q = f'{sv()}{chain(2)}.dedup().by(T.label).count()'
    return q + ch([".count()", ".values(\"uid\")", ".label()", ""]) if r < .25 or .70 <= r < .80 else q, "m"
@fam(3)
def f_dedup_scope():
    return f'{vsrc(1)}.values("{ch(["age", "name", "score"])}").fold().dedup(Scope.local){ch([".unfold().count()", ".count(Scope.local)", ".unfold().sum()" if False else ".unfold().count()"])}', "m"
@fam(3)
def f_is():
    return f'{vsrc(1)}.{ch(["values(\"age\")", "values(\"score\")", "out().count()", "outE().count()", "both().count()", "values(\"uid\")"])}.is({ch([p_num(0, 30, False), p_num(-5, 10, True), str(R.randint(0, 10)), repr(float(R.randint(0, 10)))])}){ch(["", ".count()", ".sum()", ".fold()"])}', "m"
@fam(2)
def f_is_count():
    return f'{vsrc(1)}.count().is({p_num(0, 200, False)})', "m"
@fam(3)
def f_edge_cases_range():
    return f'{vsrc(1)}.order().by("uid"){ch([".limit(-1)", ".range(2,-1)", ".range(-1,2)", ".skip(-1)", ".tail(-1)" if False else ".tail(1)", ".range(3,3)", ".range(0,1000)", ".limit(1000)", ".skip(0)", ".tail(1000)", ".range(1,1)"])}.values("uid")', "o"
@fam(2)
def f_scope_limit():
    return f'{vsrc(1)}{ch([".out()", ".in()", ".both()"])}.dedup().order().by("uid").values("uid").fold(){ch([".limit(Scope.local,3)", ".range(Scope.local,1,4)", ".tail(Scope.local,2)", ".skip(Scope.local,5)", ".limit(Scope.local,0)", ".tail(Scope.local,0)", ".range(Scope.local,2,2)", ".tail(Scope.local,1000)"])}', "o"
@fam(3)
def f_groupcount_order_local():
    gc = ch([f'groupCount().by({ch(["T.label", "__.out().count()", "__.coalesce(__.values(\"age\"),__.constant(-1))", "__.coalesce(__.values(\"name\"),__.constant(\"-\"))"])})', 'group().by(T.label).by(__.count())'])
    o = ch([".order(Scope.local).by(Column.values,Order.desc).by(Column.keys,Order.asc)", ".order(Scope.local).by(Column.keys,Order.asc)", ".order(Scope.local).by(Column.keys,Order.desc)", ".order(Scope.local).by(Column.values,Order.asc).by(Column.keys,Order.desc)"])
    t = ch(["", ".limit(Scope.local,2)", ".tail(Scope.local,2)", ".range(Scope.local,1,3)", ".unfold()", ".limit(Scope.local,1).select(Column.keys).unfold()"])
    return f'{vsrc()}.{gc}{o}{t}', "om"
@fam(2)
def f_inject():
    xs = ",".join(str(R.randint(-3, 9)) for _ in range(R.randint(0, 6)))
    return f'g.inject({xs}){ch([".sum()", ".max()", ".min()", ".mean()", ".count()", ".dedup()", ".dedup().count()", ".is(P.gt(3))", ".math(\"_ * 2\")", ".fold()", ".order().by(Order.desc)", ".groupCount()"])}', "m" if True else "o"
@fam(2)
def f_constant_misc():
    return f'{vsrc(1)}{ch([".constant(1).sum()", ".constant(\"x\").count()", ".identity().count()", ".map(__.constant(2)).sum()", ".flatMap(__.out()).count()", ".flatMap(__.both().dedup()).count()", ".filter(__.out()).count()", ".barrier().count()", ".limit(0).count()", ".count().constant(5)"])}', "m"
@fam(2)
def f_mid_V():
    return f'{sv()}{ch([".V()", ".out().V()", ".as(\"a\").V().where(P.neq(\"a\"))"])}{has_(VP)}.count()', "m"
@fam(3)
def f_loops_math():
    return f'{sv()}.repeat(__.{ch(["out", "in"])}()).times({R.randint(1, 3)}).emit().{ch(["loops()", "path().count(Scope.local)"])}.{ch(["groupCount()", "sum()", "max()", "dedup()"])}', "m"
@fam(2)
def f_label_key():
    return f'{vsrc(1)}.{ch(["label()", "properties().key()", "properties().label()" if False else "properties().key()"])}.{ch(["groupCount()", "dedup()", "count()", "fold()"])}', "m"
@fam(3)
def f_sum_group_by_modulator():
    k, c = ch([x for x in VP if x[1] in "iduF"])
    return f'{vsrc()}.group().by(T.label).by(__.values("{k}").{ch(["sum", "max", "min", "mean", "count"])}())', "m"
@fam(2)
def f_where_pred_mid():
    return f'{sv()}.as("a").out().out().where(P.{ch(["eq", "neq"])}("a")){ch([".count()", ".values(\"uid\")", ".dedup().count()", ".path().by(\"uid\")"])}', "m"
@fam(2)
def f_edge_filter_count():
    return f'g.E(){ch([".hasLabel(\"knows\")", ".hasLabel(\"likes\")", ""])}{has_(EP, False)}{has_(EP, False)}.{ch(["inV", "outV", "bothV"])}().{ch(["count()", "dedup().count()", "values(\"uid\").sum()", "label().groupCount()"])}', "m"
@fam(2)
def f_degree_shapes():
    return f'g.V(){ch([".hasLabel(\"person\")", ".hasLabel(\"thing\")", ""])}.{ch(["outE", "inE", "bothE", "out", "in", "both"])}({ch(LABS)}).count()', "m"
@fam(2)
def f_vertex_has_edge_count():
    return f'g.V(){ch([".hasLabel(\"person\")", ""])}.where(__.{ch(["outE", "inE", "bothE"])}({ch(LABS)}).count().is({p_num(0, 12, False)})){ch([".count()", ".values(\"uid\").sum()"])}', "m"
@fam(1)
def f_self_loop():
    return f'g.E().where(__.outV().as("a").inV().where(P.eq("a"))).{ch(["count()", "values(\"uid\").fold()", "label().groupCount()"])}', "m"
@fam(1)
def f_self_loop2():
    return f'g.V().where(__.{ch(["out", "in", "both"])}({ch(LABS)}).where(P.eq("a"))).count()'.replace("g.V()", 'g.V().as("a")', 1), "m"


@fam(10)
def f_label_index():
    lab = ch(["person", "thing", "person", "thing", "nope"]); pre = ch(["", "", '.as("a")', '.as("a")'])
    hs = "".join(has_(VP, False) for _ in range(ch([1, 1, 2, 2, 3])))
    if R.random() < .3:
        k, c = ch([x for x in VP if x[1] in "iduF"]); a, b = sorted([R.randint(0, 30), R.randint(0, 30)])
        hs = f'.has("{k}",P.gt({a})).has("{k}",P.lt({b + 3}))'
    end = ch([".count()", ".values(\"uid\")", ".values(\"uid\").sum()", ".label().groupCount()", ".out().count()", ".dedup().count()", ".path().by(\"uid\")", ".valueMap(\"age\",\"name\")",
              ".elementMap(\"age\")", ".groupCount().by(\"uid\")", ".fold().count(Scope.local)", ".limit(0)", ".values(\"age\").max()"] + ([".select(\"a\").by(\"uid\")", ".select(\"a\").count()", ".count().select(\"a\")"] if pre else []))
    return f'g.V().hasLabel("{lab}"){pre}{hs}{end}', "m"
@fam(5)
def f_label_index_e():
    lab = ch(["knows", "likes", "nope"]); pre = ch(["", '.as("a")'])
    hs = "".join(has_(EP, False) for _ in range(ch([1, 1, 2])))
    end = ch([".count()", ".values(\"uid\")", ".inV().values(\"uid\")", ".groupCount().by(\"w\")" if False else ".label().groupCount()", ".outV().count()", ".dedup().count()", ".elementMap(\"w\")"] + ([".select(\"a\").by(\"uid\")", ".count().select(\"a\")"] if pre else []))
    return f'g.E().hasLabel("{lab}"){pre}{hs}{end}', "m"
@fam(8)
def f_count_shapes():
    l = lambda: ch(["person", "thing", "nope"])
    return ch([f'g.V().hasLabel("{l()}").count()', f'g.V().hasLabel("person","thing").count()', f'g.V().hasLabel("{l()}").as("a").count()', f'g.V().as("a").hasLabel("{l()}").count().select("a")',
               f'g.E().hasLabel("{ch(["knows", "likes", "nope"])}").count()', f'g.V().hasLabel("{l()}").hasLabel("{l()}").count()', f'g.V().hasLabel("{l()}").out().count()',
               f'g.V().hasLabel("{l()}").count().is({p_num(0, 200, False)})', f'g.V().hasLabel("{l()}").limit({R.randint(0, 5)}).count()', f'g.V().hasLabel("{l()}").fold().count(Scope.local)',
               f'{sv()}.out().V().hasLabel("{l()}").count()', f'g.inject(1,2).V().hasLabel("{l()}").count()', f'{sv()}.out().hasLabel("{l()}").count()', f'g.V().hasLabel("{l()}").count().as("c").select("c")',
               f'g.V().hasLabel("{l()}").count().math("_ * 2")', f'g.V().hasLabel("{l()}").has("{ch(["age", "name", "uid"])}").count()', f'g.V().hasLabel("{l()}").hasNot("{ch(["age", "name", "tag"])}").count()',
               f'g.V().has(T.label,"{l()}").count()', f'g.V().hasLabel(P.within("person","thing")).count()', 'g.V().count()', 'g.E().count()', f'g.V().hasLabel("{l()}").where(__.out()).count()',
               f'g.V().hasLabel("{l()}").union(__.count(),__.out().count())', f'g.V().hasLabel("{l()}").group().by(T.label).by(__.count())', f'g.V().hasLabel("{l()}").dedup().count()',
               f'g.V().hasLabel("{l()}").range({R.randint(0, 3)},{R.randint(3, 9)}).count()', f'g.V().hasLabel("{l()}").skip({R.randint(0, 300)}).count()']), "m"
@fam(6)
def f_degree_filter():
    d = ch(["outE", "inE", "bothE"]); lab = ch(LABS); p = p_num(0, 12, False)
    return ch([f'g.V().where(__.{d}({lab}).count().is({p}))', f'g.V().hasLabel("person").where(__.{d}({lab}).count().is({p}))', f'g.V().filter(__.{d}({lab}).count().is({p}))',
               f'g.V().where(__.{d}({lab}).count().is({p})).where(__.{d}({ch(LABS)}).count().is({p_num(0, 12, False)}))', f'g.V().not(__.{d}({lab}).count().is({p}))',
               f'g.V().where(__.{d}({lab}).count().is(0))', f'g.V().where(__.{d}({lab}).count().is(P.gt(0)))', f'g.V().where(__.{d}({lab}).limit(1).count().is(1))']) + ch([".count()", ".values(\"uid\").sum()", ".label().groupCount()", ".values(\"uid\").max()"]), "m"

@fam(5)
def f_newtypes():
    k, c = ch([("big", "l"), ("ratio", "F"), ("born", "D")]); r = R.random()
    if r < .4: return f'{vsrc(1)}.values("{k}"){red(c)}', "m"
    if r < .7: return f'g.V().has("{k}",{p_for(c)}){has_(VP) if R.random() < .5 else ""}{ch([".count()", ".values(\"uid\")", ".label().groupCount()", ".values(\"" + k + "\").dedup()"])}', "m"
    if r < .85: return f'g.V().hasLabel("{ch(["person", "thing"])}").has("{k}",{p_for(c)}){ch([".count()", ".values(\"uid\")", ".valueMap(\"" + k + "\")"])}', "m"
    return f'{vsrc(1)}.order().by(__.coalesce(__.values("{k}"),__.constant({default_for(c)})),{ch(["Order.asc", "Order.desc"])}).by("uid").limit({R.randint(1, 15)}).values("uid")', "o"
@fam(3)
def f_newtypes_e():
    return f'g.E(){ef() if R.random() < .5 else ""}.has("since",{p_dt()}){ch([".count()", ".values(\"uid\")", ".inV().values(\"uid\")", ".values(\"since\").dedup()", ".values(\"since\").max()", ".values(\"since\").min()"])}', "m"
@fam(4)
def f_list_prop():
    L = '["a","b"]'
    return f'{vsrc(1)}{ch([".values(\"tags\")", ".has(\"tags\")", ".hasNot(\"tags\")", ".values(\"tags\").unfold().dedup()", ".values(\"tags\").unfold().groupCount()", ".valueMap(\"tags\")", ".values(\"tags\").count(Scope.local)", ".values(\"tags\").unfold().count()", ".elementMap(\"tags\")", ".properties(\"tags\").value().unfold().dedup()", ".has(\"tags\",P.eq(" + L + "))", ".has(\"tags\",P.neq(" + L + "))", ".has(\"tags\",P.within(" + L + "))", ".has(\"tags\",P.eq([]))", ".values(\"tags\").dedup().count()", ".values(\"tags\").groupCount()", ".has(\"tags\",P.eq(" + L + ")).count()", ".where(__.values(\"tags\").unfold().is(\"a\")).count()"])}', "m"
@fam(5)
def f_match():
    pats = ch([f'__.as("a").out({ch(LABS)}).as("b"),__.as("b").has("age",{p_num(0, 30, False)})', '__.as("a").out("knows").as("b"),__.as("a").in("likes").as("b")', '__.as("a").out().as("b"),__.as("b").out().as("c")',
               '__.as("a").both().as("b"),__.as("b").hasLabel("thing")', f'__.as("a").out().as("b"),__.as("b").in().as("c"),__.as("c").has("name",{p_str(NAMES)})', '__.as("a").out().as("a")', '__.as("a").where(__.out().count().is(P.gt(2))).out().as("b")'])
    labs = "abc" if 'as("c")' in pats else "ab"
    sel = ch([f'.select("a","{labs[-1]}").by("uid")', f'.select("{labs[-1]}").by("uid")', '.count()', f'.select("{labs[-1]}").dedup().count()', f'.select("a","{labs[-1]}").by(T.label)'])
    if pats.endswith('.as("a")') : sel = ch(['.count()', '.select("a").by("uid")'])
    return f'{sv()}.match({pats}){sel}', "m"
@fam(4)
def f_sack():
    ini = ch(["0", "0.0", "1", "0L"]); op = ch(["Operator.sum", "Operator.max", "Operator.min", "Operator.mult"])
    by = ch(['.by("age")', '.by(__.coalesce(__.values("age"),__.constant(0)))', '.by(__.constant(2))', '.by(__.out().count())'])
    return f'g.withSack({ini}).V().has("uid",P.lt({R.randint(2, 10)})){mv()}.sack({op}){by}{ch([".sack()", ".sack().sum()", ".sack().dedup()", ".group().by(\"uid\").by(__.sack().sum())"])}', "m"
@fam(5)
def f_null():
    src = ch([f'{vsrc(1)}.coalesce(__.values("{ch(["tag", "age", "score", "nope"])}"),__.constant(null))', 'g.inject(null,1,null,2)', 'g.inject(null)', 'g.inject(1,null,"a",null,2.5)', f'{vsrc(1)}.map(__.constant(null))', f'{vsrc(1)}.values("age").inject(null)'])
    end = ch([".count()", ".dedup()", ".dedup().count()", ".groupCount()", ".fold()", ".is(null)", ".is(P.neq(null))", ".is(P.eq(null))", ".not(__.is(null)).count()", ".fold().count(Scope.local)", ".fold().unfold().count()", ".order().by(Order.asc)", ".order().by(Order.desc)",
              ".constant(1).count()", ".group().by(__.identity()).by(__.count())", ".coalesce(__.identity(),__.constant(9))", ".choose(__.is(null),__.constant(0),__.constant(1))", ".where(__.is(null)).count()", ".limit(1).count()", ".project(\"a\").by(__.identity())"])
    return src + end, ch(["m", "o"]) if "order()" in end else "m"
@fam(4)
def f_order_null():
    k, c = ch(VP[:5] + VP[6:]); d = ch(["Order.asc", "Order.desc"])
    return f'{vsrc(1)}.order().by(__.coalesce(__.values("{k}"),__.constant(null)),{d}).by("uid").{ch(["limit(12)", "limit(5)", "range(3,9)", "tail(8)"])}.values("uid")', "o"
@fam(3)
def f_all_any():
    return f'{vsrc(1)}.{ch(["values(\"age\")", "values(\"score\")", "out().values(\"age\")", "values(\"name\")"])}.fold().{ch(["all", "any"])}({p_num(0, 30, False)}){ch(["", ".count()"])}', "m"
@fam(2)
def f_strfn():
    fn = ch(["toUpper()", "toLower()", "length()", "trim()", "asString()", "reverse()", "substring(1)", "substring(1,3)", "substring(0,2)", "concat(\"x\")", "replace(\"a\",\"b\")", "split(\"a\")", "lTrim()", "rTrim()", "split(\"\")"])
    return f'{vsrc(1)}.values("name").{fn}{ch(["", ".dedup()", ".groupCount()", ".fold()", ".dedup().count()"])}', "m"
@fam(2)
def f_scalar_scopes():
    return f'{vsrc(1)}.values("{ch(["age", "uid", "score"])}").{ch(["limit(Scope.local,1)", "range(Scope.local,0,1)", "tail(Scope.local)", "tail(Scope.local,2)", "count(Scope.local)", "sum(Scope.local)", "max(Scope.local)", "min(Scope.local)", "mean(Scope.local)", "order(Scope.local)", "dedup(Scope.local)", "skip(Scope.local,1)"])}{ch(["", ".sum()", ".count()", ".fold()"])}', "m"
@fam(3)
def f_none_discard():
    return f'{vsrc(1)}.{ch(["none()", "discard()", "identity().none()"])}{ch([".count()", ""])}', "m"
@fam(2)
def f_named_repeat():
    return f'{sv()}.repeat("r",__.{ch(["out", "in", "both"])}()).times({R.randint(1, 2)}).emit().{ch(["loops(\"r\")", "loops()"])}.{ch(["groupCount()", "sum()", "dedup()", "max()"])}', "m"
@fam(3)
def f_mixed_within():
    k, c = ch(VP[:5]); items = ch(['3,"a"', '2.5,true', '"alice",3', '1,2.0,3L', 'true,false', '"red",5', 'null,1', 'null,"bob"'])
    return f'g.V().has("{k}",P.{ch(["within", "without"])}({items})){ch([".count()", ".values(\"uid\").sum()"])}', "m"

@fam(22)
def f_walk():
    """random hop chains with as() labels at random positions and label-consuming ends (fused-step / label / path handling)"""
    start = ch([sv(), f'g.V().has("uid",{R.randint(0, 199)})', f'g.V().has("uid",{R.randint(0, 199)})']); labs = []; body = ""; hops = 0; i = 0
    while hops < R.randint(2, 3):
        r = R.random()
        if r < .45: body += mv(); hops += 1
        elif r < .60: body += f'.outE({ch(LABS)}).inV()'; hops += 1
        elif r < .70: body += f'.inE({ch(LABS)}).outV()'; hops += 1
        elif r < .80: body += f'.bothE({ch(LABS)}).otherV()'; hops += 1
        else: body += mv() + mv(); hops += 2
        r = R.random()
        if r < .15: body += has_(VP, False)
        elif r < .32: body += ".simplePath()"       # no global dedup() mid-chain: which path survives it is traversal-order dependent
        elif r < .37: body += ".where(__.out())"
        if R.random() < .5:
            nm = ch(["a", "b", "c"] if R.random() < .3 else [f"l{i}"]); i += 1; body += f'.as("{nm}")'; labs.append(nm)
    first = f'.as("s")'; start += first; labs.append("s")
    u = sorted(set(labs)); a, b = ch(u), ch(u)
    end = ch([".path()", '.path().by("uid")', f'.select("{a}").by("uid")', f'.select("{a}","{b}").by("uid")' if a != b else f'.select("{a}")', f'.select(Pop.all,"{a}").unfold().count()', f'.dedup("{a}").count()', f'.dedup("{a}","{b}").count()' if a != b else '.count()',
              ".count()", ".simplePath().count()", ".cyclicPath().count()", '.tree().by("uid")', '.group().by(T.label).by(__.count())', f'.where("{a}",P.neq("{b}")).count()' if a != b else '.count()',
              f'.where("{a}",P.eq("{b}")).count()' if a != b else '.count()', f'.where(P.eq("{a}")).count()', f'.select("{a}").values("uid").sum()', '.path().from("s").by("uid")', f'.path().to("{a}").by("uid")',
              f'.path().from("{a}").to("{b}").by("uid")', f'.map(__.select("{a}").values("uid")).sum()', f'.project("x","y").by(__.select("{a}").values("uid")).by(__.select("{b}").values("uid"))' if True else '',
              '.dedup().count()', '.dedup().values("uid")'])
    return start.replace(".as(\"s\")", "", 0) + body + end, "m"

seen = set(); rows = []
tries = 0
while len(rows) < N and tries < N * 20:
    tries += 1
    q, m = ch(F)()
    if q in seen: continue
    seen.add(q); rows.append((q, m))
with open(out, "w") as o:
    for i, (q, m) in enumerate(rows): o.write(f"{i}\t{m}\t{q}\n")
print(len(rows), "queries,", len(F), "family slots,", tries, "tries")
