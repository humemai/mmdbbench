// REMOVE WHEN: the refused-but-changed schema findings of the SchemaOps run on ea180479d7 (2026-10-20) are filed or dropped.
// java Shrink2.java BASE FILE KEY: FILE holds SQL statements; the last one must be REFUSED with an error containing KEY and must still change
// the schema (types, supertypes, buckets, indexes before vs after it). Removes statements one at a time while that holds; prints the result.
import com.arcadedb.database.*;
import com.arcadedb.schema.*;
import java.nio.file.*;
import java.util.*;

public class Shrink2 {
  static int n;
  static String schema(Database db) {
    StringBuilder b = new StringBuilder(); List<DocumentType> ts = new ArrayList<>(db.getSchema().getTypes()); ts.sort(Comparator.comparing(DocumentType::getName));
    for (DocumentType t : ts) {
      List<String> sup = new ArrayList<>(); for (DocumentType s : t.getSuperTypes()) sup.add(s.getName());
      List<String> bk = new ArrayList<>(); for (var x : t.getBuckets(false)) bk.add(x.getName());
      List<String> ix = new ArrayList<>(); try { for (var x : t.getAllIndexes(false)) ix.add(x.getName()); } catch (Exception e) { ix.add("EXC"); }
      b.append(t.getName()).append("{super ").append(sup).append(", buckets ").append(bk).append(", indexes ").append(ix).append("} ");
    }
    return b.toString().trim();
  }
  // returns "" when not interesting, else "error | before -> after"
  static String run(List<String> sts, String base, String key) {
    DatabaseFactory f = new DatabaseFactory(base + "/r" + (n++)); Database db = f.create(); String res = "";
    try {
      for (int i = 0; i < sts.size() - 1; i++) try { db.command("sql", sts.get(i)).close(); } catch (Exception e) { }
      String before = schema(db); String err = null;
      try { db.command("sql", sts.get(sts.size() - 1)).close(); } catch (Exception e) { err = e.getClass().getSimpleName() + ": " + e.getMessage(); }
      String after = schema(db);
      if (err != null && err.contains(key) && !before.equals(after)) res = err + " | BEFORE " + before + " | AFTER " + after;
    } catch (Exception e) { }
    try { db.drop(); } catch (Exception e) { try { db.close(); } catch (Exception e2) { } }
    return res;
  }
  public static void main(String[] a) throws Exception {
    String base = a[0]; String key = a[2]; List<String> sts = new ArrayList<>();
    for (String l : Files.readAllLines(Path.of(a[1]))) { l = l.trim(); if (!l.isEmpty() && !l.startsWith("--")) sts.add(l); }
    if (run(sts, base, key).isEmpty()) { System.out.println("\nRESULT not reproduced on full input"); System.exit(0); }
    boolean ch = true;
    while (ch) { ch = false; for (int i = sts.size() - 2; i >= 0; i--) { List<String> c = new ArrayList<>(sts); c.remove(i); if (!run(c, base, key).isEmpty()) { sts = c; ch = true; } } }
    System.out.println("\nRESULT shrunk to " + sts.size());
    for (String s : sts) System.out.println("\nRESULT SQL " + s);
    System.out.println("\nRESULT outcome: " + run(sts, base, key));
    System.exit(0);
  }
}
