// REMOVE WHEN: the newEdges wrong-answer probe (2026-10-19) is reported upstream or dropped (by 2026-11-30)
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.graph.GraphEngine.CreateEdgeOperation;
import java.util.*;

/** args: dbpath. Batches with a deleted destination / unknown type / unknown RID: expect refusal, nothing written. */
public class BadInput {
  public static void main(String[] a) {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    Database db = f.create();
    db.getSchema().createVertexType("V");
    db.getSchema().buildEdgeType().withName("Eb").withBidirectional(true).create();
    db.getSchema().buildEdgeType().withName("Eu").withBidirectional(false).create();
    db.getSchema().buildEdgeType().withName("El").withBidirectional(true).withLightweight(true).create();
    RID[] r = new RID[6];
    db.begin();
    for (int i = 0; i < 6; i++) r[i] = db.newVertex("V").set("id", i).save().getIdentity();
    db.commit();
    db.begin(); db.deleteRecord(r[5].asVertex()); db.commit();
    RID unknown = new RID(r[0].getBucketId(), 999999);
    String[][] cases = { { "deleted-dest", "5" }, { "unknown-rid", "U" }, { "unknown-type", "T" } };
    for (String[] t : new String[][] { { "Eb" }, { "Eu" }, { "El" }, { "mix" } })
      for (String[] c : cases) {
        String res;
        db.begin();
        try {
          List<CreateEdgeOperation> ops = new ArrayList<>();
          for (int i = 1; i <= 4; i++) {
            String tn = t[0].equals("mix") ? new String[] { "Eb", "Eu", "El", "Eb" }[i - 1] : t[0];
            Identifiable dst = r[i];
            if (i == 3 && c[1].equals("5")) dst = r[5];
            if (i == 3 && c[1].equals("U")) dst = unknown;
            if (i == 3 && c[1].equals("T")) tn = "Nope";
            ops.add(new CreateEdgeOperation(tn, dst, null));
          }
          ((DatabaseInternal) db).getGraphEngine().newEdges((VertexInternal) r[0].asVertex(), ops, true);
          db.commit();
          res = "ACCEPTED";
        } catch (Exception e) {
          res = "refused:" + e.getClass().getSimpleName();
          try { db.rollback(); } catch (Exception ig) {}
        }
        db.begin();
        long out = r[0].asVertex().countEdges(Vertex.DIRECTION.OUT, (String) null);
        long in = 0;
        for (int i = 1; i <= 4; i++) in += r[i].asVertex().countEdges(Vertex.DIRECTION.IN, (String) null);
        db.rollback();
        System.out.println("RESULT " + t[0] + " " + c[0] + " " + res + " outAfter=" + out + " inAfter=" + in + (res.startsWith("refused") && out + in > 0 ? " PARTIAL-WRITE" : ""));
        if (res.equals("ACCEPTED")) { db.begin(); try { for (Edge e : r[0].asVertex().getEdges(Vertex.DIRECTION.OUT)) e.delete(); db.commit(); } catch (Exception ex) { db.rollback(); } }
      }
    db.close(); f.close();
  }
}
