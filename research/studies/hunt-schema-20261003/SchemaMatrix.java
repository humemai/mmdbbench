import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.schema.*;
import com.arcadedb.serializer.json.JSONObject;

import java.math.*;
import java.time.*;
import java.util.*;

/**
 * Differential write-path matrix: one declared property type per document/vertex/edge type, the same input value written
 * through every write path, read back from the committed record. Prints one TSV row per (type, input, path).
 *
 *   java SchemaMatrix <dbDir> [typeFilter] [inputFilter]
 */
public class SchemaMatrix {
  static Database db;
  static int seq = 0;
  static RID nodeA, nodeB; // for LINK inputs
  static String typeFilter, inputFilter;

  record In(String label, Object java, String sql, String json, String cy) {
  }

  static final LocalDateTime LDT = LocalDateTime.of(2026, 10, 3, 10, 20, 30, 123456789);

  static List<In> inputs() {
    final List<In> l = new ArrayList<>();
    l.add(new In("int12", 12, "12", "12", "12"));
    l.add(new In("int300", 300, "300", "300", "300"));
    l.add(new In("int40000", 40000, "40000", "40000", "40000"));
    l.add(new In("long3e9", 3000000000L, "3000000000", "3000000000", "3000000000"));
    l.add(new In("bigint20", new BigInteger("12345678901234567890"), "12345678901234567890", "12345678901234567890", null));
    l.add(new In("dbl12_0", 12.0d, "12.0", "12.0", "12.0"));
    l.add(new In("dbl12_7", 12.7d, "12.7", "12.7", "12.7"));
    l.add(new In("dbl0_5", 0.5d, "0.5", "0.5", "0.5"));
    l.add(new In("dbl1e19", 1e19d, "10000000000000000000.0", "1e19", "1e19"));
    l.add(new In("float0_1", 0.1f, null, null, null));
    l.add(new In("dec12_50", new BigDecimal("12.50"), null, null, null));
    l.add(new In("long2p32", 4294967296L, "4294967296", "4294967296", "4294967296"));
    l.add(new In("str12", "12", "'12'", "\"12\"", "'12'"));
    l.add(new In("str12_7", "12.7", "'12.7'", "\"12.7\"", "'12.7'"));
    l.add(new In("strAbc", "abc", "'abc'", "\"abc\"", "'abc'"));
    l.add(new In("strEmpty", "", "''", "\"\"", "''"));
    l.add(new In("strTrue", "true", "'true'", "\"true\"", "'true'"));
    l.add(new In("strDate", "2026-10-03", "'2026-10-03'", "\"2026-10-03\"", "'2026-10-03'"));
    l.add(new In("strSqlTs", "2026-10-03 10:20:30.123456", "'2026-10-03 10:20:30.123456'", "\"2026-10-03 10:20:30.123456\"",
        "'2026-10-03 10:20:30.123456'"));
    l.add(new In("strIso", "2026-10-03T10:20:30.123456789", "'2026-10-03T10:20:30.123456789'", "\"2026-10-03T10:20:30.123456789\"",
        "'2026-10-03T10:20:30.123456789'"));
    l.add(new In("strEpoch", "1791000000000", "'1791000000000'", "\"1791000000000\"", "'1791000000000'"));
    l.add(new In("epochLong", 1791000000000L, "1791000000000", "1791000000000", "1791000000000"));
    l.add(new In("boolTrue", true, "true", "true", "true"));
    l.add(new In("null", null, "null", "null", "null"));
    l.add(new In("utilDate", new Date(1791000000123L), null, null, null));
    l.add(new In("localDate", LocalDate.of(2026, 10, 3), null, null, "date('2026-10-03')"));
    l.add(new In("ldt", LDT, null, null, "localdatetime('2026-10-03T10:20:30.123456789')"));
    l.add(new In("zdt", LDT.atZone(ZoneOffset.UTC), null, null, "datetime('2026-10-03T10:20:30.123456789Z')"));
    l.add(new In("listInt", new ArrayList<>(List.of(1, 2)), "[1,2]", "[1,2]", "[1,2]"));
    l.add(new In("listStr", new ArrayList<>(List.of("a", "b")), "['a','b']", "[\"a\",\"b\"]", "['a','b']"));
    l.add(new In("listStrNum", new ArrayList<>(List.of("12")), "['12']", "[\"12\"]", "['12']"));
    l.add(new In("listStrDate", new ArrayList<>(List.of("2026-10-03")), "['2026-10-03']", "[\"2026-10-03\"]", "['2026-10-03']"));
    l.add(new In("listLdt", new ArrayList<>(List.of(LDT)), null, null, "[localdatetime('2026-10-03T10:20:30.123456789')]"));
    l.add(new In("listLocalDate", new ArrayList<>(List.of(LocalDate.of(2026, 10, 3))), null, null, "[date('2026-10-03')]"));
    l.add(new In("listUtilDate", new ArrayList<>(List.of(new Date(1791000000123L))), null, null, null));
    l.add(new In("listDbl", new ArrayList<>(List.of(1.5d)), "[1.5]", "[1.5]", "[1.5]"));
    l.add(new In("listBool", new ArrayList<>(List.of(true)), "[true]", "[true]", "[true]"));
    l.add(new In("mapInt", new LinkedHashMap<>(Map.of("a", 1)), "{\"a\":1}", "{\"a\":1}", "{a:1}"));
    l.add(new In("mapStrNum", new LinkedHashMap<>(Map.of("a", "12")), "{\"a\":\"12\"}", "{\"a\":\"12\"}", "{a:'12'}"));
    l.add(new In("mapLdt", new LinkedHashMap<>(Map.of("a", LDT)), null, null, "{a: localdatetime('2026-10-03T10:20:30.123456789')}"));
    l.add(new In("mapEmb", new LinkedHashMap<>(Map.of("@type", "Emb", "x", 1)), "{\"@type\":\"Emb\",\"x\":1}", "{\"@type\":\"Emb\",\"x\":1}",
        "{`@type`:'Emb', x:1}"));
    l.add(new In("bytes", new byte[] { 1, 2, 3 }, null, null, null));
    l.add(new In("ridObj", nodeA, nodeA.toString(), null, null));
    l.add(new In("ridStr", nodeA.toString(), "'" + nodeA + "'", "\"" + nodeA + "\"", "'" + nodeA + "'"));
    return l;
  }

