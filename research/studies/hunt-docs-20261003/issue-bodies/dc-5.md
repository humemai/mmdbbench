The LOCK page shows a script that locks `Account`, reads it, and inserts a summary row into `Audit`. Run with the two types it implies, the script fails at COMMIT with `Cannot commit transaction because not all the modified resources were locked: [Audit_0]` and nothing is written. The same script succeeds when `LOCK TYPE Account, Audit` is used (the last two statements of the output).

The page ([sql-script.adoc line 200](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/sql/sql-script.adoc#L200)) says:

> ```
> BEGIN;
> LOCK TYPE Account;                              -- nobody else can modify Account until we commit
> LET total = SELECT sum(balance) FROM Account;
> INSERT INTO Audit SET kind = 'snapshot', total = $total[0].sum, ts = sysdate();
> COMMIT;
> ```

## Repro

One Java file against the engine API (`Database`, `database.command(...)`), no Python, no bindings. Compile it against the engine jars of a build and run it with the database path as the first argument. The block below is the whole file.

```java
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;

// sql-script.adoc: the LOCK TYPE example (types created as the page implies).
public class LockTypeExample {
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
    run("sql", "CREATE DOCUMENT TYPE Account");
    run("sql", "CREATE DOCUMENT TYPE Audit");
    run("sql", "INSERT INTO Account SET balance = 10");
    run("sqlscript", "BEGIN;\nLOCK TYPE Account;\nLET total = SELECT sum(balance) FROM Account;\nINSERT INTO Audit SET kind = 'snapshot', total = $total[0].sum, ts = sysdate();\nCOMMIT;");
    run("sql", "SELECT count(*) AS audits FROM Audit");
    run("sqlscript", "BEGIN;\nLOCK TYPE Account, Audit;\nLET total = SELECT sum(balance) FROM Account;\nINSERT INTO Audit SET kind = 'snapshot', total = $total[0].sum, ts = sysdate();\nCOMMIT;");
    run("sql", "SELECT count(*) AS audits FROM Audit");
    db.close();
  }
}
```

I ran it against the engine jars of three builds, 26.10.1-SNAPSHOT at b22b5e99547576dc8ce804d22fe9cdca4573cf29 (current main), 26.10.1-SNAPSHOT at 04bb03ebec07fce19101595d65ca1e3bdf516755 and the 26.9.1 release (9cea8e848fa57d275b8d614328245508cd76614a), each on Temurin 25.0.4 with -XX:+UseCompactObjectHeaders and on Temurin 21.0.12. The output below is from main on JDK 25; the other five runs print the same lines (compared line by line, after removing the created flag that 26.9.1 does not print).

```
version 26.10.1-SNAPSHOT build b22b5e99547576dc8ce804d22fe9cdca4573cf29 java 25.0.4
sql | CREATE DOCUMENT TYPE Account
      -> rows=1 {"operation":"create document type","typeName":"Account","created":true}
sql | CREATE DOCUMENT TYPE Audit
      -> rows=1 {"operation":"create document type","typeName":"Audit","created":true}
sql | INSERT INTO Account SET balance = 10
      -> rows=1 {"balance":10,"@cat":"d","@type":"Account","@rid":"#1:0"}
sqlscript | BEGIN; LOCK TYPE Account; LET total = SELECT sum(balance) FROM Account; INSERT INTO Audit SET kind = 'snapshot', total = $total[0].sum, ts = sysdate(); COMMIT;
      -> TransactionException: Cannot commit transaction because not all the modified resources were locked: [Audit_0]
sql | SELECT count(*) AS audits FROM Audit
      -> rows=1 {"audits":0}
sqlscript | BEGIN; LOCK TYPE Account, Audit; LET total = SELECT sum(balance) FROM Account; INSERT INTO Audit SET kind = 'snapshot', total = $total[0].sum, ts = sysdate(); COMMIT;
      -> rows=1 {"operation":"commit"}
sql | SELECT count(*) AS audits FROM Audit
      -> rows=1 {"audits":1}
```

## Cause

With an explicit LOCK the commit requires every modified file to be in the locked set, and raises the error [here](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/engine/src/main/java/com/arcadedb/database/TransactionContext.java#L3082). The example modifies `Audit` without locking it.

## Expected behavior

The example should lock both types (`LOCK TYPE Account, Audit;`), or the page should state that every type written in the transaction has to be locked. I think the page is wrong; the check follows from what LOCK TYPE does (it locks the named type and its index files, PR #5359) and the commit has to find every modified file in that set.

## Related issues

Docs issue #454 (open) is about the atomicity note of the same page (it cites #6990), and PR #5359 (merged) made LOCK TYPE lock every index component file of the named type. I found nothing about this example.
