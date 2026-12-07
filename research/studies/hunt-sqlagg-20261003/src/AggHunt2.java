import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.schema.*;
import com.arcadedb.graph.*;

import java.io.*;
import java.math.BigDecimal;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;

/**
 * AggHunt DBPATH DATA QUERIES OUT [modes]
 * Loads DATA (typed TSV) into several vertex types with different layouts and indexes, then runs every query of
 * QUERIES against each type in each mode (par = default, seq = parallel scan off, tx = inside a transaction),
 * writing one JSON line per (query, type, mode) to OUT.
 */
public class AggHunt2 {
  // type name -> {buckets, indexKind}
  static final String[][] TYPES = {
      { "Vseq1", "1", "none" },
      { "Vb8", "8", "none" },
      { "Vlsm8", "8", "lsm" },
      { "Vlsm1", "1", "lsm" },
      { "Vhash8", "8", "hash" },
      { "Vnull1", "1", "lsmnull" },
      { "Vcomp8", "8", "comp" },
      { "Pbase", "2", "lsm" },
  };
  static final String[] PROPS = { "id:INTEGER", "k:INTEGER", "k2:INTEGER", "g:STRING", "i:INTEGER", "l:LONG", "big:LONG",
      "d:DOUBLE", "dec:DECIMAL", "s:STRING", "b:BOOLEAN" };
  static final String[] IDX = System.getProperty("hunt.idx", "k,g,i,l,d,dec,s,b").split(",");

  public static void main(String[] args) throws Exception {
    String dbPath = args[0];
    List<String> lines = Files.readAllLines(Paths.get(args[1]), StandardCharsets.UTF_8);
    List<String> queries = Files.readAllLines(Paths.get(args[2]), StandardCharsets.UTF_8);
    String outFile = args[3];
    String[] modes = args.length > 4 ? args[4].split(",") : new String[] { "par", "seq", "tx", "txw", "cm", "cmseq" };
    List<Map<String, Object>> extra = new ArrayList<>();
    for (String line : Files.readAllLines(Paths.get(args[5]), StandardCharsets.UTF_8))
      extra.add(parse(line));
    List<Integer> del = new ArrayList<>();
    for (String x : Files.readAllLines(Paths.get(args[6]), StandardCharsets.UTF_8))
      if (!x.isBlank())
        del.add(Integer.parseInt(x.trim()));

    DatabaseFactory factory = new DatabaseFactory(dbPath);
    if (factory.exists())
      factory.open().drop();
    Database db = factory.create();

    for (String[] t : TYPES)
      createType(db, t[0], Integer.parseInt(t[1]), t[2], lines.size() > 0);
    createType(db, "Vempty", 1, "lsm", false);
    createType(db, "Vsmall", 1, "none", false);
    createType(db, "Vsmallidx", 8, "lsm", false);
    db.getConfiguration().setValue(GlobalConfiguration.COMMAND_TIMEOUT, 60_000L);

    List<Map<String, Object>> rows = new ArrayList<>();
    for (String line : lines)
      rows.add(parse(line));
    for (String[] t : TYPES) {
      final String tn = t[0];
      db.transaction(() -> {
        int n = 0;
        for (Map<String, Object> r : rows) {
          MutableVertex v = db.newVertex(targetType(tn, r));
          for (Map.Entry<String, Object> e : r.entrySet())
            v.set(e.getKey(), e.getValue());
          v.save();
          if (++n % 5000 == 0) {
            db.commit();
            db.begin();
          }
        }
      });
    }
    for (String tn : new String[] { "Vsmall", "Vsmallidx" })
      db.transaction(() -> {
        for (Map<String, Object> r : rows.subList(0, Math.min(3000, rows.size()))) {
          MutableVertex v = db.newVertex(tn);
          for (Map.Entry<String, Object> e : r.entrySet())
            v.set(e.getKey(), e.getValue());
          v.save();
        }
      });
    System.out.println("loaded " + rows.size() + " rows into " + TYPES.length + " types");
    for (String[] t : TYPES)
      System.out.println("  " + t[0] + " count=" + db.countType(t[0], false) + " buckets="
          + db.getSchema().getType(t[0]).getBuckets(false).size() + " indexes=" + db.getSchema().getType(t[0]).getAllIndexes(false).size());

    try (PrintWriter out = new PrintWriter(new OutputStreamWriter(new FileOutputStream(outFile), StandardCharsets.UTF_8))) {
      boolean committed = false;
      for (String mode : modes) {
        ((DatabaseInternal) db).getExecutionPlanCache().invalidate();
        db.getConfiguration().setValue(GlobalConfiguration.QUERY_PARALLEL_SCAN, !mode.equals("seq") && !mode.equals("cmseq"));
        if (mode.startsWith("cm") && !committed) {
          for (String tn : dataTypes())
            db.transaction(() -> modify(db, tn, extra, del));
          committed = true;
          System.out.println("committed modifications");
        }
        List<String[]> parsed = new ArrayList<>();
        for (String q : queries)
          if (!q.isBlank() && !q.startsWith("#"))
            parsed.add(q.split("\t", -1));
        if (mode.equals("txw")) {
          for (String tn : dataTypes()) {
            db.begin();
            modify(db, tn, extra, del);
            for (String[] f : parsed)
              if (targets(f[3]).contains(tn))
                runOne(db, out, f, tn, mode, false);
            db.rollback();
          }
        } else
          for (String[] f : parsed)
            for (String tn : targets(f[3]))
              runOne(db, out, f, tn, mode, mode.equals("tx"));
        System.out.println("mode " + mode + ": " + parsed.size() + " queries");
      }
    }
    db.close();
  }

