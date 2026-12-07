#!/usr/bin/env python3
# REMOVE WHEN: the gremlin-writes candidates are filed or dropped.
"""gen_cases.py N SEED OUT.jsonl  -> N cases {id, kind, seed{v,e}, q, term}: a tiny seeded graph + ONE write traversal (gremlin-lang string) + a terminal."""
import json, random, sys

VALS = ['7', '-3', '0', '7L', '2.5', '1.5f', '"x"', '""', 'true', 'false', '[1,2]', '["a","b"]', '1000000']
KEYS = ['age', 'name', 'score', 'flag', 'tag', 'k']
TP = []
def t(name, s, term=None): TP.append((name, s, term))

# addV
t('addV.basic', 'g.addV("{lab}").property("uid",50)')
t('addV.props', 'g.addV("{lab}").property("uid",50).property("{key}",{val}).property("{key2}",{val2})')
t('addV.nolabel', 'g.addV().property("uid",50)')
t('addV.mapprop', 'g.addV("{lab}").property(["uid":50,"a":{val},"b":"s"])')
t('addV.labtrav', 'g.addV(__.constant("{lab}")).property("uid",50)')
t('addV.listcard', 'g.addV("{lab}").property("uid",50).property(Cardinality.list,"{key}",{val}).property(Cardinality.list,"{key}",{val2})')
t('addV.overwrite', 'g.addV("{lab}").property("uid",50).property("k",{val}).property("k",{val2})')
t('addV.setcard', 'g.addV("{lab}").property("uid",50).property(Cardinality.set,"k",{val}).property(Cardinality.set,"k",{val})')
t('addV.nullprop', 'g.addV("{lab}").property("uid",50).property("k",null)')
t('addV.setnull', 'g.addV("{lab}").property("uid",50).property("k",{val}).property("k",null)')
t('addV.inject', 'g.inject(1,2,3).addV("{lab}").property("n",__.identity())')
t('addV.injectdup', 'g.inject(1,1).addV("{lab}").property("n",__.identity())')
t('addV.perV', 'g.V().hasLabel("{lab}").as("a").addV("c").property("of",__.select("a").values("uid"))')
t('addV.missingval', 'g.V().addV("c").property("src",__.values("{key}"))')
t('addV.count', 'g.V().count().addV("c").property("n",__.identity())')
t('addV.chain', 'g.addV("{lab}").property("uid",50).as("a").addV("{lab2}").property("uid",51).addE("r").from("a")')
t('addV.two', 'g.addV("{lab}").property("uid",50).addV("{lab2}").property("uid",51)')
t('addV.three', 'g.addV("a").addV("b").addV("c")')
t('addV.card', 'g.addV("{lab}").property("uid",50).property(Cardinality.single,"age",{val})')
t('addV.valuemap', 'g.addV("{lab}").property("uid",50).property("k",{val}).valueMap()')
t('addV.elementMap', 'g.addV("{lab}").property("uid",50).property("k",{val}).elementMap()')
t('addV.listval', 'g.addV("{lab}").property("uid",50).property("tags",["x","y"]).values("tags")')
# addE
t('addE.to', 'g.V().has("uid",{a}).addE("r").to(__.V().has("uid",{b})).property("uid",200)')
t('addE.fromlabel', 'g.V().has("uid",{a}).as("x").V().has("uid",{b}).addE("r").from("x")')
t('addE.fromto', 'g.V().has("uid",{a}).as("x").V().has("uid",{b}).as("y").addE("r").from("x").to("y").property("w",{val})')
t('addE.gstart', 'g.addE("r").from(__.V().has("uid",{a})).to(__.V().has("uid",{b}))')
t('addE.all', 'g.V().hasLabel("{lab}").addE("r").to(__.V().has("uid",{b})).property("w",1)')
t('addE.dup', 'g.V().has("uid",{a}).both().addE("r").to(__.V().has("uid",{b}))')
t('addE.dup2', 'g.V().has("uid",{a}).both().both().addE("r").to(__.V().has("uid",{b}))')
t('addE.from', 'g.V().has("uid",{a}).addE("r").from(__.V().has("uid",{b}))')
t('addE.self', 'g.V().has("uid",{a}).addE("r").to(__.V().has("uid",{a}))')
t('addE.nullprop', 'g.V().has("uid",{a}).addE("r").to(__.V().has("uid",{b})).property("w",null)')
t('addE.multito', 'g.V().has("uid",{a}).addE("r").to(__.V().hasLabel("{lab}"))')
t('addE.reverse', 'g.V().as("a").out("knows").as("b").addE("rev").from("b").to("a")')
t('addE.ryw1', 'g.V().has("uid",{a}).addE("r").to(__.V().has("uid",{b})).outV().values("uid")')
t('addE.ryw2', 'g.V().has("uid",{a}).addE("r").to(__.V().has("uid",{b})).inV().inE("r").count()')
t('addE.tomissing', 'g.V().has("uid",{a}).addE("r").to(__.V().has("uid",9999))')
t('addE.noto', 'g.V().has("uid",{a}).addE("r").property("w",1)')
t('addE.propTrav', 'g.V().hasLabel("person").addE("r").to(__.V().has("uid",{b})).property("w",__.values("age"))')
t('addE.out', 'g.V().has("uid",{a}).out("knows").addE("r").from(__.V().has("uid",{b}))')
t('addE.fromE', 'g.E().addE("copy").from(__.outV()).to(__.inV())')
t('addE.toIdentity', 'g.V().addE("loop").to(__.identity())')
t('addE.nofrom', 'g.addE("r").from(__.V().has("uid",{a}))')
t('addE.proplist', 'g.V().has("uid",{a}).addE("r").to(__.V().has("uid",{b})).property("w",{val}).property("w2",{val2})')
# property
t('prop.set', 'g.V().has("uid",{u}).property("{key}",{val})')
t('prop.list', 'g.V().has("uid",{u}).property(Cardinality.list,"{key}",{val})')
t('prop.set2', 'g.V().has("uid",{u}).property(Cardinality.set,"{key}",{val})')
t('prop.null', 'g.V().has("uid",{u}).property("{key}",null)')
t('prop.listnull', 'g.V().has("uid",{u}).property(Cardinality.list,"{key}",null)')
t('prop.label', 'g.V().hasLabel("{lab}").property("{key}",{val})')
t('prop.all', 'g.V().property("flag",true)')
t('prop.edges', 'g.E().property("{ek}",{val})')
t('prop.edge1', 'g.E().has("uid",{e}).property("w",{val})')
t('prop.edgenull', 'g.E().has("uid",{e}).property("w",null)')
t('prop.edgelist', 'g.E().has("uid",{e}).property(Cardinality.list,"w",{val})')
t('prop.edgetrav', 'g.E().hasLabel("knows").property("src",__.outV().values("uid"))')
t('prop.math', 'g.V().hasLabel("person").property("age",__.values("age").math("_ + 1"))')
t('prop.copy', 'g.V().hasLabel("person").property("age2",__.values("age"))')
t('prop.meta', 'g.V().has("uid",{u}).property("age",9,"since",2010)')
t('prop.metaexisting', 'g.V().has("uid",{u}).properties("age").property("since",2010)')
t('prop.metalist', 'g.V().has("uid",{u}).property(Cardinality.list,"age",9,"since",1)')
t('prop.fold', 'g.V().has("uid",{u}).property("names",__.values("name").fold())')
t('prop.emptytrav', 'g.V().has("uid",{u}).property("k",__.values("zzz"))')
t('prop.uid', 'g.V().has("uid",{u}).property("uid",{b})')
t('prop.three', 'g.V().has("uid",{u}).property("a",1).property("b",2).property("a",3)')
t('prop.mapnull', 'g.V().has("uid",{u}).property(["a":1,"b":null])')
t('prop.maplist', 'g.V().has("uid",{u}).property(Cardinality.list,["age":1,"x":2])')
t('prop.setnull', 'g.V().has("uid",{u}).property("name","x").property("name",null)')
t('prop.ryw', 'g.V().has("uid",{u}).property("{key}",{val}).values("{key}")')
t('prop.rywlist', 'g.V().has("uid",{u}).property(Cardinality.list,"age",5).values("age")')
t('prop.rywlist2', 'g.V().has("uid",{u}).property(Cardinality.list,"age",5).properties("age").count()')
t('prop.rywvm', 'g.V().has("uid",{u}).property(Cardinality.list,"age",5).valueMap()')
t('prop.listdup', 'g.V().has("uid",{u}).property(Cardinality.list,"age",5).property(Cardinality.list,"age",5)')
t('prop.listdrop', 'g.V().has("uid",{u}).property(Cardinality.list,"age",5).properties("age").hasValue(5).drop()')
t('prop.rywhas', 'g.V().has("uid",{u}).property("{key}",{val}).has("{key}",{val}).count()')
t('prop.sameval', 'g.V().has("uid",{u}).property("age",{val}).V().has("age",{val}).count()')
# drop
t('drop.v', 'g.V().has("uid",{u}).drop()')
t('drop.allv', 'g.V().drop()')
t('drop.alle', 'g.E().drop()')
t('drop.elab', 'g.E().hasLabel("knows").drop()')
t('drop.vlab', 'g.V().hasLabel("{lab}").drop()')
t('drop.outE', 'g.V().has("uid",{u}).outE().drop()')
t('drop.inE', 'g.V().has("uid",{u}).inE().drop()')
t('drop.bothE', 'g.V().has("uid",{u}).bothE().drop()')
t('drop.both', 'g.V().has("uid",{u}).both().drop()')
t('drop.out', 'g.V().has("uid",{u}).out().drop()')
t('drop.both2', 'g.V().has("uid",{u}).both().both().drop()')
t('drop.bothdedup', 'g.V().has("uid",{u}).both().dedup().drop()')
t('drop.other', 'g.V().has("uid",{u}).bothE().otherV().drop()')
t('drop.props', 'g.V().has("uid",{u}).properties("{key}").drop()')
t('drop.propsall', 'g.V().has("uid",{u}).properties().drop()')
t('drop.props2', 'g.V().has("uid",{u}).properties("name","age").drop()')
t('drop.eprops', 'g.E().properties().drop()')
t('drop.eprop', 'g.E().properties("w").drop()')
t('drop.side', 'g.V().has("uid",{u}).sideEffect(__.drop())')
t('drop.limit', 'g.V().order().by("uid").limit(1).drop()')
t('drop.tail', 'g.V().order().by("uid").tail(1).drop()')
t('drop.ryw1', 'g.V().has("uid",{u}).as("x").sideEffect(__.drop()).select("x").count()')
t('drop.ryw2', 'g.V().has("uid",{u}).sideEffect(__.drop()).V().count()')
t('drop.ryw3', 'g.V().has("uid",{u}).sideEffect(__.drop()).values("name")')
t('drop.ryw4', 'g.V().has("uid",{u}).drop().V().count()')
t('drop.ryw5', 'g.V().has("uid",{u}).sideEffect(__.bothE().drop()).bothE().count()')
t('drop.ryw6', 'g.V().has("uid",{u}).outE().sideEffect(__.drop()).count()')
t('drop.outvlab', 'g.V().hasLabel("person").out().drop()')
t('drop.inV', 'g.E().hasLabel("knows").inV().drop()')
t('drop.edgesthenv', 'g.V().has("uid",{u}).sideEffect(__.bothE().drop()).drop()')
t('drop.dropadd', 'g.V().has("uid",{u}).sideEffect(__.drop()).addV("n").property("uid",50)')
t('drop.dropprops', 'g.V().has("uid",{u}).sideEffect(__.properties("age").drop()).values("age")')
t('drop.selfloop', 'g.V().has("uid",{u}).addE("loop").to(__.identity()).V().has("uid",{u}).drop()')
t('drop.dropedge', 'g.E().has("uid",{e}).drop()')
t('drop.dropedge2', 'g.E().has("uid",{e}).sideEffect(__.drop()).outV().values("uid")')
t('drop.valuegt', 'g.V().has("uid",{u}).properties("age").hasValue(P.gt(30)).drop()')
# sideEffect
t('side.prop', 'g.V().hasLabel("person").sideEffect(__.property("seen",true))')
t('side.addV', 'g.V().hasLabel("person").sideEffect(__.addV("log").property("of",__.values("uid")))')
t('side.outprop', 'g.V().has("uid",{u}).sideEffect(__.out().property("mark",1))')
t('side.addE', 'g.V().hasLabel("person").sideEffect(__.addE("self").to(__.identity()))')
t('side.agg', 'g.V().hasLabel("person").aggregate("x").addV("c").property("n",__.select("x").count(Scope.local))')
t('side.outEprop', 'g.V().has("uid",{u}).sideEffect(__.outE().property("t",1))')
t('side.outEdrop', 'g.V().has("uid",{u}).sideEffect(__.outE().drop())')
t('side.two', 'g.V().has("uid",{u}).sideEffect(__.addV("a")).sideEffect(__.addV("b"))')
t('side.count', 'g.V().hasLabel("person").sideEffect(__.property("c",__.out().count()))')
t('side.local', 'g.V().has("uid",{u}).local(__.addV("x"))')
t('side.map', 'g.V().has("uid",{u}).map(__.addV("x"))')
t('side.flatMap', 'g.V().has("uid",{u}).flatMap(__.addV("x"))')
t('side.fold', 'g.V().hasLabel("person").fold().sideEffect(__.unfold().property("z",1))')
t('side.foldunfold', 'g.V().hasLabel("person").fold().unfold().property("z",2)')
t('side.barrier', 'g.V().hasLabel("person").barrier().property("b",1)')
t('side.limit0', 'g.V().hasLabel("person").limit(0).addV("x")')
t('side.range', 'g.V().hasLabel("person").order().by("uid").range(1,2).property("rng",1)')
t('side.aggprop', 'g.V().hasLabel("person").aggregate("x").property("n",__.select("x").count(Scope.local))')
# mergeV / mergeE
EV = '[(T.label):"{elab}",(Direction.OUT):Merge.outV,(Direction.IN):Merge.inV]'
EB = 'g.V().has("uid",{A}).as("a").V().has("uid",{B}).as("b")'
EO = '.option(Merge.outV,__.select("a")).option(Merge.inV,__.select("b"))'
t('merge.V1', 'g.mergeV(["uid":{a},(T.label):"{lab}"])')
t('merge.V2', 'g.mergeV(["uid":{a}]).option(Merge.onCreate,["created":true]).option(Merge.onMatch,["matched":true])')
t('merge.V3', 'g.mergeV(["uid":50,(T.label):"x"]).option(Merge.onCreate,["k":{val}])')
t('merge.V4', 'g.mergeV([(T.label):"{lab}"]).option(Merge.onMatch,["m":1])')
t('merge.V5', 'g.mergeV(["uid":{a}]).option(Merge.onMatch,["age":null])')
t('merge.V6', 'g.mergeV(["uid":50,(T.label):"x"]).option(Merge.onCreate,["name":null,"k":{val}])')
t('merge.V7', 'g.mergeV(["uid":50,"k":null,(T.label):"x"])')
t('merge.V8', 'g.inject(["uid":50,(T.label):"x"],["uid":50,(T.label):"x"]).mergeV()')
t('merge.V9', 'g.inject(["uid":50,(T.label):"x"],["uid":51,(T.label):"x"]).mergeV()')
t('merge.V10', 'g.V().hasLabel("person").mergeV(["uid":50,(T.label):"x"])')
t('merge.V11', 'g.mergeV(["uid":50,(T.label):"x"]).mergeV(["uid":50,(T.label):"x"])')
t('merge.V12', 'g.mergeV(["uid":{a}]).option(Merge.onMatch,["uid":77])')
t('merge.V13', 'g.mergeV(["uid":50,(T.label):"x"]).option(Merge.onCreate,["uid":51])')
t('merge.V14', 'g.mergeV(["uid":{a}]).option(Merge.onMatch,["{key}":{val}]).values("{key}")')
t('merge.V15', 'g.mergeV(["uid":{a}]).option(Merge.onCreate,["n":1]).option(Merge.onMatch,["n":2]).property("p",3)')
t('merge.V16', 'g.mergeV([:])')
t('merge.V17', 'g.mergeV(["uid":{a}]).option(Merge.onMatch,["age":{val}]).option(Merge.onCreate,["age":{val2}])')
t('merge.V18', 'g.mergeV(__.constant(["uid":{a},(T.label):"{lab}"]))')
t('merge.E1', EB + '.mergeE(' + EV + ')' + EO)
t('merge.E2', EB + '.mergeE(' + EV + ')' + EO + '.option(Merge.onCreate,["w":{val}]).option(Merge.onMatch,["w":{val2}])')
t('merge.E3', 'g.mergeE([(T.label):"knows"]).option(Merge.onMatch,["seen":true])')
t('merge.E4', EB + '.mergeE([(T.label):"knows",(Direction.OUT):Merge.outV,(Direction.IN):Merge.inV])' + EO)
t('merge.E5', EB + '.mergeE([(T.label):"knows",(Direction.OUT):Merge.outV,(Direction.IN):Merge.inV])' + EO + '.option(Merge.onMatch,["w":99]).option(Merge.onCreate,["w":5])')
t('merge.E6', EB + '.mergeE([(T.label):"knows","w":{w},(Direction.OUT):Merge.outV,(Direction.IN):Merge.inV])' + EO)
t('merge.E7', 'g.mergeE(' + EV + ').option(Merge.outV,["uid":{A}]).option(Merge.inV,["uid":{B}])')
t('merge.E8', 'g.mergeE(' + EV + ').option(Merge.outV,["uid":{A}]).option(Merge.inV,["uid":{B}]).option(Merge.onCreate,["w":{val}])')
t('merge.Eidem', EB + '.union(__.identity(),__.identity()).mergeE(' + EV + ')' + EO)
# upsert idiom
t('ups.V1', 'g.V().has("person","uid",{a}).fold().coalesce(__.unfold(),__.addV("person").property("uid",{a}))')
t('ups.V2', 'g.V().has("uid",{a}).fold().coalesce(__.unfold(),__.addV("{lab}").property("uid",{a})).property("seen",true)')
t('ups.V3', 'g.V().has("uid",{a}).fold().coalesce(__.unfold(),__.addV("{lab}").property("uid",{a})).as("v").V().has("uid",{b}).fold().coalesce(__.unfold(),__.addV("{lab}").property("uid",{b})).addE("r").from("v")')
t('ups.E1', EB + '.coalesce(__.inE("knows").where(__.outV().as("a")),__.addE("knows").from("a").to("b"))')
t('ups.V5', 'g.V().has("uid",{a}).fold().coalesce(__.unfold().property("hit",1),__.addV("{lab}").property("uid",{a}).property("hit",0))')
t('ups.V6', 'g.V().hasLabel("person").fold().coalesce(__.unfold(),__.addV("person"))')
t('ups.V7', 'g.V().has("uid",{a}).fold().coalesce(__.unfold(),__.addV("{lab}")).addE("r").to(__.V().has("uid",{b}))')
t('ups.V8', 'g.V().has("uid",{a}).fold().coalesce(__.unfold(),__.addV("{lab}").property("uid",{a})).property(Cardinality.list,"vis",1)')
# choose / union / repeat
t('cu.union', 'g.V().has("uid",{u}).union(__.addV("x").property("uid",50),__.addV("y").property("uid",51))')
t('cu.choose', 'g.V().hasLabel("person").choose(__.has("age",P.gt(30)),__.property("big",true),__.property("big",false))')
t('cu.choose2', 'g.V().choose(__.hasLabel("person"),__.addV("pc"),__.addV("tc"))')
t('cu.repeatAdd', 'g.V().has("uid",{u}).repeat(__.addV("chain").property("uid",60)).times(3)')
t('cu.repeatAddEmit', 'g.V().has("uid",{u}).emit().repeat(__.addV("chain").property("uid",60)).times(2)')
t('cu.repeatProp', 'g.V().has("uid",{u}).repeat(__.out().property("v",1)).times(2)')
t('cu.repeatPropEmit', 'g.V().has("uid",{u}).repeat(__.out().property("v",1)).emit().times(2)')
t('cu.repeatLoops', 'g.V().has("uid",{u}).repeat(__.out().sideEffect(__.property("v",__.loops()))).times(2)')
t('cu.optionalDrop', 'g.V().has("uid",{u}).optional(__.out().drop())')
t('cu.coalesce', 'g.V().has("uid",{u}).coalesce(__.out("knows").property("hit",1),__.addV("none").property("uid",50))')
t('cu.union2', 'g.V().hasLabel("person").union(__.property("a",1),__.property("b",2))')
t('cu.where', 'g.V().hasLabel("person").where(__.addV("w"))')
t('cu.filter', 'g.V().hasLabel("person").filter(__.addV("w"))')
t('cu.not', 'g.V().hasLabel("person").not(__.addV("w"))')
t('cu.and', 'g.V().hasLabel("person").and(__.addV("a"),__.addV("b"))')
t('cu.or', 'g.V().hasLabel("person").or(__.addV("a"),__.addV("b"))')
t('cu.repeatBoth', 'g.V().has("uid",{u}).repeat(__.both().property("vis",true)).times(2)')
t('cu.repeatOutAdd', 'g.V().has("uid",{u}).repeat(__.out().addV("tv")).times(2)')
t('cu.until', 'g.V().has("uid",{u}).repeat(__.out()).until(__.loops().is(2)).property("end",true)')
t('cu.localLimit', 'g.V().hasLabel("person").local(__.out().limit(1).property("l",1))')
t('cu.branch', 'g.V().hasLabel("person").branch(__.values("age").is(P.gt(30))).option(true,__.property("old",true)).option(false,__.property("old",false))')
t('cu.unionE', 'g.V().has("uid",{A}).union(__.addE("r").to(__.V().has("uid",{B})),__.addE("s").to(__.V().has("uid",{B})))')
t('cu.repeatDrop', 'g.V().has("uid",{u}).repeat(__.out().sideEffect(__.drop())).times(1)')
t('cu.chooseAddE', 'g.V().choose(__.outE().count().is(0),__.addE("lonely").to(__.identity()),__.identity())')
t('cu.unionDrop', 'g.V().has("uid",{u}).union(__.outE().drop(),__.inE().drop())')
t('cu.unionProp', 'g.V().has("uid",{u}).union(__.property("a",1),__.addV("y")).count()')
# failing traversals
t('fail.prop', 'g.V().has("uid",{u}).property("age",99).fail()')
t('fail.addV', 'g.addV("z").property("uid",50).fail("boom")')
t('fail.side', 'g.V().hasLabel("person").sideEffect(__.addV("z")).fail()')
t('fail.drop', 'g.V().has("uid",{u}).sideEffect(__.drop()).fail()')
t('fail.dropE', 'g.V().has("uid",{u}).sideEffect(__.bothE().drop()).fail()')
t('fail.fold', 'g.V().hasLabel("person").property("a",1).fold().fail()')
t('fail.addE2', 'g.V().has("uid",{A}).addE("r").to(__.V().has("uid",{B})).addE("s").to(__.V().has("uid",9999))')
t('fail.emptyprop', 'g.addV("z").property("uid",50).addV("y").property("uid",51).property("w",__.values("nothere"))')
t('fail.alldrop', 'g.V().sideEffect(__.drop()).fail()')
t('fail.limit', 'g.V().hasLabel("person").property("p",1).limit(1).fail()')
t('fail.addEmissing', 'g.V().has("uid",{u}).addV("z").property("uid",50).addE("r").to(__.V().has("uid",9999))')
t('fail.merge', 'g.mergeV(["uid":50,(T.label):"x"]).fail()')
t('fail.list', 'g.V().has("uid",{u}).property(Cardinality.list,"age",5).fail()')
t('fail.later', 'g.V().hasLabel("person").property("p",1).count().fail()')
t('fail.sidefold', 'g.V().sideEffect(__.addV("c")).fold().fail()')
t('fail.addEp', 'g.V().has("uid",{A}).addE("r").to(__.V().has("uid",{B})).property("w",1).fail()')
t('fail.propdrop', 'g.V().has("uid",{u}).sideEffect(__.properties().drop()).fail()')
# zero traversers
t('zero.addV', 'g.V().has("uid",9999).addV("x")')
t('zero.addE', 'g.V().has("uid",9999).addE("r").to(__.V().has("uid",1))')
t('zero.prop', 'g.V().has("uid",9999).property("a",1)')
t('zero.drop', 'g.V().has("uid",9999).drop()')
t('zero.side', 'g.V().hasLabel("nolabel").sideEffect(__.addV("x"))')
t('zero.E', 'g.E().hasLabel("nolabel").addV("x")')
t('zero.inject', 'g.inject().addV("x")')
t('zero.none', 'g.V().none().addV("x")')
t('zero.limit0', 'g.V().limit(0).property("a",1)')
t('zero.fold', 'g.V().has("uid",9999).fold().addV("x").property("n",__.identity())')
t('zero.count', 'g.V().has("uid",9999).count().addV("x").property("n",__.identity())')
t('zero.merge', 'g.V().has("uid",9999).mergeV(["uid":50,(T.label):"x"])')
t('zero.coalesce', 'g.V().has("uid",9999).coalesce(__.addV("x"),__.addV("y"))')
t('zero.foldupsert', 'g.V().has("uid",9999).fold().coalesce(__.unfold(),__.addV("x").property("uid",50))')
t('zero.sum', 'g.V().has("uid",9999).values("age").sum().addV("x").property("n",__.identity())')
# read your writes
t('ryw.count', 'g.addV("x").property("uid",50).V().count()')
t('ryw.has', 'g.addV("x").property("uid",50).V().has("uid",50).count()')
t('ryw.age', 'g.V().has("uid",{u}).property("age",99).V().has("age",99).count()')
t('ryw.age2', 'g.V().has("uid",{u}).property("age",99).V().has("uid",{u}).values("age")')
t('ryw.E', 'g.V().has("uid",{A}).addE("r").to(__.V().has("uid",{B})).E().hasLabel("r").count()')
t('ryw.perV', 'g.V().hasLabel("person").addV("c").V().count()')
t('ryw.out', 'g.V().has("uid",{A}).addE("r").to(__.V().has("uid",{B})).outV().out("r").values("uid")')
t('ryw.tolabel', 'g.addV("x").property("uid",50).as("n").V().hasLabel("person").addE("r").to("n")')
t('ryw.fromlabel', 'g.addV("x").property("uid",50).as("n").V().hasLabel("person").addE("r").from("n")')
t('ryw.allage', 'g.V().hasLabel("person").property("age",1).V().has("age",1).count()')
t('ryw.eprop', 'g.V().has("uid",{u}).outE().property("t",1).inV().inE().has("t",1).count()')
t('ryw.elementMap', 'g.addV("x").property("uid",50).property("k","v").elementMap()')
t('ryw.label', 'g.addV("x").property("uid",50).label()')
t('ryw.y', 'g.V().has("uid",{u}).as("x").addV("y").addE("r").from("x")')
t('ryw.dropthen', 'g.V().has("uid",{u}).sideEffect(__.drop()).count()')
t('ryw.propnull', 'g.V().has("uid",{u}).property("{key}",null).values("{key}")')
t('ryw.propnullhas', 'g.V().has("uid",{u}).property("name",null).V().has("name").count()')
t('ryw.addEcnt', 'g.V().hasLabel("person").addE("t").to(__.V().has("uid",{b})).V().has("uid",{b}).inE("t").count()')
t('ryw.mergeCount', 'g.mergeV(["uid":50,(T.label):"x"]).V().count()')
t('ryw.dropE', 'g.E().hasLabel("knows").sideEffect(__.drop()).E().count()')

