# draft 7: custom (the Mongo output differs between builds on purpose, so it is not built by draft())
import re
def table(cls_runs):
    rows = {}
    for label, f in cls_runs:
        for l in clean(H / "out" / f):
            m = re.match(r"find (\{.*\}) -> _id ?(.*)$", l)
            if m: rows.setdefault(m.group(1), {})[label] = m.group(2) or "(none)"
            m = re.match(r"deleteMany .* deleted (\d+)", l)
            if m: rows.setdefault("deleteMany {age: {$ne: 30}} deleted", {})[label] = m.group(1)
            m = re.match(r"left: _id ?(.*)$", l)
            if m: rows.setdefault("left after the deleteMany", {})[label] = m.group(1) or "(none)"
    return rows

runs = [("MongoDB 7", "MongoNotEqualMissing-real-mongo-7.txt"), ("main b22b5e9954", "MongoNotEqualMissing-b22b-25.stdout"), ("main cecb369df9", "MongoNotEqualMissing-cecb-25.stdout"), ("26.9.1", "MongoNotEqualMissing-2691-25.stdout")]
t = table(runs)
tab = "| filter on `[{_id:1,age:30},{_id:2,age:25},{_id:3,age:null},{_id:4}]` | MongoDB 7 | main b22b5e9954 | main cecb369df9 | 26.9.1 |\n|---|---|---|---|---|\n"
for k, v in t.items():
    tab += f"| `{k}` | " + " | ".join(v.get(l, "") for l, _ in runs) + " |\n"
# all four Java/JDK combinations of each build agree
agree = True
for b in ("b22b", "cecb", "2691"):
    a = norm(clean(H / "out" / f"MongoNotEqualMissing-{b}-25.stdout")); c = norm(clean(H / "out" / f"MongoNotEqualMissing-{b}-21.stdout"))
    agree = agree and a == c
assert agree, "JDK 21 and 25 differ for some build"
sql = {}
for b in ("2691", "b22b", "cecb"):
    for j in ("25", "21"):
        p = H / "out" / f"SqlNotEqualNull-{b}-{j}.stdout"
        if p.exists(): sql[(b, j)] = clean(p)