  static List<String> dataTypes() {
    List<String> l = new ArrayList<>();
    for (String[] t : TYPES)
      l.add(t[0]);
    l.add("Vsmall");
    l.add("Vsmallidx");
    return l;
  }

  static List<String> targets(String typesSel) {
    List<String> targets = new ArrayList<>();
    if (typesSel.equals("EMPTY"))
      targets.add("Vempty");
    else if (typesSel.equals("SMALL")) {
      targets.add("Vsmall");
      targets.add("Vsmallidx");
    } else if (typesSel.equals("ALL"))
      for (String[] t : TYPES)
        targets.add(t[0]);
    else
      targets.addAll(Arrays.asList(typesSel.split(",")));
    return targets;
  }

  static void runOne(Database db, PrintWriter out, String[] f, String tn, String mode, boolean tx) {
    String name = f[0], lang = f[1], cols = f[4], aq = f[5];
    String text = aq.replace("{T}", tn);
    StringBuilder sb = new StringBuilder();
    sb.append("{\"q\":").append(js(name)).append(",\"t\":").append(js(tn)).append(",\"m\":").append(js(mode));
    try {
      List<String> res = run(db, lang, text, cols.split(","), tx);
      sb.append(",\"rows\":[").append(String.join(",", res)).append("]");
    } catch (Throwable e) {
      String msg = e.getClass().getSimpleName() + ": " + e.getMessage();
      if (msg.length() > 400)
        msg = msg.substring(0, 400);
      sb.append(",\"err\":").append(js(msg));
    }
    sb.append("}");
    out.println(sb);
    out.flush();
  }

  static void createType(Database db, String name, int buckets, String idx, boolean unused) {
    db.command("sql", "CREATE VERTEX TYPE " + name + " BUCKETS " + buckets);
    for (String p : PROPS) {
      String[] pp = p.split(":");
      db.command("sql", "CREATE PROPERTY " + name + "." + pp[0] + " " + pp[1]);
    }
    if (name.equals("Pbase")) {
      db.command("sql", "CREATE VERTEX TYPE Pc1 EXTENDS Pbase BUCKETS 3");
      db.command("sql", "CREATE VERTEX TYPE Pc2 EXTENDS Pbase BUCKETS 1");
    }
    if (idx.equals("none"))
      return;
    if (idx.equals("comp")) {
      db.command("sql", "CREATE INDEX ON " + name + " (k, k2) NOTUNIQUE");
      db.command("sql", "CREATE INDEX ON " + name + " (g, s) NOTUNIQUE");
      db.command("sql", "CREATE INDEX ON " + name + " (d) NOTUNIQUE");
      return;
    }
    for (String p : IDX) {
      String kind = switch (idx) {
        case "lsm" -> "NOTUNIQUE";
        case "lsmnull" -> "NOTUNIQUE NULL_STRATEGY INDEX";
        case "hash" -> "NOTUNIQUE_HASH";
        default -> throw new IllegalArgumentException(idx);
      };
      if (idx.equals("hash") && (p.equals("b")))
        continue;
      db.command("sql", "CREATE INDEX ON " + name + " (" + p + ") " + kind);
    }
  }

