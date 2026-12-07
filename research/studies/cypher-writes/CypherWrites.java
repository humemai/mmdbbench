import com.arcadedb.database.*;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;
import com.arcadedb.index.IndexCursor;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

/**
 * The same graph load through each write path an embedded user has, one transaction per batch of B rows:
 *   api            db.newVertex(...).save() / a.newEdge("E", b), endpoints by lookupByKey
 *   sql            INSERT INTO V SET id = ?, name = ? per row; CREATE EDGE E FROM (SELECT ...) TO (SELECT ...) per row
 *   cypher-row     CREATE (:V {id: $id, name: $name}) per row; MATCH (a:V {id: $s}), (b:V {id: $d}) CREATE (a)-[:E]->(b)
 *   cypher-unwind  UNWIND $rows AS r CREATE (:V {id: r.id, name: r.name}), one statement per batch;
 *                  UNWIND $rows AS r MATCH (a:V {id: r.s}), (b:V {id: r.d}) CREATE (a)-[:E]->(b)
 *   cypher-merge   UNWIND $rows AS r MERGE (v:V {id: r.id}) SET v.name = r.name, run twice: new keys, then the
 *                  same keys again (every row matches); edges as cypher-unwind
 *   api-upsert     lookupByKey, then newVertex(...).save() or modify().set(...).save(); run twice as cypher-merge
 *   sql-upsert     UPDATE V SET id = ?, name = ? UPSERT WHERE id = ? per row; run twice as cypher-merge
 *   api-grow       newVertex("V").set("id", i).save(), then modify().set("name", ...).save() in the same transaction:
 *                  the record is written small and grown before commit (what MERGE ... SET does to a new node)
 *   cypher-create-set  UNWIND $rows AS r CREATE (v:V {id: r.id}) SET v.name = r.name (the same, in Cypher)
 *   cypher-merge-oncreate  UNWIND $rows AS r MERGE (v:V {id: r.id}) ON CREATE SET v.name = r.name ON MATCH SET v.name = r.name
 *   cypher-merge-setmap    UNWIND $rows AS r MERGE (v:V {id: r.id}) SET v += {name: r.name}   (a map SET, which #8748 does not fold)
 *   cypher-create-setmap   UNWIND $rows AS r CREATE (v:V {id: r.id}) SET v += {name: r.name}
 *   cypher-merge-props     UNWIND $rows AS r MERGE (v:V {id: r.id, name: r.name}) (a control: one write per new node, but
 *                          it matches on both properties, which is not the same statement)
 * V has a UNIQUE index on id. N vertices, N edges (random endpoints). Each path runs in a fresh database; the counts
 * are checked after each phase.
 *
 *   java CypherWrites <dbDir> <n> <batch> [modes]
 */
public class CypherWrites {
  public static void main(String[] args) {
    final String dir = args[0];
    final int n = Integer.parseInt(args[1]);
    final int batch = Integer.parseInt(args[2]);
    final String[] modes = args.length > 3 ? args[3].split(",") : new String[] { "api", "sql", "cypher-row", "cypher-unwind", "cypher-merge" };
    System.out.println("\nRESULT engine " + com.arcadedb.Constants.getRawVersion() + " " + com.arcadedb.Constants.getBuildNumber()
        + ", java " + System.getProperty("java.version") + ", n=" + n + ", batch=" + batch + ", cpus " + Runtime.getRuntime().availableProcessors());
    final Random rnd = new Random(5);
    final int[][] edges = new int[n][2];
    for (int i = 0; i < n; i++) {
      edges[i][0] = rnd.nextInt(n);
      edges[i][1] = rnd.nextInt(n);
    }
    for (String mode : modes) {
      final DatabaseFactory f = new DatabaseFactory(dir + "/" + mode);
      if (f.exists())
        f.open().drop();
      final Database db = f.create();
      db.command("sql", "CREATE VERTEX TYPE V");
      db.command("sql", "CREATE PROPERTY V.id LONG");
      db.command("sql", "CREATE PROPERTY V.name STRING");
      db.command("sql", "CREATE INDEX ON V (id) UNIQUE");
      db.command("sql", "CREATE EDGE TYPE E");

      final long t0 = System.nanoTime();
      loadVertices(db, mode, n, batch);
      final double vs = (System.nanoTime() - t0) / 1e9;
      final long vcount = db.countType("V", false);
      final long bad1 = badNames(db);

      String second = "";
      if (mode.startsWith("cypher-merge") || mode.endsWith("-upsert")) {
        final long t1 = System.nanoTime();
        loadVertices(db, mode, n, batch);
        final double ms = (System.nanoTime() - t1) / 1e9;
        second = String.format(", merge again (all match) %.2f s = %,.0f rows/s, count %d, names wrong %d", ms, n / ms, db.countType("V", false),
            badNames(db));
      }

      final long t2 = System.nanoTime();
      loadEdges(db, mode, edges, batch);
      final double es = (System.nanoTime() - t2) / 1e9;
      final long ecount = db.countType("E", false);
      final String ok = (vcount == n && ecount == n ? "counts ok" : "WRONG COUNTS V=" + vcount + " E=" + ecount)
          + (bad1 == 0 ? ", names ok" : ", NAMES WRONG " + bad1);
      System.out.printf("%nRESULT %-14s vertices %7.2f s = %,9.0f rows/s | edges %7.2f s = %,9.0f rows/s | %s%s%n", mode, vs, n / vs, es, n / es, ok,
          second);
      db.drop();
    }
  }

