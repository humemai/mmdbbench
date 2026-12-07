// REMOVE WHEN: the invalid-index finding (SchemaOps seed 10 on ea180479d7, shrunk to 10 statements) is filed or dropped, and verified.
// java InvalidIndex.java DBDIR: runs the 10 statements, prints each outcome and the schema (types, supertypes, buckets, indexes), then
// closes (the close writes the schema), reopens and prints the schema again.
import com.arcadedb.database.*;
import com.arcadedb.schema.*;
import java.util.*;

public class InvalidIndex {
  static final String[] SQL = {
    "CREATE DOCUMENT TYPE T1", "ALTER TYPE T1 NAME T13", "CREATE DOCUMENT TYPE T15 EXTENDS T13", "CREATE PROPERTY T15.p STRING",
    "CREATE INDEX ON T15 (p) NOTUNIQUE", "CREATE DOCUMENT TYPE T64 EXTENDS T15 BUCKETS 4", "ALTER TYPE T15 NAME T65", "ALTER TYPE T65 NAME T66",
    "ALTER TYPE T66 BUCKET -T66_0", "DROP TYPE T64" };
  public static void main(String[] a) throws Exception {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber());
    DatabaseFactory f = new DatabaseFactory(a[0]); if (f.exists()) f.open().drop(); Database db = f.create();
    for (String s : SQL) {
      String r; try { db.command("sql", s).close(); r = "ok"; } catch (Exception e) { r = "REFUSED " + e.getClass().getSimpleName() + ": " + e.getMessage(); }
      System.out.println("RESULT " + s + " -> " + r);
    }
    System.out.println("RESULT schema: " + schema(db));
    try { db.close(); System.out.println("RESULT close -> ok"); } catch (Exception e) { System.out.println("RESULT close -> " + e.getClass().getSimpleName() + ": " + e.getMessage()); }
    try { Database db2 = f.open(); System.out.println("RESULT after reopen: " + schema(db2)); db2.close(); }
    catch (Exception e) { System.out.println("RESULT reopen -> " + e.getClass().getSimpleName() + ": " + e.getMessage()); }
    System.exit(0);
  }
  static String schema(Database db) {
    StringBuilder b = new StringBuilder(); List<DocumentType> ts = new ArrayList<>(db.getSchema().getTypes()); ts.sort(Comparator.comparing(DocumentType::getName));
    for (DocumentType t : ts) {
      List<String> sup = new ArrayList<>(); for (DocumentType s : t.getSuperTypes()) sup.add(s.getName());
      List<String> bk = new ArrayList<>(); for (var x : t.getBuckets(false)) bk.add(x.getName());
      List<String> ix = new ArrayList<>(); for (var x : t.getAllIndexes(false)) { String n; try { n = x.getName(); } catch (Exception e) { n = "?"; } ix.add(n); }
      b.append(t.getName()).append("{super ").append(sup).append(", buckets ").append(bk).append(", indexes ").append(ix).append("} ");
    }
    return b.toString().trim();
  }
}
