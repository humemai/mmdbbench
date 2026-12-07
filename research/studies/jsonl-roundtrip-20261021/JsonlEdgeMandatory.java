// REMOVE WHEN: the JSONL round-trip issue drafted from this folder is filed or dropped.
// java JsonlEdgeMandatory.java DIR: an edge type E (or a vertex type V, as the control) with one constrained property w (none, MANDATORY, MANDATORY NOTNULL,
// READONLY, DEFAULT); every record is created with w set. EXPORT DATABASE (jsonl), IMPORT DATABASE into a fresh database, read back.
import com.arcadedb.database.*;
import com.arcadedb.graph.*;
import com.arcadedb.integration.exporter.Exporter;
import com.arcadedb.integration.importer.Importer;
import com.arcadedb.schema.*;
import java.util.*;

public class JsonlEdgeMandatory {
  static Database fresh(String p) { DatabaseFactory f = new DatabaseFactory(p); if (f.exists()) f.open().drop(); return f.create(); }
  static String root(Throwable t) { while (t.getCause() != null) t = t.getCause(); return t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).replace('\n', ' '); }

  public static void main(String[] a) throws Exception {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion());
    for (String kind : new String[] {"E", "V"})
      for (String constraint : new String[] {"none", "MANDATORY", "MANDATORY NOTNULL", "READONLY", "DEFAULT"}) {
        Database src = fresh(a[0] + "/src");
        VertexType v = src.getSchema().createVertexType("V");
        EdgeType e = src.getSchema().createEdgeType("E");
        Property p = (kind.equals("E") ? e : v).createProperty("w", Type.STRING);
        if (constraint.startsWith("MANDATORY")) p.setMandatory(true);
        if (constraint.endsWith("NOTNULL")) p.setNotNull(true);
        if (constraint.equals("READONLY")) p.setReadonly(true);
        if (constraint.equals("DEFAULT")) p.setDefaultValue("\"d\"");
        String out;
        Database dst = null;
        try {
          src.transaction(() -> {
            MutableVertex v1 = src.newVertex("V");
            if (kind.equals("V")) v1.set("w", "x");
            v1.save();
            MutableVertex v2 = src.newVertex("V");
            if (kind.equals("V")) v2.set("w", "x");
            v2.save();
            if (kind.equals("E")) v1.newEdge("E", v2, "w", "x");
            else v1.newEdge("E", v2);
          });
          new Exporter(src, a[0] + "/x.jsonl").setFormat("jsonl").setOverwrite(true).exportDatabase();
          dst = fresh(a[0] + "/dst");
          new Importer(dst, "file://" + a[0] + "/x.jsonl").setAllowLocalUrls(true).load();
          Document d = dst.iterateType(kind, false).next().asDocument();
          out = "imported; w reads " + d.get("w");
        } catch (Throwable t) { out = "IMPORT ABORTS: " + root(t); }
        System.out.println("RESULT " + kind + " property w " + constraint + " | " + out);
        src.drop();
        if (dst != null) dst.drop();
      }
    System.exit(0);
  }
}
