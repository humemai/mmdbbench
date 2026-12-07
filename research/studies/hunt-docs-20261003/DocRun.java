import com.arcadedb.Constants;
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.serializer.json.JSONObject;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.regex.*;

/** args: dbBase stmts.tsv out.jsonl [pageFilterRegex] ; replays each page's statements in order on one fresh database. */
public class DocRun {
  static final Pattern MISSING = Pattern.compile("[Tt]ype (?:with name )?'?([A-Za-z_][A-Za-z0-9_]*)'? (?:was )?(?:not found|does not exist)|[Cc]lass '?([A-Za-z_][A-Za-z0-9_]*)'? not found|Type '([A-Za-z_][A-Za-z0-9_]*)' not found");
  static final Pattern PROP = Pattern.compile("index on type '([A-Za-z_][A-Za-z0-9_]*)\\.([A-Za-z_][A-Za-z0-9_]*)' because the property does not exist");
  public static void main(String[] a) throws Exception {
    System.out.println("version=" + Constants.getRawVersion() + " build=" + Constants.getBuildNumber() + " java=" + System.getProperty("java.version"));
    String base = a[0]; String tsv = a[1]; String out = a[2]; String filter = a.length > 3 ? a[3] : ".*";
    LinkedHashMap<String, List<String[]>> pages = new LinkedHashMap<>();
    for (String l : Files.readAllLines(Paths.get(tsv))) {
      String[] f = l.split("\t", -1);
      if (!f[0].matches(filter)) continue;
      pages.computeIfAbsent(f[0], k -> new ArrayList<>()).add(f);
    }
    ExecutorService ex = Executors.newCachedThreadPool(r -> { Thread t = new Thread(r); t.setDaemon(true); return t; });
    try (PrintWriter pw = new PrintWriter(new FileWriter(out))) {
      int pn = 0;
      for (var e : pages.entrySet()) {
        String dir = base + "-" + (pn++);
        deleteRec(new File(dir));
        Database db = new DatabaseFactory(dir).create();
        File fx = new File("/in/fixtures/" + e.getKey().replace('/', '_') + ".sql");
        if (fx.exists()) for (String st : new String(Files.readAllBytes(fx.toPath())).split("\n;;\n")) { if (st.isBlank()) continue; try { try { db.command("sql", st); } catch (com.arcadedb.exception.TransactionException te) { db.begin(); db.command("sql", st); db.commit(); } } catch (Throwable t) { System.out.println("FIXTURE FAIL " + e.getKey() + ": " + st.substring(0, Math.min(80, st.length())) + " -> " + t.getMessage()); } }
        for (String[] f : e.getValue()) {
          String stmt = new String(Base64.getDecoder().decode(f[4]));
          JSONObject o = new JSONObject();
          o.put("page", f[0]); o.put("line", Integer.parseInt(f[1])); o.put("lang", f[2]); o.put("kind", f[3]); o.put("stmt", stmt);
          List<String> auto = new ArrayList<>();
          for (int attempt = 0; attempt < 6; attempt++) {
            final Database fdb = db;
            Future<String> fu = ex.submit(() -> run(fdb, f[2], stmt));
            long t0 = System.nanoTime();
            try {
              String r = fu.get(60, TimeUnit.SECONDS);
              o.put("ok", true); o.put("result", r); o.put("ms", (System.nanoTime() - t0) / 1000000);
              break;
            } catch (TimeoutException te) {
              fu.cancel(true); o.put("ok", false); o.put("exc", "TIMEOUT"); o.put("msg", "60s"); break;
            } catch (ExecutionException ee) {
              Throwable t = ee.getCause(); Throwable root = t; while (root.getCause() != null && root.getCause() != root) root = root.getCause();
              String msg = String.valueOf(t.getMessage()) + " || " + root.getClass().getSimpleName() + ": " + root.getMessage();
              Matcher pm = PROP.matcher(msg);
              if (attempt < 5 && pm.find()) {
                try { db.command("sql", "CREATE PROPERTY `" + pm.group(1) + "`.`" + pm.group(2) + "` IF NOT EXISTS STRING"); auto.add(pm.group(1) + "." + pm.group(2)); continue; } catch (Throwable x) { }
              }
              Matcher m = MISSING.matcher(msg);
              if (attempt < 5 && m.find()) {
                String ty = m.group(1) != null ? m.group(1) : (m.group(2) != null ? m.group(2) : m.group(3));
                try { if (db.isTransactionActive()) db.rollback(); } catch (Throwable x) {}
                try { db.command("sql", "CREATE VERTEX TYPE `" + ty + "` IF NOT EXISTS"); auto.add(ty); continue; } catch (Throwable x) { }
              }
              o.put("ok", false); o.put("exc", t.getClass().getSimpleName()); o.put("msg", msg.length() > 700 ? msg.substring(0, 700) : msg);
              try { if (db.isTransactionActive()) db.rollback(); } catch (Throwable x) {}
              break;
            }
          }
          if (!auto.isEmpty()) o.put("auto", auto.toString());
          pw.println(o.toString()); pw.flush();
        }
        try { db.drop(); } catch (Throwable t) { try { db.close(); } catch (Throwable t2) {} }
        deleteRec(new File(dir));
      }
    }
    System.exit(0);
  }
  static String run(Database db, String lang, String stmt) {
    try { return run0(db, lang, stmt); }
    catch (com.arcadedb.exception.TransactionException te) {
      if (!String.valueOf(te.getMessage()).contains("not begun")) throw te;
      try { if (db.isTransactionActive()) db.rollback(); } catch (Throwable x) {}
      db.begin();
      try { String r = run0(db, lang, stmt); db.commit(); return r; }
      catch (RuntimeException ex) { try { if (db.isTransactionActive()) db.rollback(); } catch (Throwable x) {} throw ex; }
    }
  }
  static String run0(Database db, String lang, String stmt) {
    try (ResultSet rs = db.command(lang, stmt)) {
      StringBuilder sb = new StringBuilder(); int n = 0;
      while (rs.hasNext()) { Result r = rs.next(); if (n < 6) { String s = r.toJSON().toString(); sb.append(s.length() > 400 ? s.substring(0, 400) + "..." : s).append("\n"); } n++; }
      return "rows=" + n + "\n" + sb;
    }
  }
  static void deleteRec(File f) { if (!f.exists()) return; if (f.isDirectory()) for (File c : f.listFiles()) deleteRec(c); f.delete(); }
}
