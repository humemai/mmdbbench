import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import com.arcadedb.serializer.json.JSONObject;

import java.util.*;

/**
 * Constraint matrix: for each property constraint, a violating write through every write path (create with a violating
 * value, create without the property, update to a violating value, update that removes the property). Prints one TSV row
 * per (constraint, case, path): ERR (refused) or OK <stored value>.
 *
 *   java ConstraintMatrix <dbDir> [specFilter]
 */
public class ConstraintMatrix {
  static Database db;
  static int seq = 0;

  /**
   * name, property DDL, valid value (java, sql, json, cypher), violating value (java, sql, json, cypher). A null violating
   * value means the constraint is about presence (MANDATORY) or is not violated by a value (DEFAULT).
   */
  record Spec(String name, String ddl, Object okJ, String okS, String okJs, String okC, Object badJ, String badS, String badJs,
              String badC) {
  }

  static List<Spec> specs() {
    final List<Spec> l = new ArrayList<>();
    l.add(new Spec("MANDATORY", "STRING (mandatory true)", "a", "'a'", "\"a\"", "'a'", null, null, null, null));
    l.add(new Spec("NOTNULL", "STRING (notnull true)", "a", "'a'", "\"a\"", "'a'", null, "null", "null", "null"));
    l.add(new Spec("MANDNN", "STRING (mandatory true, notnull true)", "a", "'a'", "\"a\"", "'a'", null, "null", "null", "null"));
    l.add(new Spec("READONLY", "STRING (readonly true)", "a", "'a'", "\"a\"", "'a'", "b", "'b'", "\"b\"", "'b'"));
    l.add(new Spec("MIN_INT", "INTEGER (min 10)", 15, "15", "15", "15", 5, "5", "5", "5"));
    l.add(new Spec("MAX_INT", "INTEGER (max 20)", 15, "15", "15", "15", 25, "25", "25", "25"));
    l.add(new Spec("MIN_LONG", "LONG (min 10)", 15L, "15", "15", "15", 5L, "5", "5", "5"));
    l.add(new Spec("MAX_DOUBLE", "DOUBLE (max 20)", 15.0, "15.0", "15.0", "15.0", 25.5, "25.5", "25.5", "25.5"));
    l.add(new Spec("MAX_DECIMAL", "DECIMAL (max 20)", 15, "15", "15", "15", 25, "25", "25", "25"));
    l.add(new Spec("MAX_SHORT", "SHORT (max 20)", 15, "15", "15", "15", 25, "25", "25", "25"));
    l.add(new Spec("MAX_BYTE", "BYTE (max 20)", 15, "15", "15", "15", 25, "25", "25", "25"));
    l.add(new Spec("MAX_FLOAT", "FLOAT (max 20)", 15.0, "15.0", "15.0", "15.0", 25.5, "25.5", "25.5", "25.5"));
    l.add(new Spec("MAX_STRLEN", "STRING (max 3)", "abc", "'abc'", "\"abc\"", "'abc'", "abcd", "'abcd'", "\"abcd\"", "'abcd'"));
    l.add(new Spec("MIN_STRLEN", "STRING (min 3)", "abc", "'abc'", "\"abc\"", "'abc'", "ab", "'ab'", "\"ab\"", "'ab'"));
    l.add(new Spec("MAX_LIST", "LIST (max 2)", new ArrayList<>(List.of(1, 2)), "[1,2]", "[1,2]", "[1,2]", new ArrayList<>(List.of(1, 2, 3)),
        "[1,2,3]", "[1,2,3]", "[1,2,3]"));
    l.add(new Spec("MAX_LISTOF", "LIST OF INTEGER (max 2)", new ArrayList<>(List.of(1, 2)), "[1,2]", "[1,2]", "[1,2]",
        new ArrayList<>(List.of(1, 2, 3)), "[1,2,3]", "[1,2,3]", "[1,2,3]"));
    l.add(new Spec("MAX_MAP", "MAP (max 1)", new LinkedHashMap<>(Map.of("a", 1)), "{\"a\":1}", "{\"a\":1}", "{a:1}",
        new LinkedHashMap<>(Map.of("a", 1, "b", 2)), "{\"a\":1,\"b\":2}", "{\"a\":1,\"b\":2}", "{a:1,b:2}"));
    l.add(new Spec("MIN_DATE", "DATE (min '2020-01-01')", "2021-05-05", "'2021-05-05'", "\"2021-05-05\"", "'2021-05-05'", "2019-12-31",
        "'2019-12-31'", "\"2019-12-31\"", "'2019-12-31'"));
    l.add(new Spec("MAX_DATETIME", "DATETIME (max '2020-01-01 00:00:00')", "2019-05-05 10:00:00", "'2019-05-05 10:00:00'",
        "\"2019-05-05 10:00:00\"", "'2019-05-05 10:00:00'", "2021-01-01 00:00:00", "'2021-01-01 00:00:00'", "\"2021-01-01 00:00:00\"",
        "'2021-01-01 00:00:00'"));
    l.add(new Spec("MAX_DTMICROS", "DATETIME_MICROS (max '2020-01-01 00:00:00')", "2019-05-05 10:00:00", "'2019-05-05 10:00:00'",
        "\"2019-05-05 10:00:00\"", "'2019-05-05 10:00:00'", "2021-01-01 00:00:00", "'2021-01-01 00:00:00'", "\"2021-01-01 00:00:00\"",
        "'2021-01-01 00:00:00'"));
    l.add(new Spec("REGEXP", "STRING (regexp '[a-z]+')", "abc", "'abc'", "\"abc\"", "'abc'", "ABC", "'ABC'", "\"ABC\"", "'ABC'"));
    l.add(new Spec("MAX_BINARY", "BINARY (max 2)", new byte[] { 1, 2 }, null, null, null, new byte[] { 1, 2, 3 }, null, null, null));
    l.add(new Spec("LINKOF", "LINK OF Target", null, null, null, null, null, null, null, null)); // values filled at runtime
    l.add(new Spec("EMBOF", "EMBEDDED OF Emb", new LinkedHashMap<>(Map.of("@type", "Emb", "x", 1)), "{\"@type\":\"Emb\",\"x\":1}",
        "{\"@type\":\"Emb\",\"x\":1}", "{`@type`:'Emb', x:1}", new LinkedHashMap<>(Map.of("@type", "Other", "x", 1)),
        "{\"@type\":\"Other\",\"x\":1}", "{\"@type\":\"Other\",\"x\":1}", "{`@type`:'Other', x:1}"));
    l.add(new Spec("LISTOF_EMB", "LIST OF Emb", null, null, null, null,
        new ArrayList<>(List.of(new LinkedHashMap<>(Map.of("@type", "Other", "x", 1)))), "[{\"@type\":\"Other\",\"x\":1}]",
        "[{\"@type\":\"Other\",\"x\":1}]", "[{`@type`:'Other', x:1}]"));
    l.add(new Spec("DEFAULT", "STRING (default 'dflt')", null, null, null, null, null, null, null, null));
    l.add(new Spec("DEFAULT_EXPR", "LONG (default 40 + 2)", null, null, null, null, null, null, null, null));
    l.add(new Spec("DEFAULT_MAND", "STRING (mandatory true, default 'dflt')", null, null, null, null, null, null, null, null));
    return l;
  }

