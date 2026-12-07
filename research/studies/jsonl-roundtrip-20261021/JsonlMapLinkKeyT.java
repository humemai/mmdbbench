// REMOVE WHEN: the JSONL round-trip issue drafted from this folder is filed or dropped.
// java JsonlMapLinkKeyT.java DIR: a document type Holder with a MAP property whose value is a link to a vertex of type Target; the map key is "t" or "k".
// Vertices are exported before documents, so the link is a backward reference and the importer knows the new RID when it reads the line.
import com.arcadedb.database.*;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.integration.exporter.Exporter;
import com.arcadedb.integration.importer.Importer;
import com.arcadedb.schema.*;
import java.util.*;

public class JsonlMapLinkKeyT {
  static Database fresh(String p) { DatabaseFactory f = new DatabaseFactory(p); if (f.exists()) f.open().drop(); return f.create(); }
  static String root(Throwable t) { while (t.getCause() != null) t = t.getCause(); return t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).replace('\n', ' '); }

  public static void main(String[] a) throws Exception {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion());
    for (String decl : new String[] {"MAP OF LINK", "MAP OF Target", "MAP"})
      for (String key : new String[] {"k", "t"}) {
        Database src = fresh(a[0] + "/src");
        VertexType target = src.getSchema().createVertexType("Target");
        target.createProperty("id", Type.LONG);
        DocumentType h = src.getSchema().createDocumentType("Holder");
        if (decl.equals("MAP")) h.createProperty("p", Type.MAP); else h.createProperty("p", Type.MAP, decl.substring(7));
        src.transaction(() -> {
          src.newVertex("Target").set("id", 5L).save();
          MutableVertex t = src.newVertex("Target").set("id", 7L);
          t.save();
          src.newDocument("Holder").set("p", new LinkedHashMap<>(Map.of(key, t.getIdentity()))).save();
        });
        String out;
        Database dst = null;
        try {
          new Exporter(src, a[0] + "/x.jsonl").setFormat("jsonl").setOverwrite(true).exportDatabase();
          dst = fresh(a[0] + "/dst");
          new Importer(dst, "file://" + a[0] + "/x.jsonl").setAllowLocalUrls(true).load();
          Object v = dst.iterateType("Holder", false).next().asDocument().get("p");
          Object link = ((Map<?, ?>) v).get(key);
          String at;
          try { Document r = dst.lookupByRID(((Identifiable) link).getIdentity(), false).asDocument(); at = r.getTypeName() + " id=" + r.get("id"); }
          catch (Throwable x) { at = "no record"; }
          out = "imported; the link " + link + " reads " + at;
        } catch (Throwable t) { out = "IMPORT ABORTS: " + root(t); }
        System.out.println("RESULT " + decl + " key '" + key + "' | " + out);
        src.drop();
        if (dst != null) dst.drop();
      }
    System.exit(0);
  }
}