  /** Vertices whose name is not "n" + id: the value every path is asked to store. Not timed. */
  static long badNames(Database db) {
    long bad = 0;
    try (ResultSet rs = db.query("sql", "SELECT id, name FROM V")) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        if (!("n" + r.<Object>getProperty("id")).equals(r.getProperty("name")))
          bad++;
      }
    }
    return bad;
  }

  static void loadVertices(Database db, String mode, int n, int batch) {
    for (int start = 0; start < n; start += batch) {
      final int end = Math.min(n, start + batch);
      db.begin();
      switch (mode) {
      case "api" -> {
        for (int i = start; i < end; i++)
          db.newVertex("V").set("id", (long) i).set("name", "n" + i).save();
      }
      case "sql" -> {
        for (int i = start; i < end; i++)
          db.command("sql", "INSERT INTO V SET id = ?, name = ?", (long) i, "n" + i).close();
      }
      case "cypher-row" -> {
        for (int i = start; i < end; i++)
          db.command("opencypher", "CREATE (:V {id: $id, name: $name})", Map.of("id", (long) i, "name", "n" + i)).close();
      }
      case "cypher-unwind" -> db.command("opencypher", "UNWIND $rows AS r CREATE (:V {id: r.id, name: r.name})", Map.of("rows", rows(start, end)))
          .close();
      case "cypher-merge" -> db.command("opencypher", "UNWIND $rows AS r MERGE (v:V {id: r.id}) SET v.name = r.name", Map.of("rows", rows(start, end)))
          .close();
      case "api-grow" -> {
        for (int i = start; i < end; i++) {
          final MutableVertex v = db.newVertex("V").set("id", (long) i);
          v.save();
          v.set("name", "n" + i).save();
        }
      }
      case "cypher-create-set" -> db.command("opencypher", "UNWIND $rows AS r CREATE (v:V {id: r.id}) SET v.name = r.name", Map.of("rows", rows(start, end)))
          .close();
      case "cypher-merge-oncreate" -> db.command("opencypher",
          "UNWIND $rows AS r MERGE (v:V {id: r.id}) ON CREATE SET v.name = r.name ON MATCH SET v.name = r.name", Map.of("rows", rows(start, end))).close();
      case "cypher-merge-setmap" -> db.command("opencypher", "UNWIND $rows AS r MERGE (v:V {id: r.id}) SET v += {name: r.name}",
          Map.of("rows", rows(start, end))).close();
      case "cypher-create-setmap" -> db.command("opencypher", "UNWIND $rows AS r CREATE (v:V {id: r.id}) SET v += {name: r.name}",
          Map.of("rows", rows(start, end))).close();
      case "cypher-merge-props" -> db.command("opencypher", "UNWIND $rows AS r MERGE (v:V {id: r.id, name: r.name})", Map.of("rows", rows(start, end)))
          .close();
      case "api-upsert" -> {
        for (int i = start; i < end; i++) {
          final IndexCursor c = db.lookupByKey("V", "id", (long) i);
          if (c.hasNext())
            c.next().asVertex().modify().set("name", "n" + i).save();
          else
            db.newVertex("V").set("id", (long) i).set("name", "n" + i).save();
        }
      }
      case "sql-upsert" -> {
        for (int i = start; i < end; i++)
          db.command("sql", "UPDATE V SET id = ?, name = ? UPSERT WHERE id = ?", (long) i, "n" + i, (long) i).close();
      }
      default -> throw new IllegalArgumentException(mode);
      }
      db.commit();
    }
  }

  static List<Map<String, Object>> rows(int start, int end) {
    final List<Map<String, Object>> rows = new ArrayList<>(end - start);
    for (int i = start; i < end; i++)
      rows.add(Map.of("id", (long) i, "name", "n" + i));
    return rows;
  }

  static void loadEdges(Database db, String mode, int[][] edges, int batch) {
    for (int start = 0; start < edges.length; start += batch) {
      final int end = Math.min(edges.length, start + batch);
      db.begin();
      switch (mode) {
      case "api", "api-upsert", "api-grow" -> {
        for (int i = start; i < end; i++) {
          final IndexCursor a = db.lookupByKey("V", "id", (long) edges[i][0]);
          final IndexCursor b = db.lookupByKey("V", "id", (long) edges[i][1]);
          final Vertex va = a.next().asVertex();
          final Vertex vb = b.next().asVertex();
          va.newEdge("E", vb);
        }
      }
      case "sql" -> {
        for (int i = start; i < end; i++)
          db.command("sql", "CREATE EDGE E FROM (SELECT FROM V WHERE id = ?) TO (SELECT FROM V WHERE id = ?)", (long) edges[i][0],
              (long) edges[i][1]).close();
      }
      case "cypher-row", "sql-upsert" -> {
        for (int i = start; i < end; i++)
          db.command("opencypher", "MATCH (a:V {id: $s}), (b:V {id: $d}) CREATE (a)-[:E]->(b)",
              Map.of("s", (long) edges[i][0], "d", (long) edges[i][1])).close();
      }
      default -> {
        final List<Map<String, Object>> rows = new ArrayList<>(end - start);
        for (int i = start; i < end; i++)
          rows.add(Map.of("s", (long) edges[i][0], "d", (long) edges[i][1]));
        db.command("opencypher", "UNWIND $rows AS r MATCH (a:V {id: r.s}), (b:V {id: r.d}) CREATE (a)-[:E]->(b)", Map.of("rows", rows)).close();
      }
      }
      db.commit();
    }
  }
}
