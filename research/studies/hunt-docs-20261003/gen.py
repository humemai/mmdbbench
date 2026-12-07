#!/usr/bin/env python3
"""Generate the small Java repro files from case definitions."""
import os
T = '''import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

// %(doc)s
public class %(name)s {
  static Database db;

  static void run(String lang, String q) {
    String out;
    try {
      out = exec(lang, q);
    } catch (com.arcadedb.exception.TransactionException e) {
      db.begin();
      try { out = exec(lang, q); db.commit(); } catch (Throwable t) { if (db.isTransactionActive()) db.rollback(); out = describe(t); }
    } catch (Throwable t) {
      out = describe(t);
    }
    System.out.println(lang + " | " + q.replace("\\n", " ") + "\\n      -> " + out);
  }

  static String exec(String lang, String q) {
    try (ResultSet rs = db.command(lang, q)) {
      StringBuilder sb = new StringBuilder();
      int n = 0;
      while (rs.hasNext()) { Result r = rs.next(); if (n++ < 3) sb.append(r.toJSON()).append(' '); }
      return "rows=" + n + " " + sb;
    }
  }

  static String describe(Throwable t) {
    return t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).split("\\n")[0];
  }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
%(body)s
    db.close();
  }
}
'''
def q(s): return s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')
def case(name, doc, steps):
    body = []
    for lang, s in steps:
        body.append('    run("%s", "%s");' % (lang, q(s)))
    open('repro/%s.java' % name, 'w', encoding='utf-8').write(T % dict(name=name, doc=doc, body='\n'.join(body)))
