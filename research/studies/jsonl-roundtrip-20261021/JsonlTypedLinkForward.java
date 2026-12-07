// REMOVE WHEN: the JSONL round-trip issue drafted from this folder is filed or dropped.
// java JsonlTypedLinkForward.java DIR: a VERTEX type Holder with one link property, pointing at a DOCUMENT type Target (created first, so Holder's
// buckets get the higher ids). EXPORT DATABASE (jsonl) writes every vertex before every document, so the link is a forward reference on import.
import com.arcadedb.database.*;
import com.arcadedb.integration.exporter.Exporter;
import com.arcadedb.integration.importer.Importer;
import com.arcadedb.schema.*;
import java.util.*;
import java.util.function.*;

public class JsonlTypedLinkForward {
  static Database fresh(String p) { DatabaseFactory f = new DatabaseFactory(p); if (f.exists()) f.open().drop(); return f.create(); }
  static String root(Throwable t) { while (t.getCause() != null) t = t.getCause(); return t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).replace('\n', ' '); }

  public static void main(String[] a) throws Exception {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion());
    Map<String, Function<RID, Object>> decls = new LinkedHashMap<>();
    decls.put("LINK", r -> r);
    decls.put("LINK OF Target", r -> r);
    decls.put("LIST OF LINK", r -> new ArrayList<>(List.of(r)));
    decls.put("LIST OF Target", r -> new ArrayList<>(List.of(r)));
    decls.put("MAP OF LINK", r -> new LinkedHashMap<>(Map.of("k", r)));
    decls.put("MAP OF Target", r -> new LinkedHashMap<>(Map.of("k", r)));
    for (Map.Entry<String, Function<RID, Object>> e : decls.entrySet()) {
      String decl = e.getKey();
      Database src = fresh(a[0] + "/src");
      src.getSchema().createDocumentType("Target").createProperty("id", Type.LONG);
      VertexType h = src.getSchema().createVertexType("Holder");
      if (decl.startsWith("LINK OF")) h.createProperty("p", Type.LINK, "Target");
      else if (decl.equals("LINK")) h.createProperty("p", Type.LINK);
      else if (decl.startsWith("LIST")) h.createProperty("p", Type.LIST, decl.substring(8));
      else h.createProperty("p", Type.MAP, decl.substring(7));
      src.transaction(() -> {
        MutableDocument t = src.newDocument("Target").set("id", 7L);
        t.save();
        src.newVertex("Holder").set("p", e.getValue().apply(t.getIdentity())).save();
      });
      String out;
      Database dst = null;
      try {
        new Exporter(src, a[0] + "/x.jsonl").setFormat("jsonl").setOverwrite(true).exportDatabase();
        dst = fresh(a[0] + "/dst");
        new Importer(dst, "file://" + a[0] + "/x.jsonl").setAllowLocalUrls(true).load();
        Object v = dst.iterateType("Holder", false).next().asDocument().get("p");
        RID target = v instanceof List<?> l ? ((Identifiable) l.get(0)).getIdentity() : v instanceof Map<?, ?> m ? ((Identifiable) m.get("k")).getIdentity() : ((Identifiable) v).getIdentity();
        Document td = dst.lookupByRID(target, false).asDocument();
        out = "imported; the link reads " + td.getTypeName() + " id=" + td.get("id");
      } catch (Throwable t) { out = "IMPORT ABORTS: " + root(t); }
      System.out.println("RESULT " + decl + " | " + out);
      src.drop();
      if (dst != null) dst.drop();
    }
    System.exit(0);
  }
}
