// REMOVE WHEN: candidates filed or dropped. PR 10121: GraphImporter edge pass vouches a vertex's first out/in edge so the batch skips reading the vertex. Probes what the PR test skips: several edge types over two vertex types, self loops, edge properties, unresolved endpoints, duplicate rows, deduplicated vertices, one edge type fed by two sources.
import com.arcadedb.database.Database;
import com.arcadedb.database.DatabaseFactory;
import com.arcadedb.graph.Vertex;
import com.arcadedb.integration.importer.graph.GraphImporter;
import java.util.*;

public class P10121_GraphImporterHints {
  static Database db; static int bad = 0;
  static void line(String name, Object actual, Object expected) {
    boolean ok = Objects.equals(String.valueOf(actual), String.valueOf(expected)); if (!ok) bad++;
    System.out.println("CASE " + name + " | actual=" + actual + " | expected=" + expected + (ok ? "" : " | BAD"));
  }
  static final int NA = 300, NB = 200, M = 4000;
  /** edges of one source: from/to ids, with some unresolved ids (>= n) and duplicated rows; counts only the resolvable ones into out/in */
  static GraphImporter.RecordSource edges(long seed, int fromN, int toN, int[] out, int[] in, boolean withProps, double unresolved, double dup) {
    return visitor -> {
      Random rnd = new Random(seed); Map<String, String> row = new HashMap<>(); GraphImporter.RecordReader reader = row::get;
      for (int i = 0; i < M; i++) {
        boolean badFrom = rnd.nextDouble() < unresolved, badTo = rnd.nextDouble() < unresolved;
        int from = badFrom ? fromN + rnd.nextInt(50) : rnd.nextInt(fromN), to = badTo ? toN + rnd.nextInt(50) : rnd.nextInt(toN);
        int copies = rnd.nextDouble() < dup ? 2 : 1;
        for (int c = 0; c < copies; c++) {
          if (!badFrom && !badTo) { out[from]++; in[to]++; }
          row.put("from", String.valueOf(from)); row.put("to", String.valueOf(to)); if (withProps) row.put("w", String.valueOf(i));
          visitor.visit(reader);
        }
      }
    };
  }
  static GraphImporter.RecordSource vertices(int n, boolean duplicates) {
    return visitor -> { Map<String, String> row = new HashMap<>(); GraphImporter.RecordReader reader = row::get;
      for (int i = 0; i < n; i++) for (int c = 0; c < (duplicates ? 2 : 1); c++) { row.put("id", String.valueOf(i)); visitor.visit(reader); } };
  }
  static void verify(String label, String vtype, String edgeType, int[] outExp, int[] inExp) {
    int mism = 0, n = 0; String example = "";
    try (var rs = db.query("sql", "SELECT FROM " + vtype)) {
      while (rs.hasNext()) { Vertex v = rs.next().getVertex().get(); int id = (int) v.getLong("id").longValue(); n++;
        long o = v.countEdges(Vertex.DIRECTION.OUT, edgeType), i = v.countEdges(Vertex.DIRECTION.IN, edgeType);
        if (o != outExp[id] || i != inExp[id]) { if (mism++ == 0) example = vtype + " id " + id + " out " + o + "/" + outExp[id] + " in " + i + "/" + inExp[id]; } }
    }
    line(label + ": " + edgeType + " degrees on " + vtype + " (" + n + " vertices) " + example, mism + " vertices differ", "0 vertices differ");
  }
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    db = f.create();
    System.out.println("engine " + com.arcadedb.Constants.getVersion() + " java " + System.getProperty("java.version"));
    db.transaction(() -> {
      db.getSchema().createVertexType("A").createProperty("id", com.arcadedb.schema.Type.LONG);
      db.getSchema().createVertexType("B").createProperty("id", com.arcadedb.schema.Type.LONG);
      for (String e : new String[] {"E1", "E2", "E3", "E4", "E5"}) db.getSchema().createEdgeType(e);
      db.getSchema().getType("E4").createProperty("w", com.arcadedb.schema.Type.INTEGER);
    });
    int[][] e1 = {new int[NA], new int[NB]}, e2 = {new int[NB], new int[NA]}, e3 = {new int[NA], new int[NA]}, e4 = {new int[NA], new int[NB]}, e5 = {new int[NB], new int[NB]};
    try (GraphImporter imp = GraphImporter.builder(db)
        .vertex("A", vertices(NA, false), v -> { v.id("id"); v.longProperty("id", "id"); })
        .vertex("B", vertices(NB, false), v -> { v.id("id"); v.longProperty("id", "id"); })
        .edgeSource("E1", edges(1, NA, NB, e1[0], e1[1], false, 0, 0), e -> { e.from("from", "A"); e.to("to", "B"); })
        .edgeSource("E2", edges(2, NB, NA, e2[0], e2[1], false, 0, 0), e -> { e.from("from", "B"); e.to("to", "A"); })
        .edgeSource("E3", edges(3, NA, NA, e3[0], e3[1], false, 0, 0), e -> { e.from("from", "A"); e.to("to", "A"); })
        .edgeSource("E4", edges(4, NA, NB, e4[0], e4[1], true, 0, 0), e -> { e.from("from", "A"); e.to("to", "B"); e.intProperty("w", "w"); })
        .edgeSource("E5", edges(5, NB, NB, e5[0], e5[1], false, 0.1, 0.1), e -> { e.from("from", "B"); e.to("to", "B"); })
        .build()) { imp.run(); System.out.println("INFO edges created " + imp.getEdgeCount() + " unresolved " + imp.getUnresolvedEdgeCount() + " vertexHeadReads " + imp.getVertexHeadReads()); }
    verify("5 sources", "A", "E1", e1[0], new int[NA]); verify("5 sources", "B", "E1", new int[NB], e1[1]);
    verify("5 sources", "B", "E2", e2[0], new int[NB]); verify("5 sources", "A", "E2", new int[NA], e2[1]);
    verify("5 sources (self loops)", "A", "E3", e3[0], e3[1]);
    verify("5 sources (edge properties)", "A", "E4", e4[0], new int[NA]); verify("5 sources (edge properties)", "B", "E4", new int[NB], e4[1]);
    verify("5 sources (10% unresolved, 10% duplicate rows)", "B", "E5", e5[0], e5[1]);
    // all-edges total
    long total = 0; for (var arr : new int[][][] {e1, e2, e3, e4, e5}) for (int x : arr[0]) total += x;
    line("total edges stored vs generated", db.countType("E1", true) + db.countType("E2", true) + db.countType("E3", true) + db.countType("E4", true) + db.countType("E5", true), total);
    db.close();

