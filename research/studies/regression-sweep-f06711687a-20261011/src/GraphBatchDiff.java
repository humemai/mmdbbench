import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.database.RID;
import com.arcadedb.graph.Edge;
import com.arcadedb.graph.GraphBatch;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.graph.Vertex;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;

import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Random;
import java.util.Set;

/**
 * A deterministic differential for the GraphBatch and edge-list changes of PR #9270: the same random graph (6,000 vertices, 40,000 edges with self loops and parallel
 * edges, an edge property w = (src + dst) % 7) is built three ways, through the Database API (Vertex.newEdge), through GraphBatch with edge properties, and through a
 * light-edge GraphBatch without properties; then 15% of the vertices are deleted and the first edge towards the smallest neighbour of 10% of the others is deleted,
 * the same ones in every mode. After each phase the whole adjacency (out and in neighbours by vertex id, the out edge weights) is reduced to a digest and the digests
 * of the modes are compared, and CHECK DATABASE is run.
 *
 *   java GraphBatchDiff <empty directory>
 *
 * Prints one DIGEST line per mode and phase and an AGREE line per phase. Run the same file on two builds: both should print AGREE true everywhere.
 */
public class GraphBatchDiff {
  static final int N = 6000, M = 40000;

  public static void main(final String[] args) throws Exception {
    System.out.println("engine " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    final Random r = new Random(7);
    final int[][] edges = new int[M][];
    for (int i = 0; i < M; i++) {
      final int s = r.nextInt(N), d = i % 97 == 0 ? s : i % 89 == 0 && i > 0 ? edges[i - 1][1] : r.nextInt(N);
      edges[i] = new int[] { s, d, (s + d) % 7 };
    }
    final Set<Integer> victims = new HashSet<>();
    while (victims.size() < N * 15 / 100)
      victims.add(r.nextInt(N));
    final Set<Integer> edgeCuts = new HashSet<>();
    while (edgeCuts.size() < N / 10)
      edgeCuts.add(r.nextInt(N));
    final String[] modes = { "api", "batch", "batchlight" };
    final String[][] digests = new String[modes.length][4];
    for (int m = 0; m < modes.length; m++) {
      final DatabaseFactory f = new DatabaseFactory(args[0] + "/" + modes[m]);
      if (f.exists())
        f.open().drop();
      final Database db = f.create();
      db.command("sql", "CREATE VERTEX TYPE V");
      db.command("sql", "CREATE PROPERTY V.id INTEGER");
      db.command("sql", "CREATE INDEX ON V (id) UNIQUE");
      db.command("sql", "CREATE EDGE TYPE E");
      db.command("sql", "CREATE PROPERTY E.w INTEGER");
      build(db, modes[m], edges);
      final String[] d1 = digest(db), c1 = check(db);
      digests[m][0] = d1[0];
      digests[m][1] = d1[1];
      System.out.println("DIGEST " + modes[m] + " built   withW=" + d1[0] + " noW=" + d1[1] + " vertices=" + d1[2] + " edges=" + d1[3] + " check=" + c1[0]);
      mutate(db, victims, edgeCuts);
      final String[] d2 = digest(db), c2 = check(db);
      digests[m][2] = d2[0];
      digests[m][3] = d2[1];
      System.out.println("DIGEST " + modes[m] + " mutated withW=" + d2[0] + " noW=" + d2[1] + " vertices=" + d2[2] + " edges=" + d2[3] + " check=" + c2[0]);
      db.close();
    }
    for (int phase = 0; phase < 2; phase++) {
      final int w = phase * 2, nw = phase * 2 + 1;
      System.out.println("AGREE " + (phase == 0 ? "built" : "mutated") + " api==batch (withW) " + digests[0][w].equals(digests[1][w]) + ", api==batchlight (noW) "
          + digests[0][nw].equals(digests[2][nw]) + ", api==batch (noW) " + digests[0][nw].equals(digests[1][nw]));
    }
  }

  static void build(final Database db, final String mode, final int[][] edges) {
    if (mode.equals("api")) {
      final RID[] rids = new RID[N];
      db.transaction(() -> {
        for (int i = 0; i < N; i++)
          rids[i] = db.newVertex("V").set("id", i).save().getIdentity();
      });
      for (int from = 0; from < M; from += 2000) {
        final int s = from;
        db.transaction(() -> {
          for (int i = s; i < Math.min(M, s + 2000); i++)
            rids[edges[i][0]].asVertex().newEdge("E", rids[edges[i][1]], "w", edges[i][2]).save();
        });
      }
      return;
    }
    final boolean light = mode.equals("batchlight");
    try (GraphBatch batch = (light ? db.batch().withLightEdges(true) : db.batch()).withBatchSize(5000).build()) {
      final Object[][] props = new Object[N][];
      for (int i = 0; i < N; i++)
        props[i] = new Object[] { "id", i };
      final RID[] rids = batch.createVertices("V", props);
      for (int i = 0; i < M; i++) {
        if (light)
          batch.newEdge(rids[edges[i][0]], "E", rids[edges[i][1]]);
        else
          batch.newEdge(rids[edges[i][0]], "E", rids[edges[i][1]], "w", edges[i][2]);
      }
    }
  }

  static void mutate(final Database db, final Set<Integer> victims, final Set<Integer> edgeCuts) {
    db.transaction(() -> {
      for (int id = 0; id < N; id++)
        if (victims.contains(id)) {
          final Vertex v = db.lookupByKey("V", "id", id).next().asVertex();
          v.delete();
        }
    });
    db.transaction(() -> {
      for (final int id : edgeCuts) {
        if (victims.contains(id))
          continue;
        final Vertex v = db.lookupByKey("V", "id", id).next().asVertex();
        Edge best = null;
        int bestId = Integer.MAX_VALUE;
        for (final Edge e : v.getEdges(Vertex.DIRECTION.OUT, "E")) {
          final int to = db.lookupByRID(e.getIn(), true).asVertex().getInteger("id");
          if (to < bestId) {
            bestId = to;
            best = e;
          }
        }
        if (best != null)
          best.delete();
      }
    });
  }

  /** {digest with the edge weights, digest without, vertex count, edge count} */
  static String[] digest(final Database db) {
    try {
      final List<String> lines = new ArrayList<>(), noW = new ArrayList<>();
      final List<Integer> ids = new ArrayList<>();
      try (ResultSet rs = db.query("sql", "SELECT id FROM V ORDER BY id")) {
        while (rs.hasNext())
          ids.add(rs.next().<Integer>getProperty("id"));
      }
      for (final int id : ids) {
        final Vertex v = db.lookupByKey("V", "id", id).next().asVertex();
        final List<Integer> outN = new ArrayList<>(), inN = new ArrayList<>(), outW = new ArrayList<>();
        for (final Edge e : v.getEdges(Vertex.DIRECTION.OUT, "E")) {
          outN.add(db.lookupByRID(e.getIn(), true).asVertex().getInteger("id"));
          final Object w = e.has("w") ? e.get("w") : null;
          outW.add(w == null ? -1 : ((Number) w).intValue());
        }
        for (final Vertex n : v.getVertices(Vertex.DIRECTION.IN, "E"))
          inN.add(n.getInteger("id"));
        Collections.sort(outN);
        Collections.sort(inN);
        Collections.sort(outW);
        final String a = id + "|O" + outN + "|I" + inN, b = a + "|W" + outW;
        // the out degree and the in degree by the cheap path must agree with the lists
        final long od = v.countEdges(Vertex.DIRECTION.OUT, "E"), idg = v.countEdges(Vertex.DIRECTION.IN, "E");
        noW.add(a + "|c" + od + "/" + idg);
        lines.add(b + "|c" + od + "/" + idg);
      }
      long edgeCount;
      try (ResultSet rs = db.query("sql", "SELECT count(*) AS c FROM E")) {
        edgeCount = ((Number) rs.next().getProperty("c")).longValue();
      }
      return new String[] { sha(lines), sha(noW), String.valueOf(ids.size()), String.valueOf(edgeCount) };
    } catch (final Exception e) {
      return new String[] { "EXC " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).split("\n")[0], "-", "-", "-" };
    }
  }

  static String sha(final List<String> lines) throws Exception {
    final MessageDigest md = MessageDigest.getInstance("SHA-256");
    for (final String l : lines)
      md.update((l + "\n").getBytes(java.nio.charset.StandardCharsets.UTF_8));
    final StringBuilder sb = new StringBuilder();
    for (final byte b : md.digest())
      sb.append(String.format("%02x", b));
    return sb.substring(0, 16);
  }

  static String[] check(final Database db) {
    final StringBuilder sb = new StringBuilder();
    try (ResultSet rs = db.command("sql", "CHECK DATABASE")) {
      while (rs.hasNext()) {
        final Result r = rs.next();
        for (final String p : r.getPropertyNames())
          if (p.toLowerCase().contains("error") || p.toLowerCase().contains("warning") || p.equals("totalActiveRecords") || p.equals("totalAllocatedRecords"))
            sb.append(p).append('=').append((Object) r.getProperty(p)).append(' ');
      }
    } catch (final Exception e) {
      sb.append("EXC ").append(e.getClass().getSimpleName());
    }
    return new String[] { sb.toString().trim() };
  }
}
