Two forms on the TimeSeries concepts page do not parse. The first example of `CREATE TIMESERIES TYPE` ends with `BLOCK_SIZE 65536`, and the options table lists `BLOCK_SIZE` with default 65536 as an option of the statement. The drop example puts `IF EXISTS` before the type name; the grammar takes it after the name (as `DROP TYPE <type> IF EXISTS` does on the SQL types page).

The page ([timeseries.adoc line 39](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/concepts/timeseries.adoc#L39)) has the first example end with:

>   BLOCK_SIZE 65536

and lists it as an option ([line 62](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/concepts/timeseries.adoc#L62)):

> | `BLOCK_SIZE` | `65536` | Samples per sealed block

The drop forms ([line 147](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/concepts/timeseries.adoc#L147)):

> DROP TIMESERIES TYPE IF EXISTS SensorReading

## Repro

One Java file against the engine API (`Database`, `database.command(...)`), no Python, no bindings. Compile it against the engine jars of a build and run it with the database path as the first argument. The block below is the whole file.

```java
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

// concepts/timeseries.adoc: the CREATE TIMESERIES TYPE example with BLOCK_SIZE and the DROP form with IF EXISTS before the name.
public class TsDocs {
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
    run("sql", "CREATE TIMESERIES TYPE SensorReading\n  TIMESTAMP ts PRECISION NANOSECOND\n  TAGS (sensor_id STRING, location STRING)\n  FIELDS (\n    temperature DOUBLE,\n    humidity DOUBLE,\n    pressure DOUBLE\n  )\n  SHARDS 8\n  RETENTION 90 DAYS\n  COMPACTION_INTERVAL 1 HOURS\n  BLOCK_SIZE 65536");
    run("sql", "CREATE TIMESERIES TYPE SensorReading\n  TIMESTAMP ts PRECISION NANOSECOND\n  TAGS (sensor_id STRING, location STRING)\n  FIELDS (\n    temperature DOUBLE,\n    humidity DOUBLE,\n    pressure DOUBLE\n  )\n  SHARDS 8\n  RETENTION 90 DAYS\n  COMPACTION_INTERVAL 1 HOURS");
    run("sql", "DROP TIMESERIES TYPE SensorReading");
    run("sql", "DROP TIMESERIES TYPE IF EXISTS SensorReading");
    run("sql", "DROP TIMESERIES TYPE SensorReading IF EXISTS");
    db.close();
  }
}
```

I ran it against the engine jars of three builds, 26.10.1-SNAPSHOT at b22b5e99547576dc8ce804d22fe9cdca4573cf29 (current main), 26.10.1-SNAPSHOT at 04bb03ebec07fce19101595d65ca1e3bdf516755 and the 26.9.1 release (9cea8e848fa57d275b8d614328245508cd76614a), each on Temurin 25.0.4 with -XX:+UseCompactObjectHeaders and on Temurin 21.0.12. The output below is from main on JDK 25; the runs that differ from it after removing the created flag are: 26.9.1 on JDK 25, 26.9.1 on JDK 21 (listed under the output).

```
version 26.10.1-SNAPSHOT build b22b5e99547576dc8ce804d22fe9cdca4573cf29 java 25.0.4
sql | CREATE TIMESERIES TYPE SensorReading   TIMESTAMP ts PRECISION NANOSECOND   TAGS (sensor_id STRING, location STRING)   FIELDS (     temperature DOUBLE,     humidity DOUBLE,     pressure DOUBLE   )   SHARDS 8   RETENTION 90 DA ...
      -> CommandSQLParsingException: SQL syntax error at line 12, column 2: mismatched input 'BLOCK_SIZE' expecting {<EOF>, ';'}
sql | CREATE TIMESERIES TYPE SensorReading   TIMESTAMP ts PRECISION NANOSECOND   TAGS (sensor_id STRING, location STRING)   FIELDS (     temperature DOUBLE,     humidity DOUBLE,     pressure DOUBLE   )   SHARDS 8   RETENTION 90 DA ...
      -> rows=1 {"operation":"create timeseries type","typeName":"SensorReading","created":true}
sql | DROP TIMESERIES TYPE SensorReading
      -> rows=1 {"operation":"drop type","typeName":"SensorReading","dropped":true}
sql | DROP TIMESERIES TYPE IF EXISTS SensorReading
      -> CommandSQLParsingException: SQL syntax error at line 1, column 24: mismatched input 'EXISTS' expecting {<EOF>, ';'}
sql | DROP TIMESERIES TYPE SensorReading IF EXISTS
      -> rows=1 {"operation":"drop type","typeName":"SensorReading","dropped":false}
```

Lines that differ from the output above (`-` main on JDK 25, `+` the other run):

26.9.1 on JDK 25:

```
-      -> rows=1 {"operation":"drop type","typeName":"SensorReading","dropped":true}
+      -> rows=1 {"operation":"drop type","typeName":"SensorReading"}
-      -> rows=1 {"operation":"drop type","typeName":"SensorReading","dropped":false}
+      -> rows=0
```

26.9.1 on JDK 21:

```
-      -> rows=1 {"operation":"drop type","typeName":"SensorReading","dropped":true}
+      -> rows=1 {"operation":"drop type","typeName":"SensorReading"}
-      -> rows=1 {"operation":"drop type","typeName":"SensorReading","dropped":false}
+      -> rows=0
```

On 26.9.1 the two DROP statements print a row without the `dropped` flag and, for an absent type, no row at all, which is the behavior the SQL types page says changed in 26.10.1; the parse errors are the same on all three builds.

## Cause

The statement body is [createTimeSeriesTypeBody](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/engine/src/main/antlr4/com/arcadedb/query/sql/grammar/SQLParser.g4#L488): it accepts IF NOT EXISTS, the TIMESTAMP, TAGS and FIELDS members, SHARDS, RETENTION, COMPACTION_INTERVAL and DOWNSAMPLING POLICY, and no BLOCK_SIZE. `DROP TIMESERIES TYPE` uses [dropTypeBody](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/engine/src/main/antlr4/com/arcadedb/query/sql/grammar/SQLParser.g4#L750), `(identifier | inputParameter) (IF EXISTS)? UNSAFE?`.

## Expected behavior

The page should drop the `BLOCK_SIZE` line and table row (or the engine should add the option, if the block size is meant to be configurable per type) and should write `DROP TIMESERIES TYPE SensorReading IF EXISTS`. I think the docs are wrong.

## Related issues

No open or closed issue found that mentions BLOCK_SIZE for time series, and none for the DROP form.