  static String targetType(String tn, Map<String, Object> r) {
    if (!tn.equals("Pbase"))
      return tn;
    int id = (Integer) r.get("id");
    return id % 3 == 0 ? "Pbase" : (id % 3 == 1 ? "Pc1" : "Pc2");
  }

  static void modify(Database db, String tn, List<Map<String, Object>> extra, List<Integer> del) {
    // delete in chunks so the IN list stays short
    for (int i = 0; i < del.size(); i += 200) {
      List<Integer> part = del.subList(i, Math.min(del.size(), i + 200));
      db.command("sql", "DELETE FROM " + tn + " WHERE id IN " + part);
    }
    for (Map<String, Object> r : extra) {
      MutableVertex v = db.newVertex(targetType(tn, r));
      for (Map.Entry<String, Object> e : r.entrySet())
        v.set(e.getKey(), e.getValue());
      v.save();
    }
  }

  static Map<String, Object> parse(String line) {
    Map<String, Object> r = new LinkedHashMap<>();
    for (String f : line.split("\t")) {
      int eq = f.indexOf('=');
      String k = f.substring(0, eq);
      String v = f.substring(eq + 1);
      Object o;
      if (v.equals("N"))
        o = null;
      else {
        char t = v.charAt(0);
        String x = v.substring(2);
        o = switch (t) {
          case 'I' -> Integer.parseInt(x);
          case 'L' -> Long.parseLong(x);
          case 'D' -> Double.parseDouble(x);
          case 'M' -> new BigDecimal(x);
          case 'S' -> URLDecoder.decode(x, StandardCharsets.UTF_8);
          case 'B' -> Boolean.parseBoolean(x);
          default -> throw new IllegalArgumentException(v);
        };
      }
      r.put(k, o);
    }
    return r;
  }

  static List<String> run(Database db, String lang, String text, String[] cols, boolean tx) {
    List<String> res = new ArrayList<>();
    if (tx)
      db.begin();
    try {
      try (ResultSet rs = db.query(lang, text)) {
        while (rs.hasNext()) {
          Result r = rs.next();
          StringBuilder sb = new StringBuilder("[");
          for (int i = 0; i < cols.length; i++) {
            if (i > 0)
              sb.append(",");
            Object v = r.hasProperty(cols[i]) ? r.getProperty(cols[i]) : MISSING;
            sb.append(js(enc(v)));
          }
          sb.append("]");
          res.add(sb.toString());
        }
      }
    } finally {
      if (tx)
        db.rollback();
    }
    return res;
  }

  static final Object MISSING = new Object();

  static String enc(Object v) {
    if (v == MISSING)
      return "?";
    if (v == null)
      return "N";
    if (v instanceof Integer)
      return "I:" + v;
    if (v instanceof Long)
      return "L:" + v;
    if (v instanceof Short)
      return "H:" + v;
    if (v instanceof Double)
      return "D:" + v;
    if (v instanceof Float)
      return "F:" + v;
    if (v instanceof BigDecimal bd)
      return "M:" + bd.toPlainString();
    if (v instanceof String)
      return "S:" + v;
    if (v instanceof Boolean)
      return "B:" + v;
    if (v instanceof Collection<?> c) {
      List<String> parts = new ArrayList<>();
      for (Object o : c)
        parts.add(enc(o));
      return "C:" + parts;
    }
    return "X:" + v.getClass().getSimpleName() + ":" + v;
  }

  static String js(String s) {
    StringBuilder sb = new StringBuilder("\"");
    for (int i = 0; i < s.length(); i++) {
      char c = s.charAt(i);
      if (c == '"' || c == '\\')
        sb.append('\\').append(c);
      else if (c < 0x20 || c > 0x7e)
        sb.append(String.format("\\u%04x", (int) c));
      else
        sb.append(c);
    }
    return sb.append('"').toString();
  }
}
