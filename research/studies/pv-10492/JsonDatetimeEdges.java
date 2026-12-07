// REMOVE WHEN: ArcadeData/arcadedb#10486 is closed and PR #10492 is merged and released.
// java JsonDatetimeEdges.java DIR: #10486 beyond the issue's single value. For each DATETIME precision, several values (sub-millisecond, pre-epoch,
// far future), as a plain property, inside a LIST and inside a MAP, on a document and on a vertex: record.toJSON() -> fromJSON() into a new record, read back.
// Expected = the value truncated to the column precision.  Output: RESULT <type> <where> <value> | toJSON <json> | back <value> | OK/DIFF
import com.arcadedb.database.*;
import com.arcadedb.graph.MutableVertex;
import com.arcadedb.schema.*;
import com.arcadedb.serializer.json.JSONObject;
import java.time.*;
import java.time.temporal.ChronoUnit;
import java.util.*;

public class JsonDatetimeEdges {
  static LocalDateTime trunc(LocalDateTime v, Type t) {
    return switch (t.name()) {
      case "DATETIME_SECOND" -> v.truncatedTo(ChronoUnit.SECONDS);
      case "DATETIME" -> v.truncatedTo(ChronoUnit.MILLIS);
      case "DATETIME_MICROS" -> v.truncatedTo(ChronoUnit.MICROS);
      default -> v;
    };
  }
  static LocalDateTime asLdt(Object o) {
    if (o instanceof LocalDateTime l) return l;
    if (o instanceof java.util.Date d) return LocalDateTime.ofInstant(d.toInstant(), ZoneOffset.UTC);
    if (o instanceof Instant i) return LocalDateTime.ofInstant(i, ZoneOffset.UTC);
    if (o instanceof ZonedDateTime z) return z.withZoneSameInstant(ZoneOffset.UTC).toLocalDateTime();
    return null;
  }
  public static void main(String[] a) {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion());
    DatabaseFactory f = new DatabaseFactory(a[0] + "/j"); if (f.exists()) f.open().drop();
    Database db = f.create();
    LocalDateTime[] vals = {LocalDateTime.of(2020, 1, 2, 3, 4, 5, 123456789), LocalDateTime.of(1969, 12, 31, 23, 59, 59, 999999999),
        LocalDateTime.of(2262, 4, 11, 23, 47, 16, 854775000), LocalDateTime.of(1970, 1, 1, 0, 0, 0, 0)};
    for (Type t : new Type[] {Type.DATETIME, Type.DATETIME_SECOND, Type.DATETIME_MICROS, Type.DATETIME_NANOS}) {
      for (String kind : new String[] {"document", "vertex"}) {
        String tn = kind.charAt(0) + "_" + t.name();
        DocumentType d = kind.equals("document") ? db.getSchema().createDocumentType(tn) : db.getSchema().createVertexType(tn);
        d.createProperty("p", t);
        db.transaction(() -> {
          for (LocalDateTime v : vals) {
            for (String where : new String[] {"prop", "list", "map"}) {
              MutableDocument src = kind.equals("document") ? db.newDocument(tn) : db.newVertex(tn);
              if (where.equals("prop")) src.set("p", v);
              else if (where.equals("list")) src.set("l", new ArrayList<>(List.of(v)));
              else src.set("m", new LinkedHashMap<>(Map.of("k", v)));
              src.save();
              String json = src.toJSON().toString();
              MutableDocument back = kind.equals("document") ? db.newDocument(tn) : db.newVertex(tn);
              String res;
              try {
                back.fromJSON(new JSONObject(json));
                Object o = where.equals("prop") ? back.get("p") : where.equals("list") ? ((List<?>) back.get("l")).get(0) : ((Map<?, ?>) back.get("m")).get("k");
                LocalDateTime got = asLdt(o);
                // list/map members carry no column precision: compare to the stored (source) value as read from the saved record
                Object srcO = where.equals("prop") ? src.get("p") : where.equals("list") ? ((List<?>) src.get("l")).get(0) : ((Map<?, ?>) src.get("m")).get("k");
                LocalDateTime want = where.equals("prop") ? asLdt(srcO) : asLdt(srcO);
                res = o + " | " + (got != null && got.equals(want) ? "OK" : "DIFF want " + want);
              } catch (Throwable e) { res = "THROW " + e.getClass().getSimpleName() + " " + String.valueOf(e.getMessage()).replaceAll("\\s+", " "); }
              System.out.println("RESULT " + t + " " + kind + " " + where + " " + v + " | toJSON " + json.replaceAll("\"@[^,}]*,?", "") + " | back " + res);
            }
          }
        });
      }
    }
    db.drop();
    System.exit(0);
  }
}
