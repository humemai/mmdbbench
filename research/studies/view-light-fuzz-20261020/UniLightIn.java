// REMOVE WHEN: see GavLightFuzz.java. Minimal repro of the fuzz's first candidate: the incoming side of an edge created in the open
// transaction. Matrix: edge {api-light: newLightEdge on a plain type, declared: a LIGHTWEIGHT type and a Cypher CREATE, record} x type
// {UNIDIRECTIONAL, bidirectional} x endpoints {committed before, created in the tx}; per cell, inside the transaction and after commit,
// the incoming-side answers of several query forms (1 expected from each, except SQL in()/inE() on a unidirectional type, documented 0).
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

public class UniLightIn {
  static final String[][] Q = {
    {"cy-anon-in", "opencypher", "MATCH ()<-[r:L]-() RETURN count(r) AS c"},
    {"cy-anon-out", "opencypher", "MATCH ()-[r:L]->() RETURN count(r) AS c"},
    {"cy-typed-in", "opencypher", "MATCH (b:Q)<-[r:L]-(a:P) RETURN count(*) AS c"},
    {"cy-rows-in", "opencypher", "MATCH (b)<-[:L]-(a) RETURN count(*) AS c"},
    {"cy-deg-in", "opencypher", "MATCH (b:Q) RETURN sum(size([(b)<-[:L]-() | 1])) AS c"},
    {"cy-qtyped-in", "opencypher", "MATCH (b:Q)<-[:L]-(a) RETURN count(*) AS c"},
    {"cy-countsub", "opencypher", "MATCH (b:Q) WHERE COUNT { (b)<-[:L]-() } > 0 RETURN count(b) AS c"},
    {"cy-node.degree.in", "opencypher", "MATCH (b:Q) RETURN sum(node.degree.in(b, 'L')) AS c"},
    {"cy-algo.degree", "opencypher", "CALL algo.degree(['L'], 'IN') YIELD node, inDegree RETURN sum(inDegree) AS c"},
    {"sql-in", "sql", "SELECT sum(in('L').size()) AS c FROM Q"},
    {"sql-inE", "sql", "SELECT sum(inE('L').size()) AS c FROM Q"},
    {"sql-match-in", "sql", "SELECT count(*) AS c FROM (MATCH {type: Q, as: b}<-L-{as: a} RETURN a, b)"},
  };
  public static void main(String[] args) {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    for (boolean uni : new boolean[]{true, false}) for (String kind : new String[]{"api-light", "declared", "record"}) for (boolean fresh : new boolean[]{false, true}) {
      final boolean light = !kind.equals("record");
      final DatabaseFactory f = new DatabaseFactory(args[0] + "/" + uni + kind + fresh); if (f.exists()) f.open().drop(); final Database db = f.create();
      db.command("sql", "CREATE VERTEX TYPE P"); db.command("sql", "CREATE VERTEX TYPE Q"); db.command("sql", "CREATE EDGE TYPE L" + (uni ? " UNIDIRECTIONAL" : "") + (kind.equals("declared") ? " LIGHTWEIGHT" : ""));
      RID[] ab = new RID[2];
      if (!fresh) db.transaction(() -> { ab[0] = db.newVertex("P").save().getIdentity(); ab[1] = db.newVertex("Q").save().getIdentity(); });
      db.begin();
      if (fresh) { ab[0] = db.newVertex("P").save().getIdentity(); ab[1] = db.newVertex("Q").save().getIdentity(); }
      Vertex a = ab[0].asVertex(), b = ab[1].asVertex();
      if (kind.equals("api-light")) a.newLightEdge("L", b); else if (kind.equals("declared")) db.command("opencypher", "MATCH (a:P), (b:Q) CREATE (a)-[:L]->(b)").close(); else a.newEdge("L", b).save();
      String in = answers(db); db.commit(); String after = answers(db);
      System.out.printf("RESULT %-15s %-9s endpoints=%-9s | in tx: %s | after commit: %s%n", uni ? "UNIDIRECTIONAL" : "bidirectional", kind, fresh ? "in-tx" : "committed", in, after);
      db.drop();
    }
    System.out.println("RESULT DONE");
  }
  static String answers(Database db) {
    StringBuilder sb = new StringBuilder();
    for (String[] q : Q) { String v; try (ResultSet rs = db.query(q[1], q[2])) { Object o = rs.hasNext() ? rs.next().getProperty("c") : null; v = String.valueOf(o); } catch (Throwable e) { v = "EXC:" + e.getClass().getSimpleName(); }
      sb.append(q[0]).append('=').append(v).append(' '); }
    return sb.toString().trim();
  }
}