  static RID target, other;

  public static void main(String[] a) throws Exception {
    final String filter = a.length > 1 ? a[1] : null;
    final DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists())
      f.open().drop();
    db = f.create();
    System.out.println("# ArcadeDB " + com.arcadedb.Constants.getRawVersion() + " (" + com.arcadedb.Constants.getBuildNumber() + "), Java "
        + System.getProperty("java.version"));
    db.command("sql", "CREATE DOCUMENT TYPE Emb");
    db.command("sql", "CREATE DOCUMENT TYPE Other");
    db.command("sql", "CREATE VERTEX TYPE Target");
    db.command("sql", "CREATE VERTEX TYPE Node");
    db.command("sql", "CREATE PROPERTY Node.k STRING");
    db.command("sql", "CREATE INDEX ON Node (k) UNIQUE");
    db.transaction(() -> {
      target = db.newVertex("Target").save().getIdentity();
      other = db.newVertex("Node").set("k", "other").save().getIdentity();
    });
    for (Spec s : specs()) {
      if (filter != null && !s.name.matches(filter))
        continue;
      for (String kind : new String[] { "D", "V", "E" }) {
        final String name = kind + "_" + s.name;
        db.command("sql", "CREATE " + (kind.equals("D") ? "DOCUMENT" : kind.equals("V") ? "VERTEX" : "EDGE") + " TYPE " + name);
        if (!kind.equals("E")) {
          db.command("sql", "CREATE PROPERTY " + name + ".k STRING");
          db.command("sql", "CREATE INDEX ON " + name + " (k) UNIQUE");
        } else
          db.command("sql", "CREATE PROPERTY " + name + ".k STRING");
        db.command("sql", "CREATE PROPERTY " + name + ".p " + s.ddl);
      }
    }
    for (Spec s0 : specs()) {
      if (filter != null && !s0.name.matches(filter))
        continue;
      Spec s = s0;
      if (s.name.equals("LINKOF"))
        s = new Spec("LINKOF", s.ddl, target, target.toString(), "\"" + target + "\"", null, other, other.toString(), "\"" + other + "\"",
            null);
      run(s);
    }
    db.close();
    System.exit(0);
  }

  interface W {
    RID write() throws Exception;
  }

  static void row(String spec, String kase, String path, W w) {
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
    System.out.println("C\t" + spec + "\t" + kase + "\t" + path + "\t" + outcome);
  }

  static String readBack(RID rid) {
    if (rid == null)
      return "NORID";
    try {
      final Document d = db.lookupByRID(rid, true).asDocument(true);
      if (!d.has("p"))
        return "OK ABSENT";
      return "OK " + fmt(d.get("p"));
    } catch (Throwable e) {
      return "READERR " + err(e);
    }
  }

  static String err(Throwable e) {
    final StringBuilder sb = new StringBuilder();
    Throwable c = e;
    int depth = 0;
    while (c != null && depth < 2) {
      if (depth > 0)
        sb.append(" <- ");
      String m = String.valueOf(c.getMessage()).replace('\n', ' ').replace('\t', ' ');
      if (m.length() > 140)
        m = m.substring(0, 140) + "...";
      sb.append(c.getClass().getSimpleName()).append(": ").append(m);
      c = c.getCause() == c ? null : c.getCause();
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
    }
    rs.close();
    return rid;
  }

  static String key() {
    return "k" + (++seq);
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

  static String kOf(RID r) {
    return db.lookupByRID(r, true).asDocument().getString("k");
  }

  static RID findByK(String type, String k) {
    return ridOf(db.query("sql", "SELECT FROM " + type + " WHERE k = ?", k));
  }

  static Edge firstOut(RID from, String type) {
    final Iterator<Edge> it = db.lookupByRID(from, true).asVertex().getEdges(Vertex.DIRECTION.OUT, type).iterator();
    return it.hasNext() ? it.next() : null;
  }

  /** Pre-existing records holding the valid value (or nothing when the spec has none). */
  static RID seedDoc(Spec s, String k) {
    final RID[] r = new RID[1];
    db.transaction(() -> {
      final MutableDocument d = db.newDocument("D_" + s.name).set("k", k);
      if (s.okJ != null)
        d.set("p", cp(s.okJ));
      r[0] = d.save().getIdentity();
    });
    return r[0];
  }

  static RID seedVertex(Spec s, String k) {
    final RID[] r = new RID[1];
    db.transaction(() -> {
      final MutableVertex d = db.newVertex("V_" + s.name).set("k", k);
      if (s.okJ != null)
        d.set("p", cp(s.okJ));
      r[0] = d.save().getIdentity();
    });
    return r[0];
  }

  static RID seedEdge(Spec s, RID[] n, String k) {
    final RID[] r = new RID[1];
    db.transaction(() -> {
      final MutableEdge e = s.okJ != null ?
          db.lookupByRID(n[0], true).asVertex().newEdge("E_" + s.name, n[1], "k", k, "p", cp(s.okJ)) :
          db.lookupByRID(n[0], true).asVertex().newEdge("E_" + s.name, n[1], "k", k);
      r[0] = e.getIdentity();
    });
    return r[0];
  }

  static void run(Spec s) {
    final String D = "D_" + s.name, V = "V_" + s.name, E = "E_" + s.name;
    final boolean hasBad = s.badJ != null || s.badS != null;
    final boolean presence = s.name.startsWith("MANDATORY") || s.name.startsWith("MANDNN") || s.name.startsWith("DEFAULT");

    // ---------- CREATE WITH A VIOLATING VALUE ----------
    if (hasBad && !s.name.equals("READONLY")) {
      final String c = "create.bad";
      row(s.name, c, "api.doc.set", () -> {
        db.begin();
        return db.newDocument(D).set("k", key()).set("p", cp(s.badJ)).save().getIdentity();
      });
      row(s.name, c, "api.vtx.set", () -> {
        db.begin();
        return db.newVertex(V).set("k", key()).set("p", cp(s.badJ)).save().getIdentity();
      });
      row(s.name, c, "api.edge.newEdge", () -> {
        final RID[] n = nodePair();
        db.begin();
        return db.lookupByRID(n[0], true).asVertex().newEdge(E, n[1], "p", cp(s.badJ)).getIdentity();
      });
      row(s.name, c, "api.doc.fromMap", () -> {
        db.begin();
        return db.newDocument(D).fromMap(m("k", key(), "p", cp(s.badJ))).save().getIdentity();
      });
      if (s.badJs != null)
        row(s.name, c, "api.doc.fromJSON", () -> {
          db.begin();
          return db.newDocument(D).fromJSON(new JSONObject("{\"k\":\"" + key() + "\",\"p\":" + s.badJs + "}")).save().getIdentity();
        });
      row(s.name, c, "api.batch.vertex", () -> {
        final MutableVertex[] mv = new MutableVertex[1];
        try (GraphBatch b = db.batch().build()) {
          db.begin();
          mv[0] = b.createVertex(V, "k", key(), "p", cp(s.badJ));
          db.commit();
        }
        return mv[0].getIdentity();
      });
      row(s.name, c, "api.batch.edge", () -> {
        final RID[] n = nodePair();
        try (GraphBatch b = db.batch().build()) {
          b.newEdge(n[0], E, n[1], "p", cp(s.badJ));
        }
        final Edge e = firstOut(n[0], E);
        return e == null ? null : e.getIdentity();
      });
      if (s.badS != null) {
        row(s.name, c, "sql.insert.set.lit", () -> {
          db.begin();
          return ridOf(db.command("sql", "INSERT INTO " + D + " SET k = ?, p = " + s.badS, key()));
        });
        row(s.name, c, "sql.upsert.lit", () -> {
          final String k = key();
          db.begin();
          db.command("sql", "UPDATE " + D + " SET k = ?, p = " + s.badS + " UPSERT WHERE k = ?", k, k).close();
          db.commit();
          return findByK(D, k);
        });
        row(s.name, c, "sql.create.vertex.lit", () -> {
          db.begin();
          return ridOf(db.command("sql", "CREATE VERTEX " + V + " SET k = ?, p = " + s.badS, key()));
        });
        row(s.name, c, "sql.create.edge.lit", () -> {
          final RID[] n = nodePair();
          db.begin();
          return ridOf(db.command("sql", "CREATE EDGE " + E + " FROM " + n[0] + " TO " + n[1] + " SET p = " + s.badS));
        });
      }
      row(s.name, c, "sql.insert.set.param", () -> {
        db.begin();
        return ridOf(db.command("sql", "INSERT INTO " + D + " SET k = :k, p = :v", m("k", key(), "v", cp(s.badJ))));
      });
      row(s.name, c, "sql.insert.content.param", () -> {
        db.begin();
        return ridOf(db.command("sql", "INSERT INTO " + D + " CONTENT :c", m("c", m("k", key(), "p", cp(s.badJ)))));
      });
      if (s.badJs != null)
        row(s.name, c, "sql.insert.content.json", () -> {
          db.begin();
          return ridOf(db.command("sql", "INSERT INTO " + D + " CONTENT {\"k\":\"" + key() + "\",\"p\":" + s.badJs + "}"));
        });
      if (s.badC != null) {
        row(s.name, c, "cy.create.lit", () -> {
          db.begin();
          return ridOf(db.command("opencypher", "CREATE (n:" + V + " {k: $k, p: " + s.badC + "}) RETURN n", m("k", key())));
        });
        row(s.name, c, "cy.merge.lit", () -> {
          db.begin();
          return ridOf(db.command("opencypher", "MERGE (n:" + V + " {k: $k, p: " + s.badC + "}) RETURN n", m("k", key())));
        });
        row(s.name, c, "cy.create.rel.lit", () -> {
          final RID[] n = nodePair();
          db.begin();
          return ridOf(db.command("opencypher",
              "MATCH (a:Node), (b:Node) WHERE a.k = $a AND b.k = $b CREATE (a)-[r:" + E + " {p: " + s.badC + "}]->(b) RETURN r",
              m("a", kOf(n[0]), "b", kOf(n[1]))));
        });
      }
      row(s.name, c, "cy.create.param", () -> {
        db.begin();
        return ridOf(db.command("opencypher", "CREATE (n:" + V + " {k: $k, p: $v}) RETURN n", m("k", key(), "v", cp(s.badJ))));
      });
      row(s.name, c, "cy.create.mapparam", () -> {
        db.begin();
        return ridOf(db.command("opencypher", "CREATE (n:" + V + " $props) RETURN n", m("props", m("k", key(), "p", cp(s.badJ)))));
      });
      row(s.name, c, "cy.create.rel.param", () -> {
        final RID[] n = nodePair();
        db.begin();
        return ridOf(db.command("opencypher",
            "MATCH (a:Node), (b:Node) WHERE a.k = $a AND b.k = $b CREATE (a)-[r:" + E + " {p: $v}]->(b) RETURN r",
            m("a", kOf(n[0]), "b", kOf(n[1]), "v", cp(s.badJ))));
      });
    }

    // ---------- CREATE WITHOUT THE PROPERTY ----------
    if (presence) {
      final String c = "create.omit";
      row(s.name, c, "api.doc.set", () -> {
        db.begin();
        return db.newDocument(D).set("k", key()).save().getIdentity();
      });
      row(s.name, c, "api.vtx.set", () -> {
        db.begin();
        return db.newVertex(V).set("k", key()).save().getIdentity();
      });
      row(s.name, c, "api.edge.newEdge", () -> {
        final RID[] n = nodePair();
        db.begin();
        return db.lookupByRID(n[0], true).asVertex().newEdge(E, n[1], "k", key()).getIdentity();
      });
      row(s.name, c, "api.edge.newEdge.noprops", () -> {
        final RID[] n = nodePair();
        db.begin();
        return db.lookupByRID(n[0], true).asVertex().newEdge(E, n[1]).getIdentity();
      });
      row(s.name, c, "api.doc.fromMap", () -> {
        db.begin();
        return db.newDocument(D).fromMap(m("k", key())).save().getIdentity();
      });
      row(s.name, c, "api.batch.vertex", () -> {
        final MutableVertex[] mv = new MutableVertex[1];
        try (GraphBatch b = db.batch().build()) {
          db.begin();
          mv[0] = b.createVertex(V, "k", key());
          db.commit();
        }
        return mv[0].getIdentity();
      });
      row(s.name, c, "api.batch.edge", () -> {
        final RID[] n = nodePair();
        try (GraphBatch b = db.batch().build()) {
          b.newEdge(n[0], E, n[1], "k", key());
        }
        final Edge e = firstOut(n[0], E);
        return e == null ? null : e.getIdentity();
      });
      row(s.name, c, "api.batch.edge.noprops", () -> {
        final RID[] n = nodePair();
        try (GraphBatch b = db.batch().build()) {
          b.newEdge(n[0], E, n[1]);
        }
        final Edge e = firstOut(n[0], E);
        return e == null ? null : e.getIdentity();
      });
      row(s.name, c, "sql.insert.set", () -> {
        db.begin();
        return ridOf(db.command("sql", "INSERT INTO " + D + " SET k = ?", key()));
      });
      row(s.name, c, "sql.insert.content.json", () -> {
        db.begin();
        return ridOf(db.command("sql", "INSERT INTO " + D + " CONTENT {\"k\":\"" + key() + "\"}"));
      });
      row(s.name, c, "sql.upsert", () -> {
        final String k = key();
        db.begin();
        db.command("sql", "UPDATE " + D + " SET k = ? UPSERT WHERE k = ?", k, k).close();
        db.commit();
        return findByK(D, k);
      });
      row(s.name, c, "sql.create.vertex", () -> {
        db.begin();
        return ridOf(db.command("sql", "CREATE VERTEX " + V + " SET k = ?", key()));
      });
      row(s.name, c, "sql.create.edge", () -> {
        final RID[] n = nodePair();
        db.begin();
        return ridOf(db.command("sql", "CREATE EDGE " + E + " FROM " + n[0] + " TO " + n[1]));
      });
      row(s.name, c, "cy.create", () -> {
        db.begin();
        return ridOf(db.command("opencypher", "CREATE (n:" + V + " {k: $k}) RETURN n", m("k", key())));
      });
      row(s.name, c, "cy.merge", () -> {
        db.begin();
        return ridOf(db.command("opencypher", "MERGE (n:" + V + " {k: $k}) RETURN n", m("k", key())));
      });
      row(s.name, c, "cy.create.rel", () -> {
        final RID[] n = nodePair();
        db.begin();
        return ridOf(db.command("opencypher",
            "MATCH (a:Node), (b:Node) WHERE a.k = $a AND b.k = $b CREATE (a)-[r:" + E + "]->(b) RETURN r", m("a", kOf(n[0]), "b", kOf(n[1]))));
      });
    }

    // ---------- UPDATE AN EXISTING RECORD TO A VIOLATING VALUE ----------
    if (hasBad && s.okJ != null) {
      final String c = "update.bad";
      row(s.name, c, "api.doc.modify", () -> {
        final RID rid = seedDoc(s, key());
        db.begin();
        db.lookupByRID(rid, true).asDocument(true).modify().set("p", cp(s.badJ)).save();
        return rid;
      });
      row(s.name, c, "api.edge.modify", () -> {
        final RID rid = seedEdge(s, nodePair(), key());
        db.begin();
        db.lookupByRID(rid, true).asEdge(true).modify().set("p", cp(s.badJ)).save();
        return rid;
      });
      if (s.badS != null)
        row(s.name, c, "sql.update.set.lit", () -> {
          final RID rid = seedDoc(s, key());
          db.begin();
          db.command("sql", "UPDATE " + rid + " SET p = " + s.badS).close();
          return rid;
        });
      row(s.name, c, "sql.update.set.param", () -> {
        final RID rid = seedDoc(s, key());
        db.begin();
        db.command("sql", "UPDATE " + rid + " SET p = :v", m("v", cp(s.badJ))).close();
        return rid;
      });
      if (s.badJs != null) {
        row(s.name, c, "sql.update.merge.json", () -> {
          final RID rid = seedDoc(s, key());
          db.begin();
          db.command("sql", "UPDATE " + rid + " MERGE {\"p\":" + s.badJs + "}").close();
          return rid;
        });
        row(s.name, c, "sql.update.content.json", () -> {
          final String k = key();
          final RID rid = seedDoc(s, k);
          db.begin();
          db.command("sql", "UPDATE " + rid + " CONTENT {\"k\":\"" + k + "\",\"p\":" + s.badJs + "}").close();
          return rid;
        });
      }
      row(s.name, c, "sql.update.content.param", () -> {
        final String k = key();
        final RID rid = seedDoc(s, k);
        db.begin();
        db.command("sql", "UPDATE " + rid + " CONTENT :c", m("c", m("k", k, "p", cp(s.badJ)))).close();
        return rid;
      });
      row(s.name, c, "sql.update.merge.param", () -> {
        final RID rid = seedDoc(s, key());
        db.begin();
        db.command("sql", "UPDATE " + rid + " MERGE :c", m("c", m("p", cp(s.badJ)))).close();
        return rid;
      });
      row(s.name, c, "sql.upsert.existing.param", () -> {
        final String k = key();
        final RID rid = seedDoc(s, k);
        db.begin();
        db.command("sql", "UPDATE " + D + " SET p = :v UPSERT WHERE k = :k", m("k", k, "v", cp(s.badJ))).close();
        return rid;
      });
      if (s.badS != null)
        row(s.name, c, "sql.update.edge.lit", () -> {
          final RID rid = seedEdge(s, nodePair(), key());
          db.begin();
          db.command("sql", "UPDATE " + rid + " SET p = " + s.badS).close();
          return rid;
        });
      if (s.badC != null) {
        row(s.name, c, "cy.set.lit", () -> {
          final String k = key();
          final RID rid = seedVertex(s, k);
          db.begin();
          db.command("opencypher", "MATCH (n:" + V + " {k: $k}) SET n.p = " + s.badC, m("k", k)).close();
          return rid;
        });
        row(s.name, c, "cy.setplus.lit", () -> {
          final String k = key();
          final RID rid = seedVertex(s, k);
          db.begin();
          db.command("opencypher", "MATCH (n:" + V + " {k: $k}) SET n += {p: " + s.badC + "}", m("k", k)).close();
          return rid;
        });
        row(s.name, c, "cy.seteq.lit", () -> {
          final String k = key();
          final RID rid = seedVertex(s, k);
          db.begin();
          db.command("opencypher", "MATCH (n:" + V + " {k: $k}) SET n = {k: $k, p: " + s.badC + "}", m("k", k)).close();
          return rid;
        });
        row(s.name, c, "cy.merge.onmatch.lit", () -> {
          final String k = key();
          final RID rid = seedVertex(s, k);
          db.begin();
          db.command("opencypher", "MERGE (n:" + V + " {k: $k}) ON MATCH SET n.p = " + s.badC, m("k", k)).close();
          return rid;
        });
        row(s.name, c, "cy.set.rel.lit", () -> {
          final String k = key();
          final RID rid = seedEdge(s, nodePair(), k);
          db.begin();
          db.command("opencypher", "MATCH ()-[r:" + E + "]->() WHERE r.k = $k SET r.p = " + s.badC, m("k", k)).close();
          return rid;
        });
      }
      row(s.name, c, "cy.set.param", () -> {
        final String k = key();
        final RID rid = seedVertex(s, k);
        db.begin();
        db.command("opencypher", "MATCH (n:" + V + " {k: $k}) SET n.p = $v", m("k", k, "v", cp(s.badJ))).close();
        return rid;
      });
      row(s.name, c, "cy.setplus.param", () -> {
        final String k = key();
        final RID rid = seedVertex(s, k);
        db.begin();
        db.command("opencypher", "MATCH (n:" + V + " {k: $k}) SET n += $m", m("k", k, "m", m("p", cp(s.badJ)))).close();
        return rid;
      });
      row(s.name, c, "cy.seteq.param", () -> {
        final String k = key();
        final RID rid = seedVertex(s, k);
        db.begin();
        db.command("opencypher", "MATCH (n:" + V + " {k: $k}) SET n = $m", m("k", k, "m", m("k", k, "p", cp(s.badJ)))).close();
        return rid;
      });
      row(s.name, c, "cy.set.rel.param", () -> {
        final String k = key();
        final RID rid = seedEdge(s, nodePair(), k);
        db.begin();
        db.command("opencypher", "MATCH ()-[r:" + E + "]->() WHERE r.k = $k SET r.p = $v", m("k", k, "v", cp(s.badJ))).close();
        return rid;
      });
    }

    // ---------- UPDATE THAT REMOVES THE PROPERTY (or sets it null) ----------
    if (s.okJ != null && (presence || s.name.equals("NOTNULL") || s.name.equals("READONLY"))) {
      final String c = "update.remove";
      row(s.name, c, "api.doc.remove", () -> {
        final RID rid = seedDoc(s, key());
        db.begin();
        final MutableDocument d = db.lookupByRID(rid, true).asDocument(true).modify();
        d.remove("p");
        d.save();
        return rid;
      });
      row(s.name, c, "api.doc.setnull", () -> {
        final RID rid = seedDoc(s, key());
        db.begin();
        db.lookupByRID(rid, true).asDocument(true).modify().set("p", null).save();
        return rid;
      });
      row(s.name, c, "sql.update.remove", () -> {
        final RID rid = seedDoc(s, key());
        db.begin();
        db.command("sql", "UPDATE " + rid + " REMOVE p").close();
        return rid;
      });
      row(s.name, c, "sql.update.set.null", () -> {
        final RID rid = seedDoc(s, key());
        db.begin();
        db.command("sql", "UPDATE " + rid + " SET p = null").close();
        return rid;
      });
      row(s.name, c, "sql.update.merge.null", () -> {
        final RID rid = seedDoc(s, key());
        db.begin();
        db.command("sql", "UPDATE " + rid + " MERGE {\"p\": null}").close();
        return rid;
      });
      row(s.name, c, "sql.update.content.without", () -> {
        final String k = key();
        final RID rid = seedDoc(s, k);
        db.begin();
        db.command("sql", "UPDATE " + rid + " CONTENT {\"k\":\"" + k + "\"}").close();
        return rid;
      });
      row(s.name, c, "sql.update.edge.remove", () -> {
        final RID rid = seedEdge(s, nodePair(), key());
        db.begin();
        db.command("sql", "UPDATE " + rid + " REMOVE p").close();
        return rid;
      });
      row(s.name, c, "cy.remove", () -> {
        final String k = key();
        final RID rid = seedVertex(s, k);
        db.begin();
        db.command("opencypher", "MATCH (n:" + V + " {k: $k}) REMOVE n.p", m("k", k)).close();
        return rid;
      });
      row(s.name, c, "cy.set.null", () -> {
        final String k = key();
        final RID rid = seedVertex(s, k);
        db.begin();
        db.command("opencypher", "MATCH (n:" + V + " {k: $k}) SET n.p = null", m("k", k)).close();
        return rid;
      });
      row(s.name, c, "cy.setplus.null", () -> {
        final String k = key();
        final RID rid = seedVertex(s, k);
        db.begin();
        db.command("opencypher", "MATCH (n:" + V + " {k: $k}) SET n += {p: null}", m("k", k)).close();
        return rid;
      });
      row(s.name, c, "cy.seteq.without", () -> {
        final String k = key();
        final RID rid = seedVertex(s, k);
        db.begin();
        db.command("opencypher", "MATCH (n:" + V + " {k: $k}) SET n = {k: $k}", m("k", k)).close();
        return rid;
      });
      row(s.name, c, "cy.rel.remove", () -> {
        final String k = key();
        final RID rid = seedEdge(s, nodePair(), k);
        db.begin();
        db.command("opencypher", "MATCH ()-[r:" + E + "]->() WHERE r.k = $k REMOVE r.p", m("k", k)).close();
        return rid;
      });
    }
  }
}
