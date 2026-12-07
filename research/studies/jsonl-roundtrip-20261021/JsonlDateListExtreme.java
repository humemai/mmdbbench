// REMOVE WHEN: the JSONL round-trip issue drafted from this folder is filed or dropped.
// java JsonlDateListExtreme.java DIR: one DATE in a scalar property, in a LIST OF DATE and in a MAP OF DATE, from year 2020 out to LocalDate.MAX / MIN;
// EXPORT DATABASE (jsonl) then IMPORT DATABASE, and what the date reads back as.
import com.arcadedb.database.*;
import com.arcadedb.integration.exporter.Exporter;
import com.arcadedb.integration.importer.Importer;
import com.arcadedb.schema.*;
import java.time.LocalDate;
import java.util.*;

public class JsonlDateListExtreme {
  static Database fresh(String p) { DatabaseFactory f = new DatabaseFactory(p); if (f.exists()) f.open().drop(); return f.create(); }
  static String root(Throwable t) { while (t.getCause() != null) t = t.getCause(); return t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()).replace('\n', ' '); }

  public static void main(String[] a) throws Exception {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion());
    LocalDate[] days = {LocalDate.of(2020, 1, 2), LocalDate.of(9999, 12, 31), LocalDate.of(100000, 1, 1), LocalDate.of(292278994, 8, 17), LocalDate.of(292278994, 8, 18),
        LocalDate.of(-292275055, 5, 17), LocalDate.of(-292275055, 5, 16), LocalDate.MAX, LocalDate.MIN};
    for (LocalDate day : days)
      for (String decl : new String[] {"DATE", "LIST OF DATE", "MAP OF DATE"}) {
        Database src = fresh(a[0] + "/src");
        DocumentType t = src.getSchema().createDocumentType("D");
        if (decl.equals("DATE")) t.createProperty("p", Type.DATE); else t.createProperty("p", decl.startsWith("LIST") ? Type.LIST : Type.MAP, "DATE");
        src.transaction(() -> src.newDocument("D").set("p", decl.equals("DATE") ? day : decl.startsWith("LIST") ? new ArrayList<>(List.of(day)) : new LinkedHashMap<>(Map.of("k", day))).save());
        String out;
        Database dst = null;
        try {
          new Exporter(src, a[0] + "/x.jsonl").setFormat("jsonl").setOverwrite(true).exportDatabase();
          dst = fresh(a[0] + "/dst");
          new Importer(dst, "file://" + a[0] + "/x.jsonl").setAllowLocalUrls(true).load();
          out = "round trip reads " + dst.iterateType("D", false).next().asDocument().get("p");
        } catch (Throwable x) { out = "EXPORT/IMPORT ABORTS: " + root(x); }
        System.out.println("RESULT " + decl + " " + day + " | " + out);
        src.drop();
        if (dst != null) dst.drop();
      }
    System.exit(0);
  }
}