# ---- set2: writes on removed elements, scans that see their own writes, odd keys / labels / values (run with the 4th argument "set2") ----
TP2 = []
def t2(name, s, term=None): TP2.append((name, s, term))
WK = ['id', 'label', '@rid', '@type', '@cat', '_id', 'type', 'in', 'out', 'key', 'value', 'name with space', '\\u00fcn\\u00ef', 'a.b', '$x', '~id', '@in', '@out', '_rid', 'uid2']
WL = ['V', 'E', 'x y', 'a.b', 'Person', 'person ', '$t', 'Select', 'knows', 'likes', 'r', 'vertex', 'edge']
WV = ['[]', '[[1],[2]]', '["a":1]', '2147483648', 'NaN', '-0.0', 'Infinity', '"\\u00fcn\\u00ef"', '1.1m', '1N', '1b', '1s', 'datetime("2020-01-01T00:00:00Z")', '"a\\"b"', '"x\\ny"', '0.1f', '1e308', '-9223372036854775808L', '[1,"a",true]', '[null]', '["k":[1,2]]']
for nm, q in [
 ('rm.addEfrom', 'g.V().has("uid",{u}).as("x").sideEffect(__.drop()).addV("n").property("uid",50).addE("r").from("x")'),
 ('rm.addEto', 'g.V().has("uid",{a}).as("x").V().has("uid",{b}).as("y").sideEffect(__.drop()).select("x").addE("r").to("y")'),
 ('rm.addEfromRemoved', 'g.V().has("uid",{u}).sideEffect(__.drop()).addE("r").to(__.V().has("uid",{b}))'),
 ('rm.prop', 'g.V().has("uid",{u}).sideEffect(__.drop()).property("k",1)'),
 ('rm.prop2', 'g.V().has("uid",{u}).sideEffect(__.drop()).property("k",1).values("k")'),
 ('rm.eprop', 'g.E().has("uid",{e}).sideEffect(__.drop()).property("w",1)'),
 ('rm.dropdrop', 'g.V().has("uid",{u}).sideEffect(__.drop()).sideEffect(__.drop())'),
 ('rm.dropdropE', 'g.E().has("uid",{e}).sideEffect(__.drop()).sideEffect(__.drop())'),
 ('rm.out', 'g.V().has("uid",{u}).sideEffect(__.drop()).out()'),
 ('rm.bothE', 'g.V().has("uid",{u}).sideEffect(__.drop()).bothE().count()'),
 ('rm.label', 'g.V().has("uid",{u}).sideEffect(__.drop()).label()'),
 ('rm.valueMap', 'g.V().has("uid",{u}).sideEffect(__.drop()).valueMap()'),
 ('rm.props', 'g.V().has("uid",{u}).sideEffect(__.drop()).properties().count()'),
 ('rm.has', 'g.V().has("uid",{u}).sideEffect(__.drop()).has("name")'),
 ('rm.Ehas', 'g.E().has("uid",{e}).sideEffect(__.drop()).hasLabel("knows")'),
 ('rm.inVafter', 'g.E().has("uid",{e}).sideEffect(__.drop()).inV().count()'),
 ('rm.neighbour', 'g.V().has("uid",{u}).as("x").sideEffect(__.bothE().drop()).select("x").both().count()'),
 ('rm.dropOther', 'g.V().has("uid",{a}).as("x").both().sideEffect(__.drop()).select("x").out().count()'),
 ('rm.dropPropThenRead', 'g.V().has("uid",{u}).sideEffect(__.properties("name").drop()).values("name")'),
 ('rm.dropPropThenHas', 'g.V().has("uid",{u}).sideEffect(__.properties("name").drop()).has("name")'),
 ('rm.propThenDrop', 'g.V().has("uid",{u}).property("k",1).sideEffect(__.drop()).values("k")'),
 ('rm.countAfter', 'g.V().has("uid",{u}).sideEffect(__.drop()).V().has("uid",{u}).count()'),
 ('rm.dropThenMerge', 'g.V().has("uid",{u}).sideEffect(__.drop()).mergeV(["uid":{u},(T.label):"person"])'),
 ('rm.dropAddSame', 'g.V().has("uid",{u}).sideEffect(__.drop()).addV("person").property("uid",{u})'),
 ('rm.dropScan', 'g.V().sideEffect(__.drop()).count()'),
 ('rm.dropScanE', 'g.E().sideEffect(__.drop()).count()'),
 ('rm.dropOutScan', 'g.V().sideEffect(__.out().drop()).count()'),
 ('rm.dropBothScan', 'g.V().sideEffect(__.both().drop()).values("uid")'),
 ('rm.scanAdd', 'g.V().sideEffect(__.addV("n")).count()'),
 ('rm.scanAddE', 'g.V().addE("loop2").to(__.identity()).count()'),
 ('rm.scanAddEE', 'g.E().sideEffect(__.addE("e2").from(__.outV()).to(__.inV())).count()'),
 ('rm.scanAddUid', 'g.V().sideEffect(__.addV("n").property("uid",__.values("uid"))).values("uid")'),
 ('rm.scanAddSame', 'g.V().hasLabel("person").sideEffect(__.addV("person")).count()'),
 ('wk.addV', 'g.addV("{lab}").property("uid",50).property("{wk}",{val})'),
 ('wk.addVvalues', 'g.addV("{lab}").property("uid",50).property("{wk}",{val}).values("{wk}")'),
 ('wk.addVmap', 'g.addV("{lab}").property("uid",50).property("{wk}",{val}).valueMap()'),
 ('wk.elementMap', 'g.addV("{lab}").property("uid",50).property("{wk}",{val}).elementMap()'),
 ('wk.set', 'g.V().has("uid",{u}).property("{wk}",{val})'),
 ('wk.setLabel', 'g.V().has("uid",{u}).property("{wk}",{val}).label()'),
 ('wk.edge', 'g.E().has("uid",{e}).property("{wk}",{val})'),
 ('wk.addE', 'g.V().has("uid",{A}).addE("r").to(__.V().has("uid",{B})).property("{wk}",{val})'),
 ('wk.has', 'g.V().has("uid",{u}).property("{wk}",{val}).has("{wk}",{val}).count()'),
 ('wk.merge', 'g.mergeV(["uid":50,(T.label):"x","{wk}":{val}])'),
 ('wk.mergeOnCreate', 'g.mergeV(["uid":50,(T.label):"x"]).option(Merge.onCreate,["{wk}":{val}])'),
 ('wk.count', 'g.addV("{lab}").property("uid",50).property("{wk}",{val}).V().count()'),
 ('wk.typecount', 'g.addV("{lab}").property("uid",50).property("{wk}","q").V().hasLabel("{lab}").count()'),
 ('wl.addV', 'g.addV("{wl}").property("uid",50)'),
 ('wl.addVcount', 'g.addV("{wl}").property("uid",50).V().hasLabel("{wl}").count()'),
 ('wl.addE', 'g.V().has("uid",{A}).addE("{wl}").to(__.V().has("uid",{B})).property("uid",200)'),
 ('wl.label', 'g.addV("{wl}").property("uid",50).label()'),
 ('wv.addV', 'g.addV("{lab}").property("uid",50).property("k",{wv})'),
 ('wv.addVvalues', 'g.addV("{lab}").property("uid",50).property("k",{wv}).values("k")'),
 ('wv.set', 'g.V().has("uid",{u}).property("k",{wv})'),
 ('wv.setOver', 'g.V().has("uid",{u}).property("age",{wv}).values("age")'),
 ('wv.edge', 'g.E().has("uid",{e}).property("w",{wv})'),
 ('wv.addE', 'g.V().has("uid",{A}).addE("r").to(__.V().has("uid",{B})).property("w",{wv})'),
 ('wv.has', 'g.V().has("uid",{u}).property("k",{wv}).has("k",{wv}).count()'),
 ('wv.hasKey', 'g.V().has("uid",{u}).property("k",{wv}).has("k").count()'),
 ('wv.merge', 'g.mergeV(["uid":50,(T.label):"x","k":{wv}])'),
 ('wv.mergeOnCreate', 'g.mergeV(["uid":50,(T.label):"x"]).option(Merge.onCreate,["k":{wv}]).values("k")'),
 ('wv.mergeOnMatch', 'g.mergeV(["uid":{A}]).option(Merge.onMatch,["k":{wv}]).values("k")'),
 ('wv.dedup', 'g.V().has("uid",{u}).property("k",{wv}).values("k").dedup()'),
 ('wv.gt', 'g.V().has("uid",{u}).property("k",{wv}).values("k").is(P.gt(0))'),
 ('id.add', 'g.addV("x").property(T.id,77).property("uid",50).count()'),
 ('id.label', 'g.addV("x").property(T.label,"y").property("uid",50)'),
]: t2(nm, q)

