import com.arcadedb.Constants;
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import java.io.*;
import java.nio.file.*;
import java.util.*;

/** args: dbBase probeFile [caseNameRegex]. File format: "@@ name", then "lang=sql|opencypher|sqlscript" (default sql for following blocks),
 *  "setup=<one line>" lines, and "stmt<<" ... ">>" blocks (a block may start with "lang:opencypher" on its first line). Each case runs on a fresh database. */
public class Probe {
  public static void main(String[] a) throws Exception {
    System.out.println("version=" + Constants.getRawVersion() + " build=" + Constants.getBuildNumber() + " java=" + System.getProperty("java.version"));
    String base = a[0]; String filter = a.length > 2 ? a[2] : ".*";
    List<String> lines = Files.readAllLines(Paths.get(a[1]));
    List<List<String>> cases = new ArrayList<>(); List<String> cur = null;
    for (String l : lines) { if (l.startsWith("@@ ")) { cur = new ArrayList<>(); cases.add(cur); } if (cur != null) cur.add(l); }
    int n = 0;
    for (List<String> c : cases) {
      String name = c.get(0).substring(3).trim(); if (!name.matches(filter)) continue;
      String dir = base + "-" + (n++); del(new File(dir));
      Database db = new DatabaseFactory(dir).create();
      System.out.println("=== " + name);
      String lang = "sql";
      for (int i = 1; i < c.size(); i++) {
        String l = c.get(i);
        if (l.startsWith("lang=")) lang = l.substring(5).trim();
        else if (l.startsWith("setup=")) { String s = l.substring(6); String sl = lang; if (s.startsWith("cypher:")) { sl = "opencypher"; s = s.substring(7);} out("SETUP[" + sl + "] " + s); run(db, sl, s, 3); }
        else if (l.equals("stmt<<")) {
          StringBuilder sb = new StringBuilder(); i++;
          while (i < c.size() && !c.get(i).equals(">>")) { sb.append(c.get(i)).append("\n"); i++; }
          String s = sb.toString().stripTrailing(); String sl = lang;
          if (s.startsWith("lang:")) { int nl = s.indexOf('\n'); sl = s.substring(5, nl).trim(); s = s.substring(nl + 1); }
          out("STMT[" + sl + "] " + s); run(db, sl, s, 30);
        }
      }
      try { db.drop(); } catch (Throwable t) { }
      del(new File(dir));
    }
    System.exit(0);
  }
  static void out(String s) { System.out.println(s); }
  static void run(Database db, String lang, String stmt, int max) {
    if (lang.equals("sqlscript") && !stmt.toUpperCase().contains("BEGIN")) {
      db.begin();
      try { runInner(db, lang, stmt, max); db.commit(); } catch (Throwable t) { try { if (db.isTransactionActive()) db.rollback(); } catch (Throwable x) {} report(t); }
      return;
    }
    try { runInner(db, lang, stmt, max); }
    catch (com.arcadedb.exception.TransactionException te) {
      if (!String.valueOf(te.getMessage()).contains("not begun") || lang.equals("sqlscript")) { report(te); return; }
      try { if (db.isTransactionActive()) db.rollback(); } catch (Throwable x) {}
      db.begin();
      try { runInner(db, lang, stmt, max); db.commit(); } catch (Throwable ex) { try { if (db.isTransactionActive()) db.rollback(); } catch (Throwable x) {} report(ex); }
    } catch (Throwable t) { try { if (db.isTransactionActive()) db.rollback(); } catch (Throwable x) {} report(t); }
  }
  static void report(Throwable t) { Throwable r = t; while (r.getCause() != null && r.getCause() != r) r = r.getCause(); out("  EXC " + t.getClass().getName() + ": " + String.valueOf(t.getMessage()).replace("\n", "\n      ") + (r != t ? "\n      cause " + r.getClass().getName() + ": " + r.getMessage() : "")); }
  static void runInner(Database db, String lang, String stmt, int max) {
    try (ResultSet rs = db.command(lang, stmt)) {
      int n = 0; StringBuilder sb = new StringBuilder();
      while (rs.hasNext()) { Result r = rs.next(); if (n < max) sb.append("  ROW ").append(r.toJSON()).append("\n"); n++; }
      out("  rows=" + n); System.out.print(sb);
    }
  }
  static void del(File f) { if (!f.exists()) return; if (f.isDirectory()) for (File c : f.listFiles()) del(c); f.delete(); }
}