    // second run: deduplicated vertices, one edge type fed by two sources
    f = new DatabaseFactory(a[0] + "2"); if (f.exists()) f.open().drop(); db = f.create();
    db.transaction(() -> { db.getSchema().createVertexType("A").createProperty("id", com.arcadedb.schema.Type.LONG); db.getSchema().createEdgeType("E1"); });
    int[] o1 = new int[NA], i1 = new int[NA];
    try (GraphImporter imp = GraphImporter.builder(db)
        .vertex("A", vertices(NA, true), v -> { v.id("id"); v.longProperty("id", "id"); v.deduplicate(true); })
        .edgeSource("E1", edges(11, NA, NA, o1, i1, false, 0, 0), e -> { e.from("from", "A"); e.to("to", "A"); })
        .edgeSource("E1", edges(12, NA, NA, o1, i1, false, 0, 0), e -> { e.from("from", "A"); e.to("to", "A"); })
        .build()) { imp.run(); System.out.println("INFO run2 vertices " + imp.getVertexCount() + " edges " + imp.getEdgeCount() + " vertexHeadReads " + imp.getVertexHeadReads()); }
    line("dedup run: vertex count", db.countType("A", true), NA);
    verify("dedup, E1 fed by two sources", "A", "E1", o1, i1);
    System.out.println("SUMMARY bad=" + bad);
    db.close();
  }
}