def mkseed(r):
    n = r.choice([0, 1, 2, 3, 3, 4, 4, 5, 6]); V = []
    for i in range(1, n + 1):
        p = {}
        if r.random() < .85: p['name'] = r.choice(['ann', 'bob', 'cy', 'di', 'ed'])
        if r.random() < .8: p['age'] = r.randint(18, 60)
        if r.random() < .4: p['score'] = round(r.uniform(0, 10), 1)
        if r.random() < .2: p['flag'] = r.choice([True, False])
        if r.random() < .15: p['tags'] = ['a', 'b']
        V.append([i, r.choice(['person', 'thing']), p])
    E = []
    for j in range(r.choice([0, 1, 2, 3, 4, 5, 6]) if n else 0):
        E.append([101 + j, r.choice(['knows', 'likes']), r.randint(1, n), r.randint(1, n), {'w': r.randint(1, 9)} if r.random() < .7 else {}])
    return {'v': V, 'e': E}

def main():
    N, seed, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    set2 = len(sys.argv) > 4 and sys.argv[4] == 'set2'; TPS = TP2 if set2 else TP
    r = random.Random(seed); r2 = random.Random(seed + 1); order = list(range(len(TPS)))
    with open(out, 'w') as f:
        for i in range(N):
            if i % len(TPS) == 0: r.shuffle(order)
            name, tpl, term = TPS[order[i % len(TPS)]]
            s = mkseed(r); n = len(s['v']); ne = len(s['e'])
            def u(): return r.randint(1, n) if n and r.random() < .85 else r.choice([0, 9999, n + 1])
            def ex(): return r.randint(1, n) if n else 1
            D = dict(a=u(), b=u(), u=u(), A=ex(), B=ex(), lab=r.choice(['person', 'thing']), lab2=r.choice(['person', 'thing']), elab=r.choice(['knows', 'likes', 'r']),
                     key=r.choice(KEYS), key2=r.choice(KEYS), val=r.choice(VALS), val2=r.choice(VALS), e=(101 + r.randrange(ne)) if ne else 101, ek=r.choice(['w', 'x']), w=r.randint(1, 9))
            D.update(wk=r2.choice(WK), wl=r2.choice(WL), wv=r2.choice(WV))
            q = tpl.format(**D)
            tm = term or r.choices(['toList', 'iterate', 'hasNext', 'next'], [55, 30, 7, 8])[0]
            f.write(json.dumps({'id': i + 1, 'kind': name, 'seed': s, 'q': q, 'term': tm}) + '\n')
    print(len(TPS), 'templates,', N, 'cases ->', out)
main()
