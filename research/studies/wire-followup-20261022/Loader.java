// REMOVE WHEN: the wire-followup drafts are filed or dropped. Loader.java: builds database "big" (T with N rows of ~330 bytes, S 5 rows, V 5 vertices) for the restore-window probe.
import com.arcadedb.database.*; import com.arcadedb.schema.*; import java.util.*;
public class Loader { public static void main(String[] a) {
  String path = a[0]; int n = Integer.parseInt(a[1]); Random r = new Random(42);
  try (DatabaseFactory f = new DatabaseFactory(path); Database db = f.create()) {
    db.transaction(() -> { db.getSchema().createDocumentType("T"); db.getSchema().createDocumentType("S"); db.getSchema().createVertexType("V"); });
    db.transaction(() -> { for (int i = 0; i < 5; i++) { db.newDocument("S").set("i", i).save(); db.newVertex("V").set("i", i).save(); } });
    char[] h = "0123456789abcdef".toCharArray();
    for (int s = 0; s < n; s += 50000) { final int from = s;
      db.transaction(() -> { for (int i = from; i < Math.min(n, from + 50000); i++) { StringBuilder b = new StringBuilder(300); for (int k = 0; k < 300; k++) b.append(h[r.nextInt(16)]); db.newDocument("T").set("i", i).set("pad", b.toString()).save(); } });
    }
    System.out.println("loaded " + n);
  } } }