  static final String[] TYPES = { "BOOLEAN", "BYTE", "SHORT", "INTEGER", "LONG", "FLOAT", "DOUBLE", "DECIMAL", "STRING", "BINARY",
      "DATE", "DATETIME", "DATETIME_MICROS", "DATETIME_NANOS", "DATETIME_SECOND", "LIST", "MAP", "EMBEDDED", "EMBEDDED OF Emb", "LINK",
      "LIST OF INTEGER", "LIST OF LONG", "LIST OF SHORT", "LIST OF DOUBLE", "LIST OF FLOAT", "LIST OF DECIMAL", "LIST OF STRING",
      "LIST OF BOOLEAN", "LIST OF DATE", "LIST OF DATETIME", "LIST OF DATETIME_MICROS", "LIST OF DATETIME_SECOND", "MAP OF INTEGER",
      "MAP OF STRING", "MAP OF DATE", "MAP OF DATETIME", "MAP OF DATETIME_MICROS", "UNDECLARED" };

  static String tn(String kind, String t) {
    return kind + "_" + t.replace(' ', '_');
  }

  public static void main(String[] a) throws Exception {
    typeFilter = a.length > 1 ? a[1] : null;
    inputFilter = a.length > 2 ? a[2] : null;
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    System.out.println("# ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));

    db.command("sql", "CREATE DOCUMENT TYPE Emb");
    db.command("sql", "CREATE VERTEX TYPE Node");
    db.command("sql", "CREATE PROPERTY Node.k STRING");
    db.command("sql", "CREATE INDEX ON Node (k) UNIQUE");
    for (String t : TYPES) {
      if (typeFilter != null && !t.matches(typeFilter))
        continue;
      for (String kind : new String[] { "D", "V", "E" }) {
        final String name = tn(kind, t);
        db.command("sql", "CREATE " + (kind.equals("D") ? "DOCUMENT" : kind.equals("V") ? "VERTEX" : "EDGE") + " TYPE " + name);
        if (!t.equals("UNDECLARED"))
          db.command("sql", "CREATE PROPERTY " + name + ".p " + t);
        if (!kind.equals("E")) {
          db.command("sql", "CREATE PROPERTY " + name + ".k STRING");
          db.command("sql", "CREATE INDEX ON " + name + " (k) UNIQUE");
        }
      }
    }
    db.transaction(() -> {
      nodeA = db.newVertex("Node").set("k", "A").save().getIdentity();
      nodeB = db.newVertex("Node").set("k", "B").save().getIdentity();
    });

    for (String t : TYPES) {
      if (typeFilter != null && !t.matches(typeFilter))
        continue;
      for (In in : inputs()) {
        if (inputFilter != null && !in.label.matches(inputFilter))
          continue;
        runAll(t, in);
      }
    }
    db.close();
    System.exit(0);
  }

  interface Writer {
    RID write() throws Exception;
  }

  static void row(String t, In in, String path, Writer w) {
    String outcome;
    try {
      final RID rid = w.write();
      if (db.isTransactionActive())
        db.commit();
      outcome = readBack(rid);
    } catch (Throwable e) {
      try {
        if (db.isTransactionActive())
          db.rollback();
      } catch (Throwable ignore) {
      }
      outcome = "ERR " + err(e);
    }
    System.out.println("R\t" + t + "\t" + in.label + "\t" + path + "\t" + outcome);
  }

  static String readBack(RID rid) {
    if (rid == null)
      return "NORID";
    try {
      final Document d = db.lookupByRID(rid, true).asDocument(true);
      if (!d.has("p"))
        return "ABSENT";
      return "OK " + fmt(d.get("p"));
    } catch (Throwable e) {
      return "READERR " + err(e);
    }
  }

  static String err(Throwable e) {
    final StringBuilder sb = new StringBuilder();
    Throwable c = e;
    int depth = 0;
    while (c != null && depth < 3) {
      if (depth > 0)
        sb.append(" <- ");
      String m = String.valueOf(c.getMessage()).replace('\n', ' ').replace('\t', ' ');
      if (m.length() > 160)
        m = m.substring(0, 160) + "...";
      sb.append(c.getClass().getSimpleName()).append(": ").append(m);
      if (c.getCause() == c)
        break;
      c = c.getCause();
      depth++;
    }
    return sb.toString();
  }

  static String fmt(Object v) {
    if (v == null)
      return "null";
    if (v instanceof byte[] b)
      return "byte[]" + Arrays.toString(b);
    if (v instanceof List<?> list) {
      final StringBuilder sb = new StringBuilder("List[");
      for (int i = 0; i < list.size(); i++)
        sb.append(i > 0 ? ", " : "").append(fmt(list.get(i)));
      return sb.append("]").toString();
    }
    if (v instanceof Map<?, ?> m) {
      final StringBuilder sb = new StringBuilder("Map{");
      int i = 0;
      for (Map.Entry<?, ?> e : m.entrySet())
        sb.append(i++ > 0 ? ", " : "").append(e.getKey()).append("=").append(fmt(e.getValue()));
      return sb.append("}").toString();
    }
    if (v instanceof EmbeddedDocument ed)
      return "Embedded<" + ed.getTypeName() + ">" + fmt(ed.toMap(false));
    if (v instanceof Identifiable id && !(v instanceof RID))
      return "Record:" + id.getIdentity();
    return v.getClass().getSimpleName() + ":" + v;
  }

  static Map<String, Object> m(Object... kv) {
    final Map<String, Object> map = new LinkedHashMap<>();
    for (int i = 0; i < kv.length; i += 2)
      map.put((String) kv[i], kv[i + 1]);
    return map;
  }

  static RID ridOf(ResultSet rs) {
    RID rid = null;
    while (rs.hasNext()) {
      final Result r = rs.next();
      if (r.isElement()) {
        rid = r.getElement().get().getIdentity();
        continue;
      }
      for (String pn : r.getPropertyNames()) {
        final Object o = r.getProperty(pn);
        if (o instanceof Identifiable id)
          rid = id.getIdentity();
        else if (o instanceof Result rr && rr.isElement())
          rid = rr.getElement().get().getIdentity();
      }
      if (rid == null && r.getProperty("@rid") != null)
        rid = (RID) r.getProperty("@rid");
    }
    rs.close();
    return rid;
  }

  static String key() {
    return "k" + (++seq);
  }

  static RID emptyDoc(String type, String k) {
    final RID[] r = new RID[1];
    db.transaction(() -> r[0] = db.newDocument(type).set("k", k).save().getIdentity());
    return r[0];
  }

  static RID emptyVertex(String type, String k) {
    final RID[] r = new RID[1];
    db.transaction(() -> r[0] = db.newVertex(type).set("k", k).save().getIdentity());
    return r[0];
  }

  static RID[] nodePair() {
    final RID[] r = new RID[2];
    final String k1 = key(), k2 = key();
    db.transaction(() -> {
      r[0] = db.newVertex("Node").set("k", k1).save().getIdentity();
      r[1] = db.newVertex("Node").set("k", k2).save().getIdentity();
    });
    return r;
  }

  static RID findByK(String type, String k) {
    return ridOf(db.query("sql", "SELECT FROM " + type + " WHERE k = ?", k));
  }

    @SuppressWarnings("unchecked")
  static Object cp(Object o) {
    if (o instanceof List<?> l) {
      final List<Object> r = new ArrayList<>();
      for (Object x : l)
        r.add(cp(x));
      return r;
    }
    if (o instanceof Map<?, ?> mm) {
      final Map<String, Object> r = new LinkedHashMap<>();
      for (Map.Entry<?, ?> e : mm.entrySet())
        r.put((String) e.getKey(), cp(e.getValue()));
      return r;
    }
    if (o instanceof byte[] b)
      return b.clone();
    return o;
  }

static void runAll(String t, In in) {
    final String D = tn("D", t), V = tn("V", t), E = tn("E", t);

    // ---------------- Java API ----------------
    row(t, in, "api.doc.set", () -> {
      db.begin();
      return db.newDocument(D).set("k", key()).set("p", cp(in.java)).save().getIdentity();
    });
    row(t, in, "api.vtx.set", () -> {
      db.begin();
      return db.newVertex(V).set("k", key()).set("p", cp(in.java)).save().getIdentity();
    });
    row(t, in, "api.edge.newEdge", () -> {
      final RID[] n = nodePair();
      db.begin();
      return db.lookupByRID(n[0], true).asVertex().newEdge(E, n[1], "p", cp(in.java)).getIdentity();
    });
    row(t, in, "api.doc.fromMap", () -> {
      db.begin();
      return db.newDocument(D).fromMap(m("k", key(), "p", cp(in.java))).save().getIdentity();
    });
    if (in.json != null)
      row(t, in, "api.doc.fromJSON", () -> {
        db.begin();
        return db.newDocument(D).fromJSON(new JSONObject("{\"k\":\"" + key() + "\",\"p\":" + in.json + "}")).save().getIdentity();
      });
    row(t, in, "api.doc.update", () -> {
      final RID rid = emptyDoc(D, key());
      db.begin();
      db.lookupByRID(rid, true).asDocument(true).modify().set("p", cp(in.java)).save();
      return rid;
    });
    row(t, in, "api.batch.vertex", () -> {
      final MutableVertex[] mv = new MutableVertex[1];
      try (GraphBatch b = db.batch().build()) {
        db.begin();
        mv[0] = b.createVertex(V, "k", key(), "p", cp(in.java));
        db.commit();
      }
      return mv[0].getIdentity();
    });
    row(t, in, "api.batch.edge", () -> {
      final RID[] n = nodePair();
      try (GraphBatch b = db.batch().build()) {
        b.newEdge(n[0], E, n[1], "p", cp(in.java));
      }
      final Iterator<Edge> it = db.lookupByRID(n[0], true).asVertex().getEdges(Vertex.DIRECTION.OUT, E).iterator();
      return it.hasNext() ? it.next().getIdentity() : null;
    });
    row(t, in, "api.batch.edgeMap", () -> {
      final RID[] n = nodePair();
      try (GraphBatch b = db.batch().build()) {
        b.newEdge(n[0], E, n[1], m("p", cp(in.java)));
      }
      final Iterator<Edge> it = db.lookupByRID(n[0], true).asVertex().getEdges(Vertex.DIRECTION.OUT, E).iterator();
      return it.hasNext() ? it.next().getIdentity() : null;
    });

    // ---------------- SQL ----------------
    if (in.sql != null) {
      row(t, in, "sql.insert.set.lit", () -> {
        db.begin();
        return ridOf(db.command("sql", "INSERT INTO " + D + " SET k = ?, p = " + in.sql, key()));
      });
      row(t, in, "sql.insert.values.lit", () -> {
        db.begin();
        return ridOf(db.command("sql", "INSERT INTO " + D + " (k, p) VALUES (?, " + in.sql + ")", key()));
      });
      row(t, in, "sql.update.set.lit", () -> {
        final RID rid = emptyDoc(D, key());
        db.begin();
        db.command("sql", "UPDATE " + rid + " SET p = " + in.sql).close();
        return rid;
      });
      row(t, in, "sql.upsert.lit", () -> {
        final String k = key();
        db.begin();
        db.command("sql", "UPDATE " + D + " SET k = ?, p = " + in.sql + " UPSERT WHERE k = ?", k, k).close();
        db.commit();
        return findByK(D, k);
      });
      row(t, in, "sql.create.vertex.lit", () -> {
        db.begin();
        return ridOf(db.command("sql", "CREATE VERTEX " + V + " SET k = ?, p = " + in.sql, key()));
      });
      row(t, in, "sql.create.edge.lit", () -> {
        final RID[] n = nodePair();
        db.begin();
        return ridOf(db.command("sql", "CREATE EDGE " + E + " FROM " + n[0] + " TO " + n[1] + " SET p = " + in.sql));
      });
    }
    row(t, in, "sql.insert.set.pos", () -> {
      db.begin();
      return ridOf(db.command("sql", "INSERT INTO " + D + " SET k = ?, p = ?", key(), cp(in.java)));
    });
    row(t, in, "sql.insert.set.named", () -> {
      db.begin();
      return ridOf(db.command("sql", "INSERT INTO " + D + " SET k = :k, p = :v", m("k", key(), "v", cp(in.java))));
    });
    row(t, in, "sql.insert.content.param", () -> {
      db.begin();
      return ridOf(db.command("sql", "INSERT INTO " + D + " CONTENT :c", m("c", m("k", key(), "p", cp(in.java)))));
    });
    row(t, in, "sql.update.set.param", () -> {
      final RID rid = emptyDoc(D, key());
      db.begin();
      db.command("sql", "UPDATE " + rid + " SET p = :v", m("v", cp(in.java))).close();
      return rid;
    });
    row(t, in, "sql.upsert.param", () -> {
      final String k = key();
      db.begin();
      db.command("sql", "UPDATE " + D + " SET k = :k, p = :v UPSERT WHERE k = :k", m("k", k, "v", cp(in.java))).close();
      db.commit();
      return findByK(D, k);
    });
    if (in.json != null) {
      row(t, in, "sql.insert.content.json", () -> {
        db.begin();
        return ridOf(db.command("sql", "INSERT INTO " + D + " CONTENT {\"k\":\"" + key() + "\",\"p\":" + in.json + "}"));
      });
      row(t, in, "sql.update.merge.json", () -> {
        final RID rid = emptyDoc(D, key());
        db.begin();
        db.command("sql", "UPDATE " + rid + " MERGE {\"p\":" + in.json + "}").close();
        return rid;
      });
      row(t, in, "sql.update.content.json", () -> {
        final String k = key();
        final RID rid = emptyDoc(D, k);
        db.begin();
        db.command("sql", "UPDATE " + rid + " CONTENT {\"k\":\"" + k + "\",\"p\":" + in.json + "}").close();
        return rid;
      });
    }

    // ---------------- openCypher ----------------
    if (in.cy != null) {
      row(t, in, "cy.create.lit", () -> {
        db.begin();
        return ridOf(db.command("opencypher", "CREATE (n:" + V + " {k: $k, p: " + in.cy + "}) RETURN n", m("k", key())));
      });
      row(t, in, "cy.merge.lit", () -> {
        db.begin();
        return ridOf(db.command("opencypher", "MERGE (n:" + V + " {k: $k, p: " + in.cy + "}) RETURN n", m("k", key())));
      });
      row(t, in, "cy.set.lit", () -> {
        final String k = key();
        final RID rid = emptyVertex(V, k);
        db.begin();
        db.command("opencypher", "MATCH (n:" + V + " {k: $k}) SET n.p = " + in.cy, m("k", k)).close();
        return rid;
      });
      row(t, in, "cy.setplus.lit", () -> {
        final String k = key();
        final RID rid = emptyVertex(V, k);
        db.begin();
        db.command("opencypher", "MATCH (n:" + V + " {k: $k}) SET n += {p: " + in.cy + "}", m("k", k)).close();
        return rid;
      });
      row(t, in, "cy.seteq.lit", () -> {
        final String k = key();
        final RID rid = emptyVertex(V, k);
        db.begin();
        db.command("opencypher", "MATCH (n:" + V + " {k: $k}) SET n = {k: $k, p: " + in.cy + "}", m("k", k)).close();
        return rid;
      });
      row(t, in, "cy.create.rel.lit", () -> {
        final RID[] n = nodePair();
        db.begin();
        return ridOf(db.command("opencypher",
            "MATCH (a:Node), (b:Node) WHERE a.k = $a AND b.k = $b CREATE (a)-[r:" + E + " {p: " + in.cy + "}]->(b) RETURN r",
            m("a", db.lookupByRID(n[0], true).asDocument().getString("k"), "b", db.lookupByRID(n[1], true).asDocument().getString("k"))));
      });
    }
    row(t, in, "cy.create.param", () -> {
      db.begin();
      return ridOf(db.command("opencypher", "CREATE (n:" + V + " {k: $k, p: $v}) RETURN n", m("k", key(), "v", cp(in.java))));
    });
    row(t, in, "cy.create.mapparam", () -> {
      db.begin();
      return ridOf(db.command("opencypher", "CREATE (n:" + V + " $props) RETURN n", m("props", m("k", key(), "p", cp(in.java)))));
    });
    row(t, in, "cy.merge.param", () -> {
      db.begin();
      return ridOf(db.command("opencypher", "MERGE (n:" + V + " {k: $k, p: $v}) RETURN n", m("k", key(), "v", cp(in.java))));
    });
    row(t, in, "cy.set.param", () -> {
      final String k = key();
      final RID rid = emptyVertex(V, k);
      db.begin();
      db.command("opencypher", "MATCH (n:" + V + " {k: $k}) SET n.p = $v", m("k", k, "v", cp(in.java))).close();
      return rid;
    });
    row(t, in, "cy.setplus.param", () -> {
      final String k = key();
      final RID rid = emptyVertex(V, k);
      db.begin();
      db.command("opencypher", "MATCH (n:" + V + " {k: $k}) SET n += $m", m("k", k, "m", m("p", cp(in.java)))).close();
      return rid;
    });
    row(t, in, "cy.seteq.param", () -> {
      final String k = key();
      final RID rid = emptyVertex(V, k);
      db.begin();
      db.command("opencypher", "MATCH (n:" + V + " {k: $k}) SET n = $m", m("k", k, "m", m("k", k, "p", cp(in.java)))).close();
      return rid;
    });
    row(t, in, "cy.create.rel.param", () -> {
      final RID[] n = nodePair();
      db.begin();
      return ridOf(db.command("opencypher",
          "MATCH (a:Node), (b:Node) WHERE a.k = $a AND b.k = $b CREATE (a)-[r:" + E + " {p: $v}]->(b) RETURN r",
          m("a", db.lookupByRID(n[0], true).asDocument().getString("k"), "b", db.lookupByRID(n[1], true).asDocument().getString("k"), "v",
              cp(in.java))));
    });
  }
}
