The geospatial how-to and the SQL function reference build a line string and a polygon from a list of `point()` / `geo.point()` calls. Every such statement throws `IllegalArgumentException: Invalid point element: POINT (0 0)`. The same functions accept a list of `[x, y]` pairs (last statement of the output).

How-to ([geospatial.adoc line 167](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/how-to/data-modeling/geospatial.adoc#L167)):

> SELECT geo.lineString([geo.point(0, 0), geo.point(10, 10), geo.point(20, 0)]) AS line

Function reference ([sql-functions.adoc line 783](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/sql/sql-functions.adoc#L783) and [line 1011](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/sql/sql-functions.adoc#L1011)):

> SELECT lineString([point(10, 10), point(20, 10), point(20, 20), point(10, 20), point(30, 30)]) AS linesString

> SELECT polygon([point(10, 10), point(20, 10), point(20, 20), point(10, 20), point(10, 10)]) AS polygon

## Repro

One Java file against the engine API (`Database`, `database.command(...)`), no Python, no bindings. Compile it against the engine jars of a build and run it with the database path as the first argument. The block below is the whole file.

```java
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

// geospatial.adoc and sql-functions.adoc: lineString()/polygon() over a list of point() results.
public class GeoPoints {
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
    run("sql", "SELECT geo.point(0, 0) AS p");
    run("sql", "SELECT geo.lineString([geo.point(0, 0), geo.point(10, 10), geo.point(20, 0)]) AS line");
    run("sql", "SELECT lineString([point(10, 10), point(20, 10), point(20, 20), point(10, 20), point(30, 30)]) AS linesString");
    run("sql", "SELECT geo.polygon([geo.point(0, 0), geo.point(10, 0), geo.point(10, 10), geo.point(0, 10), geo.point(0, 0)]) AS poly");
    run("sql", "SELECT geo.lineString([[0, 0], [10, 10], [20, 0]]) AS line");
    db.close();
  }
}
```

I ran it against the engine jars of three builds, 26.10.1-SNAPSHOT at b22b5e99547576dc8ce804d22fe9cdca4573cf29 (current main), 26.10.1-SNAPSHOT at 04bb03ebec07fce19101595d65ca1e3bdf516755 and the 26.9.1 release (9cea8e848fa57d275b8d614328245508cd76614a), each on Temurin 25.0.4 with -XX:+UseCompactObjectHeaders and on Temurin 21.0.12. The output below is from main on JDK 25; the other five runs print the same lines (compared line by line, after removing the created flag that 26.9.1 does not print).

```
version 26.10.1-SNAPSHOT build b22b5e99547576dc8ce804d22fe9cdca4573cf29 java 25.0.4
sql | SELECT geo.point(0, 0) AS p
      -> rows=1 {"p":"POINT (0 0)"}
sql | SELECT geo.lineString([geo.point(0, 0), geo.point(10, 10), geo.point(20, 0)]) AS line
      -> IllegalArgumentException: Invalid point element: POINT (0 0)
sql | SELECT lineString([point(10, 10), point(20, 10), point(20, 20), point(10, 20), point(30, 30)]) AS linesString
      -> IllegalArgumentException: Invalid point element: POINT (10 10)
sql | SELECT geo.polygon([geo.point(0, 0), geo.point(10, 0), geo.point(10, 10), geo.point(0, 10), geo.point(0, 0)]) AS poly
      -> IllegalArgumentException: Invalid point element: POINT (0 0)
sql | SELECT geo.lineString([[0, 0], [10, 10], [20, 0]]) AS line
      -> rows=1 {"line":"LINESTRING (0 0, 10 10, 20 0)"}
```

## Cause

`geo.point()` returns the WKT string `POINT (x y)` ([line 45](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/engine/src/main/java/com/arcadedb/function/sql/geo/SQLFunctionGeoPoint.java#L45)), while the element check of `geo.lineString()` ([line 73](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/engine/src/main/java/com/arcadedb/function/sql/geo/SQLFunctionGeoLineString.java#L73)) accepts a spatial4j `Point` or a `List` only; `geo.polygon()` has the same check.

## Expected behavior

The examples should work as printed: the functions should accept the WKT string a `point()` call returns (or `point()` should return what they accept), or the pages should pass coordinate pairs. I think the engine is what to change, since the documented composition is the natural one.

## Related issues

No issue found for lineString() or polygon() over point() results.