bis = (H / "bisect-result.txt").read_text().strip() if (H / "bisect-result.txt").exists() else "BISECT PENDING"
code = open(H / "mongo/MongoNotEqualMissing.java").read().rstrip("\n")
scode = open(H / "sql/SqlNotEqualNull.java").read().rstrip("\n")
res_m = {k: clean(H / "out" / f"MongoNotEqualMissing-{k[0]}-{k[1]}.stdout") for k in [("b22b", "25"), ("2691", "25")]}
ctlm = clean(H / "out" / "MongoNotEqualMissing-real-mongo-7.txt")
title = "MongoDB wire: $ne, $nin, $not and $in with null leave out the documents whose field is null or missing, where MongoDB returns them; deleteMany({age: {$ne: 30}}) deletes 1 of 3 (on 26.9.1 $ne and $not still matched MongoDB)"
s = f"Title: {title}\n\n"
s += "Level: engine (the MongoDB protocol plugin, `mongodbw`, and the SQL comparison it relies on). On four documents (`age` 30, 25, null, and absent), `find({age: {$ne: 30}})` returns only the `age: 25` document, `$not: {$gt: 26}` and `$not: {$eq: 30}` the same one, `$nin: [25]` only the `age: 30` one, and `$in: [25, null]` only the `age: 25` one, where MongoDB returns the null and the missing document in every case (table below). `deleteMany({age: {$ne: 30}})` deletes 1 document where MongoDB deletes 3, and `{nosuch: {$ne: 1}}` matches nothing where MongoDB matches all four. Two things are mixed here and the saved outputs separate them: `$nin` and `$in: [.., null]` differ from MongoDB on every build tested, and `$ne` and `$not` matched MongoDB on 26.9.1 and no longer do on main (rows below), because the SQL the plugin generates changed meaning for a null operand: `WHERE age <> 30` returned the null and the missing document on 26.9.1 and returns neither on main (`SqlNotEqualNull`, below).\n\n"
s += tab + "\n"
s += f"**Where the SQL answer changed** {bis}\n\n"
s += f"**Cause on the plugin side:** the translator emits plain comparisons: `$ne` becomes `field <> :p` through `buildEquality` ([`MongoDBToSqlTranslator.java`]({GH}{MTR}#L234-L243), [`$ne`]({GH}{MTR}#L138-L139)), `$nin` becomes `field NOT IN :p` ([`MongoDBToSqlTranslator.java`]({GH}{MTR}#L130-L137)) and `$not` becomes `NOT (field op :p)` ([`MongoDBToSqlTranslator.java`]({GH}{MTR}#L86-L108)). MongoDB's semantics are \"matches when the field is absent or null\" for all of them; SQL's three-valued logic gives unknown for a null operand, so these rows are left out unless the comparison itself treats null as a value (as it did for `<>` on 26.9.1). The translator already special-cases a null *operand* (`$ne: null` becomes `IS NOT NULL`, [`buildEquality`]({GH}{MTR}#L222-L243)); a null *field* is the case that is missing.\n\n"
s += "**Repro 1** (`MongoNotEqualMissing.java`, the plugin through the MongoDB Java driver 5.2.1 with SASL PLAIN; with a second argument it connects to the mongod on that port instead)\n\n```bash\njavac -cp 'lib/*:mongo-clib/*' -d cls MongoNotEqualMissing.java\njava -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:mongo-clib/*:cls' MongoNotEqualMissing /tmp/MongoNotEqualMissing-root\n```\n\nThe program starts the server in-process with the MongoDB plugin on a free port. On Temurin 21 use the same command without `-XX:+UseCompactObjectHeaders`.\n\n"
s += f"```java\n{code}\n```\n\n"
s += "**Output** on main at `b22b5e9954`, Temurin 25 (saved as `out/MongoNotEqualMissing-b22b-25.stdout`):\n\n```\n" + "\n".join(res_m[("b22b", "25")]) + "\n```\n\n"
s += "**Output** on 26.9.1, Temurin 25 (saved as `out/MongoNotEqualMissing-2691-25.stdout`):\n\n```\n" + "\n".join(res_m[("2691", "25")]) + "\n```\n\n"
s += "**Control** (the same program against `mongo:7`; the first line names the client jars on the classpath, saved as `out/MongoNotEqualMissing-real-mongo-7.txt`):\n\n```\n" + "\n".join(ctlm) + "\n```\n\n"
s += "**Repro 2, the SQL change alone** (`SqlNotEqualNull.java`, embedded, no server; same `lib/`)\n\n```bash\njavac -cp 'lib/*' -d cls SqlNotEqualNull.java\njava -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' SqlNotEqualNull /tmp/SqlNotEqualNull-root\n```\n\n"
s += f"```java\n{scode}\n```\n\n"
for key, lab in [(("2691", "25"), "26.9.1"), (("b22b", "25"), "main `b22b5e9954`")]:
    if key in sql:
        s += f"**Output** on {lab}, Temurin 25 (saved as `out/SqlNotEqualNull-{key[0]}-25.stdout`):\n\n```\n" + "\n".join(sql[key]) + "\n```\n\n"
same_sql = all(norm(sql[(b, "25")]) == norm(sql[(b, "21")]) for b in ("2691", "b22b", "cecb") if (b, "25") in sql and (b, "21") in sql)
s += f"**Versions affected:** Repro 1 prints the `main` lines on main `b22b5e9954` and main `cecb369df9` and the `26.9.1` lines on 26.9.1, and Temurin 21 prints the same lines as Temurin 25 for each build (checked line by line apart from the version line; saved as `out/MongoNotEqualMissing-<build>-<jdk>.stdout`). Repro 2: same result on `cecb369df9` as on `b22b5e9954` (saved as `out/SqlNotEqualNull-<build>-<jdk>.stdout`), Temurin 21 identical to 25: {same_sql}.\n\n"
s += "**Expected:** `$ne`, `$nin` and `$not` (and `$in` with null) return the documents whose field is null or missing, as MongoDB does, whatever the SQL engine does with `<>` and `NOT IN` on a null; for example by adding `OR field IS NULL` in the translator.\n\n"
s += "**Related:** #6748 (`$exists:false` inverted and `$not` emitting invalid SQL, closed; its fix produced the `NOT (...)` form used here), #6952 (a filter on a null-valued field never matched, closed; the equality-with-null case), #6745 (ObjectId `_id` filters, closed), #8151 (siblings without AND, closed). None of them covers the null or missing field under `$ne`, `$nin` or `$not`. Searches run: `mongo $ne`, `mongo $nin`, `mongo $not`, `mongo null`, `mongodb filter missing field`, `mongo three-valued null`, `<> null`, plus the full list of tracker titles containing `MongoDB` (15 issues) or `mongo` (5).\n\n"
s += "**Ours:** no published benchmark number depends on it (the MongoDB lanes use real MongoDB).\n"
(H / "draft-7-mongo-ne-nin-not-skip-null-and-missing.md").write_text(s)
print("wrote draft 7", "(bisect pending)" if bis == "BISECT PENDING" else "")
