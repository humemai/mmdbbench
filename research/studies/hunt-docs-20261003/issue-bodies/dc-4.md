The TimeSeries tutorial ("Step 3: Ingest Data via SQL") and the TimeSeries concepts page ("SQL INSERT") insert rows with the timestamp written as an ISO-8601 string. All three forms the concepts page shows (SET, multi-row VALUES, CONTENT) and the tutorial statement fail with `Cannot convert type String to LONG found in property ts`. The same kind of string works in a WHERE clause (`ts BETWEEN '2026-02-19T00:00:00Z' AND ...`, which returns the row stored from `date(...)`), and an epoch value or `date(...)` works in INSERT (the two statements before the last SELECTs of the output).

Tutorial ([time-series-tutorial.adoc line 63](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/tutorials/time-series-tutorial.adoc#L63)):

>     ('2026-02-20T10:10:00Z', 'sensor-A', 'floor-1', 23.5, 62.0, 1012.9),

Concepts page ([timeseries.adoc line 256](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/concepts/timeseries.adoc#L256)):

>   SET ts = '2026-02-20T10:00:00.000Z',

## Repro

One Java file against the engine API (`Database`, `database.command(...)`), no Python, no bindings. Compile it against the engine jars of a build and run it with the database path as the first argument. The block below is the whole file.

```java
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

// time-series-tutorial.adoc and timeseries.adoc: SQL INSERT of ISO-8601 timestamps into a TimeSeries type, by timestamp precision.
public class TsInsertTutorial {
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
    System.out.println(lang + " | " + q.replace("\n", " ") + "\n      -> " + out);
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
    return t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).split("\n")[0];
  }

  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    run("sql", "CREATE TIMESERIES TYPE SensorReading\n  TIMESTAMP ts PRECISION MILLISECOND\n  TAGS (sensor_id STRING, location STRING)\n  FIELDS (\n    temperature DOUBLE,\n    humidity DOUBLE,\n    pressure DOUBLE\n  )\n  SHARDS 4");
    run("sql", "INSERT INTO SensorReading\n  (ts, sensor_id, location, temperature, humidity, pressure)\n  VALUES\n    ('2026-02-20T10:10:00Z', 'sensor-A', 'floor-1', 23.5, 62.0, 1012.9),\n    ('2026-02-20T10:10:00Z', 'sensor-B', 'floor-2', 19.0, 73.0, 1012.8)");
    run("sql", "INSERT INTO SensorReading SET ts = '2026-02-20T10:00:00.000Z', sensor_id = 'sensor-A', location = 'building-1', temperature = 22.5, humidity = 65.0");
    run("sql", "INSERT INTO SensorReading CONTENT { \"ts\": \"2026-02-20T10:00:00Z\", \"sensor_id\": \"sensor-A\", \"temperature\": 22.5 }");
    run("sql", "CREATE TIMESERIES TYPE SensorNano\n  TIMESTAMP ts PRECISION NANOSECOND\n  TAGS (sensor_id STRING, location STRING)\n  FIELDS (temperature DOUBLE, humidity DOUBLE)");
    run("sql", "INSERT INTO SensorNano\n  (ts, sensor_id, location, temperature, humidity)\n  VALUES\n    ('2026-02-20T10:00:00Z', 'sensor-A', 'building-1', 22.5, 65.0),\n    ('2026-02-20T10:00:01Z', 'sensor-A', 'building-1', 22.6, 64.8)");
    run("sql", "INSERT INTO SensorNano SET ts = '2026-02-20T10:00:00.000Z', sensor_id = 'sensor-A', location = 'building-1', temperature = 22.5, humidity = 65.0");
    run("sql", "INSERT INTO SensorReading SET ts = 1708430400000, sensor_id = 'sensor-A', location = 'floor-1', temperature = 22.5");
    run("sql", "INSERT INTO SensorReading SET ts = date('2026-02-20 10:00:00', 'yyyy-MM-dd HH:mm:ss'), sensor_id = 'sensor-A', location = 'floor-1', temperature = 22.7");
    run("sql", "SELECT count(*) AS n FROM SensorReading");
    run("sql", "SELECT sensor_id, temperature FROM SensorReading WHERE ts BETWEEN '2026-02-19T00:00:00Z' AND '2026-02-21T00:00:00Z'");
    run("sql", "SELECT count(*) AS n FROM SensorNano");
    db.close();
  }
}
```

I ran it against the engine jars of three builds, 26.10.1-SNAPSHOT at b22b5e99547576dc8ce804d22fe9cdca4573cf29 (current main), 26.10.1-SNAPSHOT at 04bb03ebec07fce19101595d65ca1e3bdf516755 and the 26.9.1 release (9cea8e848fa57d275b8d614328245508cd76614a), each on Temurin 25.0.4 with -XX:+UseCompactObjectHeaders and on Temurin 21.0.12. The output below is from main on JDK 25; the other five runs print the same lines (compared line by line, after removing the created flag that 26.9.1 does not print).

```
version 26.10.1-SNAPSHOT build b22b5e99547576dc8ce804d22fe9cdca4573cf29 java 25.0.4
sql | CREATE TIMESERIES TYPE SensorReading   TIMESTAMP ts PRECISION MILLISECOND   TAGS (sensor_id STRING, location STRING)   FIELDS (     temperature DOUBLE,     humidity DOUBLE,     pressure DOUBLE   )   SHARDS 4
      -> rows=1 {"operation":"create timeseries type","typeName":"SensorReading","created":true}
sql | INSERT INTO SensorReading   (ts, sensor_id, location, temperature, humidity, pressure)   VALUES     ('2026-02-20T10:10:00Z', 'sensor-A', 'floor-1', 23.5, 62.0, 1012.9),     ('2026-02-20T10:10:00Z', 'sensor-B', 'floor-2', 19. ...
      -> IllegalArgumentException: Cannot convert type 'class java.lang.String' to 'LONG' found in property 'ts'
sql | INSERT INTO SensorReading SET ts = '2026-02-20T10:00:00.000Z', sensor_id = 'sensor-A', location = 'building-1', temperature = 22.5, humidity = 65.0
      -> IllegalArgumentException: Cannot convert type 'class java.lang.String' to 'LONG' found in property 'ts'
sql | INSERT INTO SensorReading CONTENT { "ts": "2026-02-20T10:00:00Z", "sensor_id": "sensor-A", "temperature": 22.5 }
      -> IllegalArgumentException: Cannot convert type 'class java.lang.String' to 'LONG' found in property 'ts'
sql | CREATE TIMESERIES TYPE SensorNano   TIMESTAMP ts PRECISION NANOSECOND   TAGS (sensor_id STRING, location STRING)   FIELDS (temperature DOUBLE, humidity DOUBLE)
      -> rows=1 {"operation":"create timeseries type","typeName":"SensorNano","created":true}
sql | INSERT INTO SensorNano   (ts, sensor_id, location, temperature, humidity)   VALUES     ('2026-02-20T10:00:00Z', 'sensor-A', 'building-1', 22.5, 65.0),     ('2026-02-20T10:00:01Z', 'sensor-A', 'building-1', 22.6, 64.8)
      -> IllegalArgumentException: Cannot convert type 'class java.lang.String' to 'LONG' found in property 'ts'
sql | INSERT INTO SensorNano SET ts = '2026-02-20T10:00:00.000Z', sensor_id = 'sensor-A', location = 'building-1', temperature = 22.5, humidity = 65.0
      -> IllegalArgumentException: Cannot convert type 'class java.lang.String' to 'LONG' found in property 'ts'
sql | INSERT INTO SensorReading SET ts = 1708430400000, sensor_id = 'sensor-A', location = 'floor-1', temperature = 22.5
      -> rows=1 {"ts":1708430400000,"sensor_id":"sensor-A","location":"floor-1","temperature":22.5,"@cat":"d","@type":"SensorReading"}
sql | INSERT INTO SensorReading SET ts = date('2026-02-20 10:00:00', 'yyyy-MM-dd HH:mm:ss'), sensor_id = 'sensor-A', location = 'floor-1', temperature = 22.7
      -> rows=1 {"ts":1771581600000,"sensor_id":"sensor-A","location":"floor-1","temperature":22.7,"@cat":"d","@type":"SensorReading"}
sql | SELECT count(*) AS n FROM SensorReading
      -> rows=1 {"n":2}
sql | SELECT sensor_id, temperature FROM SensorReading WHERE ts BETWEEN '2026-02-19T00:00:00Z' AND '2026-02-21T00:00:00Z'
      -> rows=1 {"sensor_id":"sensor-A","temperature":22.7}
sql | SELECT count(*) AS n FROM SensorNano
      -> rows=1 {"n":0}
```

## Cause

The `ts` column of a TimeSeries type is a LONG property, and the INSERT path converts the value with [MutableDocument.convertValueToSchemaType](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/engine/src/main/java/com/arcadedb/database/MutableDocument.java#L599), which tries to parse the string as a number.

## Expected behavior

The examples should work as printed, so either INSERT into a TimeSeries type should parse an ISO-8601 string (the WHERE side already does) or the pages should use epoch values or `date(...)`. I do not know which one is intended; the docs are what users copy first.

## Related issues

#7661 (merged) says what a TimeSeries append does to the enclosing transaction and is not about the value conversion. No issue found for the string timestamp.