S='sql'; C='opencypher'; X='sqlscript'
case('SqlLineComment', 'The SQL page says `//` starts a single line comment; the lexer only knows `-- ` and `/* */`.', [
 (S,'SELECT 1 AS x /* block comment */'),
 (S,'SELECT 1 AS x -- dash comment'),
 (S,'SELECT 1 AS x --no space after the dashes'),
 (S,'SELECT 1 AS x // slash comment'),
 (S,'// slash comment on its own line\nSELECT 1 AS x'),
])
case('TsDocs', 'concepts/timeseries.adoc: the CREATE TIMESERIES TYPE example with BLOCK_SIZE and the DROP form with IF EXISTS before the name.', [
 (S,'CREATE TIMESERIES TYPE SensorReading\n  TIMESTAMP ts PRECISION NANOSECOND\n  TAGS (sensor_id STRING, location STRING)\n  FIELDS (\n    temperature DOUBLE,\n    humidity DOUBLE,\n    pressure DOUBLE\n  )\n  SHARDS 8\n  RETENTION 90 DAYS\n  COMPACTION_INTERVAL 1 HOURS\n  BLOCK_SIZE 65536'),
 (S,'CREATE TIMESERIES TYPE SensorReading\n  TIMESTAMP ts PRECISION NANOSECOND\n  TAGS (sensor_id STRING, location STRING)\n  FIELDS (\n    temperature DOUBLE,\n    humidity DOUBLE,\n    pressure DOUBLE\n  )\n  SHARDS 8\n  RETENTION 90 DAYS\n  COMPACTION_INTERVAL 1 HOURS'),
 (S,'DROP TIMESERIES TYPE SensorReading'),
 (S,'DROP TIMESERIES TYPE IF EXISTS SensorReading'),
 (S,'DROP TIMESERIES TYPE SensorReading IF EXISTS'),
])
case('LockTypeExample', 'sql-script.adoc: the LOCK TYPE example (types created as the page implies).', [
 (S,'CREATE DOCUMENT TYPE Account'),
 (S,'CREATE DOCUMENT TYPE Audit'),
 (S,'INSERT INTO Account SET balance = 10'),
 (X,'BEGIN;\nLOCK TYPE Account;\nLET total = SELECT sum(balance) FROM Account;\nINSERT INTO Audit SET kind = \'snapshot\', total = $total[0].sum, ts = sysdate();\nCOMMIT;'),
 (S,'SELECT count(*) AS audits FROM Audit'),
 (X,'BEGIN;\nLOCK TYPE Account, Audit;\nLET total = SELECT sum(balance) FROM Account;\nINSERT INTO Audit SET kind = \'snapshot\', total = $total[0].sum, ts = sysdate();\nCOMMIT;'),
 (S,'SELECT count(*) AS audits FROM Audit'),
])
case('ProjectionStar', 'sql-projections.adoc: `*` after another projection, and the nested projection on `*`.', [
 (S,'CREATE DOCUMENT TYPE Foo'),
 (S,"INSERT INTO Foo SET name = 'bar'"),
 (S,'SELECT *, "hey" AS name FROM Foo'),
 (S,'SELECT  "hey" AS name, * FROM Foo'),
 (S,'SELECT *:{!@rid,!@type} FROM Foo'),
 (S,'SELECT @this:{!@rid,!@type} FROM Foo'),
])
case('TraverseStar', 'sql-traverse.adoc and sql-select.adoc: TRAVERSE * FROM <target>.', [
 (S,'CREATE VERTEX TYPE V2'),
 (S,'CREATE EDGE TYPE E2'),
 (S,"CREATE VERTEX V2 SET name = 'a'"),
 (S,'TRAVERSE * FROM V2'),
 (S,'SELECT $path FROM (TRAVERSE * FROM V2)'),
 (S,'TRAVERSE out() FROM V2'),
 (S,'TRAVERSE out(), in() FROM V2'),
])
case('GeoPoints', 'geospatial.adoc and sql-functions.adoc: lineString()/polygon() over a list of point() results.', [
 (S,'SELECT geo.point(0, 0) AS p'),
 (S,'SELECT geo.lineString([geo.point(0, 0), geo.point(10, 10), geo.point(20, 0)]) AS line'),
 (S,'SELECT lineString([point(10, 10), point(20, 10), point(20, 20), point(10, 20), point(30, 30)]) AS linesString'),
 (S,'SELECT geo.polygon([geo.point(0, 0), geo.point(10, 0), geo.point(10, 10), geo.point(0, 10), geo.point(0, 0)]) AS poly'),
 (S,'SELECT geo.lineString([[0, 0], [10, 10], [20, 0]]) AS line'),
])
case('ProjectionComparison', 'sql-methods.adoc: an unparenthesized comparison as a SELECT projection.', [
 (S,'CREATE DOCUMENT TYPE StockItems'),
 (S,"INSERT INTO StockItems SET name = 'Lamp', ray = '4.2', salary = 10.5"),
 (S,'SELECT ray.asDouble() > 3.14 FROM StockItems'),
 (S,'SELECT ray.asFloat() > 3.14 FROM StockItems'),
 (S,"SELECT salary.asString().indexof('.') > -1 FROM StockItems"),
 (S,"SELECT name.substring( 0, 1 ) = 'L' FROM StockItems"),
 (S,'SELECT 1 > 0 AS x'),
 (S,'SELECT (ray.asDouble() > 3.14) FROM StockItems'),
])
case('AsJsonFormat', 'sql-methods.adoc: asJSON([<format>]) with a format string.', [
 (S,'CREATE VERTEX TYPE Test'),
 (S,'INSERT INTO Test CONTENT {"attr1": "value 1", "attr2": "value 2"}'),
 (S,'SELECT @this.asJSON() FROM Test'),
 (S,"SELECT @this.asJSON('rid,type') FROM Test"),
 (S,"SELECT @this.asJSON('rid,version,fetchPlan:in_*:-2 out_*:-2') FROM Test"),
])
case('DateMethod', 'sql-methods.adoc: a property called date followed by a method call.', [
 (S,'CREATE DOCUMENT TYPE Log'),
 (S,"INSERT INTO Log SET date = 1700000000000, value = '12345', map = {\"x\": 1}, ts = 5, text = 'a'"),
 (S,'SELECT date FROM Log'),
 (S,'SELECT date.asLong() FROM Log'),
 (S,'SELECT date.type() FROM Log'),
 (S,'SELECT `date`.asLong() FROM Log'),
 (S,'SELECT value.asLong() FROM Log'),
 (S,'SELECT map.values() FROM Log'),
 (S,'SELECT `map`.values() FROM Log'),
 (S,'SELECT ts.asString() FROM Log'),
 (S,'SELECT text.asString() FROM Log'),
 (S,'SELECT text FROM Log'),
])
case('ContainsAllCondition', 'sql-methods.adoc: CONTAINSALL with a parenthesised condition.', [
 (S,'CREATE DOCUMENT TYPE Clients'),
 (S,"INSERT INTO Clients SET name = 'a', m = {\"x\": 1, \"y\": 2}"),
 (S,'SELECT FROM Clients WHERE m.values() CONTAINSALL (name IS NOT NULL)'),
 (S,'SELECT FROM Clients WHERE m.values() CONTAINSALL (@this > 0)'),
 (S,'SELECT FROM Clients WHERE m.values() CONTAINSALL (@this > 0 OR @this < 0)'),
 (S,'SELECT FROM Clients WHERE m.values() CONTAINSALL [1, 2]'),
 (S,"INSERT INTO Clients SET name = 'b', map = {\"x\": 1, \"y\": 2}"),
 (S,'SELECT FROM Clients WHERE map.values() CONTAINSALL [1, 2]'),
 (S,'SELECT FROM Clients WHERE `map`.values() CONTAINSALL [1, 2]'),
 (S,'SELECT m.values() AS v FROM Clients'),
 (S,'SELECT map.values() AS v FROM Clients'),
 (S,'SELECT `map`.values() AS v FROM Clients'),
])
case('TriggerMultilineString', 'sql-triggers.adoc: EXECUTE SQL with a single quoted string spanning several lines.', [
 (S,'CREATE DOCUMENT TYPE User'),
 (S,'CREATE DOCUMENT TYPE AuditLog'),
 (S,"CREATE TRIGGER user_audit AFTER CREATE ON TYPE User\nEXECUTE SQL 'INSERT INTO AuditLog SET action = \"user_created\",\n             userName = $record.name,\n             timestamp = sysdate()'"),
 (S,"CREATE TRIGGER user_audit AFTER CREATE ON TYPE User\nEXECUTE SQL 'INSERT INTO AuditLog SET action = \"user_created\", userName = $record.name, timestamp = sysdate()'"),
 (S,"SELECT 'one\ntwo' AS s"),
])
case('MatchDocExamples', 'sql-match.adoc: where: followed by while: without a comma; the allowed/NOT allowed arrow forms with // comments.', [
 (S,'CREATE VERTEX TYPE Person'),
 (S,'CREATE EDGE TYPE Friend'),
 (S,"CREATE VERTEX Person SET name = 'John', surname = 'Doe'"),
 (S,"MATCH {type: Person, as: person, where: (name = 'John' AND\n            surname = 'Doe')}.both('Friend'){as: friend,\n\t\t\twhere: ($matched.person != $currentMatch) while: ($depth < 6)}\nRETURN person, friend"),
 (S,"MATCH {type: Person, as: person, where: (name = 'John' AND\n            surname = 'Doe')}.both('Friend'){as: friend,\n\t\t\twhere: ($matched.person != $currentMatch), while: ($depth < 6)}\nRETURN person, friend"),
 (S,'MATCH {type: Person, as: a}-->{}-->{as:b} RETURN a, b  //is allowed'),
 (S,'MATCH {type: Person, as: a}-->{}-->{as:b} RETURN a, b'),
 (S,'MATCH {type: Person, as: a}-->-->{as:b} RETURN a, b'),
 (S,'MATCH {type: Person, where: (name = \'a\')}.out("Friend")\n          {as: friend, while: ($depth < 2) where: ($depth > 0)}\n          RETURN friend'),
 (S,'MATCH {type: Person, where: (name = \'a\')}.out("Friend")\n          {as: friend, while: ($depth < 2), where: ($depth > 0)}\n          RETURN friend'),
 (S,'MATCH {type: Person, where: (name = \'a\')}.out("Parent")\n          {as: ancestor, while: (true) where: ($depth % 2 = 0)}\n          RETURN ancestor'),
 (S,'MATCH {type: Person, where: (name = \'a\')}.out("Parent")\n          {as: ancestor, while: (true), where: ($depth % 2 = 0)}\n          RETURN ancestor'),
 (S,"SELECT FROM (SELECT BOTH('Friend') FROM Person WHERE name\n          'John') WHERE out('LivesIn').name CONTAINS 'Rome'"),
 (S,"SELECT FROM (SELECT BOTH('Friend') FROM Person WHERE name = 'John') WHERE out('LivesIn').name CONTAINS 'Rome'"),
])
case('IndexDocExamples', 'sql-indexes.adoc, performance-tuning.adoc, cypher-tutorial.adoc: index forms.', [
 (S,'CREATE DOCUMENT TYPE Session'),
 (S,'CREATE PROPERTY Session.token STRING'),
 (S,'CREATE INDEX ON Session (token) UNIQUE HASH'),
 (S,'CREATE INDEX ON Session (token) UNIQUE_HASH'),
 (S,'CREATE DOCUMENT TYPE Order'),
 (S,'CREATE PROPERTY Order.customerId STRING'),
 (S,'CREATE PROPERTY Order.orderDate DATETIME'),
 (S,'CREATE INDEX ON Order (customerId, orderDate)'),
 (S,'CREATE DOCUMENT TYPE Movie'),
 (S,'CREATE PROPERTY Movie.actors LIST'),
 (S,'CREATE INDEX ON Movie (actors BY ITEM) NOTUNIQUE'),
 (S,'CREATE INDEX ON Movie (actors.name BY ITEM) NOTUNIQUE'),
 (S,'CREATE INDEX `mostRecentRecords` UNIQUE DATE'),
 (S,'CREATE DOCUMENT TYPE Person'),
 (S,'CREATE PROPERTY Person.name STRING'),
 (S,'CREATE INDEX ON Person (name)'),
])
case('AlterTypeBucketId', 'sql-types.adoc and performance-tuning.adoc: ALTER TYPE ... BUCKET with a numeric bucket id.', [
 (S,'CREATE DOCUMENT TYPE Account'),
 (S,'CREATE BUCKET account2'),
 (S,"SELECT name, buckets FROM schema:types WHERE name = 'Account'"),
 (S,'ALTER TYPE Account BUCKET +account2'),
 (S,"SELECT name, buckets FROM schema:types WHERE name = 'Account'"),
 (S,'ALTER TYPE Account BUCKET -1'),
 (S,'ALTER TYPE Account BUCKET +4'),
 (S,'ALTER TYPE Account BUCKET -account2'),
])
case('SqlSyntaxNumbers', 'sql-syntax.adoc: bigDecimal(), integer overflow and the Long maximum.', [
 (S,'SELECT bigDecimal(124.4) AS a'),
 (S,'SELECT bigDecimal("124.4") AS a'),
 (S,'SELECT 2147483647 + 1 AS a'),
 (S,'SELECT 9223372036854775807 + 1 AS a'),
 (S,'SELECT 9223372036854775808 AS a'),
 (S,'SELECT 99999999999999999999 AS a'),
 (S,'SELECT 124.4.asDecimal() AS a'),
 (S,"SELECT '124.4'.asDecimal() AS a"),
])
case('CustomFunctionDocs', 'sql-custom-functions.adoc: the utils.currentYear example; sql-functions / date functions.', [
 (S,"DEFINE FUNCTION utils.currentYear 'SELECT date_format(sysdate(), \"yyyy\") AS result' LANGUAGE sql"),
 (S,'SELECT `utils.currentYear`()'),
 (S,"SELECT date_format(sysdate(), 'yyyy') AS y"),
 (S,"SELECT sysdate('yyyy') AS y"),
 (S,"SELECT format('%tY', sysdate()) AS y"),
 (S,"SELECT sysdate().format('yyyy') AS y"),
])
case('CypherSqlBridge', 'cypher-expressions.adoc: SQL function bridge examples pow() and distance(point(0, 0), point(3, 4)).', [
 (S,'SELECT pow(2, 8) AS r'),
 (C,'RETURN pow(2, 8) AS result'),
 (C,'RETURN distance(point(0, 0), point(3, 4)) AS dist'),
 (C,'RETURN distance(point({x: 0, y: 0}), point({x: 3, y: 4})) AS dist'),
 (C,'RETURN point({x: 1, y: 2}) AS p'),
 (C,'RETURN point(0, 0) AS p'),
 (C,'RETURN uuid() AS r'),
 (S,'SELECT ifnull(null, 1) AS r'),
 (C,'RETURN ifnull(null, 1) AS r'),
 (C,'RETURN sysdate() AS r'),
 (C,'RETURN sqrt(16) AS r'),
 (C,'RETURN date() AS r'),
 (C,'RETURN sql.pow(2, 8) AS r'),
 (C,'RETURN math.pow(2, 8) AS r'),
])
case('CypherExplainComment', 'cypher-clauses.adoc: EXPLAIN and PROFILE examples start with a // comment line.', [
 (C,"CREATE (:Person {name: 'a'})"),
 (C,'EXPLAIN MATCH (p:Person) RETURN p.name'),
 (C,'// Show execution plan for a simple query\nEXPLAIN MATCH (p:Person) RETURN p.name'),
 (C,'PROFILE MATCH (p:Person) RETURN p.name'),
 (C,'// Profile a simple query\nPROFILE MATCH (p:Person) RETURN p.name'),
 (C,'/* c */ EXPLAIN MATCH (p:Person) RETURN p.name'),
 (C,'// a leading comment\nMATCH (p:Person) RETURN p.name'),
])
case('MiscSyntaxDocs', 'basics.adoc and graph-olap.adoc: CREATE BUCKET with a quoted name; CREATE GRAPH ANALYTICAL VIEW ... IF NOT EXISTS after the name.', [
 (S,"CREATE BUCKET 'Customer_Europe_Italy'"),
 (S,'CREATE BUCKET Customer_Europe_Italy'),
 (S,'CREATE BUCKET `Customer_Europe_Spain`'),
 (S,'CREATE VERTEX TYPE Person'),
 (S,'CREATE EDGE TYPE FOLLOWS'),
 (S,'CREATE GRAPH ANALYTICAL VIEW social IF NOT EXISTS\n  VERTEX TYPES (Person)\n  EDGE TYPES (FOLLOWS)'),
 (S,'CREATE GRAPH ANALYTICAL VIEW IF NOT EXISTS social\n  VERTEX TYPES (Person)\n  EDGE TYPES (FOLLOWS)'),
])
case('UnregisteredFunctions', 'sql-functions.adoc documents traversedVertex(), traversedElement(), traversedEdge() and vectorNeighbours().', [
 (S,'CREATE VERTEX TYPE V3'),
 (S,'CREATE EDGE TYPE E3'),
 (S,'CREATE VERTEX V3 SET n = 1'),
 (S,'SELECT traversedVertex(-1) FROM ( TRAVERSE out() FROM V3 WHILE $depth <= 10 )'),
 (S,'SELECT traversedElement(-1) FROM ( TRAVERSE out() FROM V3 WHILE $depth <= 10 )'),
 (S,'SELECT traversedEdge(-1) FROM ( TRAVERSE outE(), inV() FROM V3 WHILE $depth <= 10 )'),
 (S,"SELECT vectorNeighbours('Document[embedding]', [0.1, 0.2, 0.3], 5)"),
 (S,"SELECT vectorNeighbors('Document[embedding]', [0.1, 0.2, 0.3], 5)"),
])
case('SqlInsertRid', 'sql-insert.adoc: INSERT with the RID #11:09; sql-update.adoc: UPDATE written with U+266F instead of the # of a RID.', [
 (S,'CREATE DOCUMENT TYPE Employee'),
 (S,"INSERT INTO Employee (name, boss) VALUES ('jack', #11:09)"),
 (S,"INSERT INTO Employee (name, boss) VALUES ('jack', #11:9)"),
 (S,"UPDATE ♯7:0 SET gender='male' RETURN AFTER @rid"),
 (S,"UPDATE #7:0 SET gender='male' RETURN AFTER @rid"),
])
case('TsInsertTutorial', 'time-series-tutorial.adoc and timeseries.adoc: SQL INSERT of ISO-8601 timestamps into a TimeSeries type, by timestamp precision.', [
 (S,'CREATE TIMESERIES TYPE SensorReading\n  TIMESTAMP ts PRECISION MILLISECOND\n  TAGS (sensor_id STRING, location STRING)\n  FIELDS (\n    temperature DOUBLE,\n    humidity DOUBLE,\n    pressure DOUBLE\n  )\n  SHARDS 4'),
 (S,"INSERT INTO SensorReading\n  (ts, sensor_id, location, temperature, humidity, pressure)\n  VALUES\n    ('2026-02-20T10:10:00Z', 'sensor-A', 'floor-1', 23.5, 62.0, 1012.9),\n    ('2026-02-20T10:10:00Z', 'sensor-B', 'floor-2', 19.0, 73.0, 1012.8)"),
 (S,"INSERT INTO SensorReading SET ts = '2026-02-20T10:00:00.000Z', sensor_id = 'sensor-A', location = 'building-1', temperature = 22.5, humidity = 65.0"),
 (S,"INSERT INTO SensorReading CONTENT { \"ts\": \"2026-02-20T10:00:00Z\", \"sensor_id\": \"sensor-A\", \"temperature\": 22.5 }"),
 (S,'CREATE TIMESERIES TYPE SensorNano\n  TIMESTAMP ts PRECISION NANOSECOND\n  TAGS (sensor_id STRING, location STRING)\n  FIELDS (temperature DOUBLE, humidity DOUBLE)'),
 (S,"INSERT INTO SensorNano\n  (ts, sensor_id, location, temperature, humidity)\n  VALUES\n    ('2026-02-20T10:00:00Z', 'sensor-A', 'building-1', 22.5, 65.0),\n    ('2026-02-20T10:00:01Z', 'sensor-A', 'building-1', 22.6, 64.8)"),
 (S,"INSERT INTO SensorNano SET ts = '2026-02-20T10:00:00.000Z', sensor_id = 'sensor-A', location = 'building-1', temperature = 22.5, humidity = 65.0"),
 (S,"INSERT INTO SensorReading SET ts = 1708430400000, sensor_id = 'sensor-A', location = 'floor-1', temperature = 22.5"),
 (S,"INSERT INTO SensorReading SET ts = date('2026-02-20 10:00:00', 'yyyy-MM-dd HH:mm:ss'), sensor_id = 'sensor-A', location = 'floor-1', temperature = 22.7"),
 (S,"SELECT count(*) AS n FROM SensorReading"),
 (S,"SELECT sensor_id, temperature FROM SensorReading WHERE ts BETWEEN '2026-02-19T00:00:00Z' AND '2026-02-21T00:00:00Z'"),
 (S,"SELECT count(*) AS n FROM SensorNano"),
])
case('HashNullStrategy', 'concepts/indexes.adoc: "The same null strategies as LSM are supported (SKIP, ERROR, INDEX)" for UNIQUE_HASH and NOTUNIQUE_HASH.', [
 (S,'CREATE DOCUMENT TYPE L'),
 (S,'CREATE PROPERTY L.a STRING'),
 (S,'CREATE INDEX ON L (a) NOTUNIQUE NULL_STRATEGY ERROR'),
 (S,'INSERT INTO L SET b = 1'),
 (S,'INSERT INTO L SET b = 2, a = null'),
 (S,'CREATE DOCUMENT TYPE H'),
 (S,'CREATE PROPERTY H.a STRING'),
 (S,'CREATE INDEX ON H (a) NOTUNIQUE_HASH NULL_STRATEGY ERROR'),
 (S,'INSERT INTO H SET b = 1'),
 (S,'INSERT INTO H SET b = 2, a = null'),
 (S,'SELECT count(*) AS inserted FROM H'),
 (S,'CREATE DOCUMENT TYPE U'),
 (S,'CREATE PROPERTY U.a STRING'),
 (S,'CREATE INDEX ON U (a) UNIQUE_HASH NULL_STRATEGY ERROR'),
 (S,'INSERT INTO U SET b = 1'),
 (S,'SELECT count(*) AS inserted FROM U'),
])
case('SpatialFunctionNames', 'concepts/indexes.adoc names ST_Within, ST_Contains and ST_Intersects as the predicates a geospatial index accelerates.', [
 (S,"SELECT ST_Within(geo.geomFromText('POINT(1 1)'), geo.geomFromText('POLYGON((0 0, 2 0, 2 2, 0 2, 0 0))')) AS r"),
 (S,"SELECT ST_Contains(geo.geomFromText('POLYGON((0 0, 2 0, 2 2, 0 2, 0 0))'), geo.geomFromText('POINT(1 1)')) AS r"),
 (S,"SELECT ST_Intersects(geo.geomFromText('POINT(1 1)'), geo.geomFromText('POLYGON((0 0, 2 0, 2 2, 0 2, 0 0))')) AS r"),
 (S,"SELECT geo.within(geo.geomFromText('POINT(1 1)'), geo.geomFromText('POLYGON((0 0, 2 0, 2 2, 0 2, 0 0))')) AS r"),
 (S,"SELECT geo.contains(geo.geomFromText('POLYGON((0 0, 2 0, 2 2, 0 2, 0 0))'), geo.geomFromText('POINT(1 1)')) AS r"),
 (S,"SELECT geo.intersects(geo.geomFromText('POINT(1 1)'), geo.geomFromText('POLYGON((0 0, 2 0, 2 2, 0 2, 0 0))')) AS r"),
])
case('ExtendedFunctionValues', 'date-math.adoc and text.adoc: documented return values of date.toISO8601 and text.jaroWinklerDistance.', [
 (C,'RETURN date.toISO8601(1705314600000) AS result'),
 (C,'RETURN text.jaroWinklerDistance("hello", "helo") AS score'),
 (S,"SELECT text.jaroWinklerDistance('hello', 'helo') AS score"),
])
case('VectorGlobalSettings', 'vector-embeddings.adoc and java-vectors.adoc: global vector settings through ALTER DATABASE, and the settings listing query.', [
 (S,'ALTER DATABASE `arcadedb.vectorIndex.locationCacheSize` 100000'),
 (S,'ALTER DATABASE `arcadedb.vectorIndex.storeVectorsInGraph` false'),
 (S,"SELECT FROM information_schema.settings WHERE name LIKE 'arcadedb.vectorIndex.%'"),
 (S,"SELECT key, value FROM (SELECT expand(settings) FROM schema:database) WHERE key = 'arcadedb.vectorIndex.locationCacheSize'"),
 (S,"SELECT key, value FROM (SELECT expand(settings) FROM schema:database) WHERE key = 'arcadedb.vectorIndex.storeVectorsInGraph'"),
])
case('MatchOptionalNode', 'sql-match.adoc: optional nodes are allowed only on right terminal nodes: {} --> {optional:true} is allowed, {optional:true} <-- {} is not.', [
 (S,'CREATE VERTEX TYPE Person'),
 (S,'CREATE EDGE TYPE Friend'),
 (S,"CREATE VERTEX Person SET name = 'A'"),
 (S,"CREATE VERTEX Person SET name = 'B'"),
 (S,"CREATE VERTEX Person SET name = 'C'"),
 (S,"CREATE EDGE Friend FROM (SELECT FROM Person WHERE name = 'A') TO (SELECT FROM Person WHERE name = 'B')"),
 (S,'MATCH {type: Person, as: a} --> {as: b, optional: true} RETURN a.name AS a, b.name AS b'),
 (S,'MATCH {type: Person, as: a, optional: true} <-- {as: b} RETURN a.name AS a, b.name AS b'),
 (S,'MATCH {type: Person, as: a} --> {as: b} --> {as: c, optional: true} RETURN a.name AS a, c.name AS c'),
 (S,'MATCH {type: Person, as: a} --> {as: b, optional: true} --> {as: c} RETURN a.name AS a, b.name AS b, c.name AS c'),
])
