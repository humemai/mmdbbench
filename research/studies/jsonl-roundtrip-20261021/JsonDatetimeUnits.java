// REMOVE WHEN: the JSONL round-trip hunt of 2026-10-21 is read (json arm of RoundTrip.java: Document.toJSON then fromJSON, no files).
// java JsonDatetimeUnits.java DIR: one value per DATETIME precision, record.toJSON(...) text -> new record.fromJSON(...), read back.
import com.arcadedb.database.*;
import com.arcadedb.schema.*;
import com.arcadedb.serializer.json.JSONObject;
import java.time.LocalDateTime;

public class JsonDatetimeUnits {
  public static void main(String[] a) {
    System.out.println("RESULT engine " + com.arcadedb.Constants.getVersion());
    DatabaseFactory f = new DatabaseFactory(a[0] + "/j"); if (f.exists()) f.open().drop();
    Database db = f.create();
    LocalDateTime v = LocalDateTime.of(2020, 1, 2, 3, 4, 5);
    for (Type t : new Type[] {Type.DATETIME, Type.DATETIME_SECOND, Type.DATETIME_MICROS, Type.DATETIME_NANOS}) {
      DocumentType d = db.getSchema().createDocumentType("D" + t.name());
      d.createProperty("p", t);
      db.transaction(() -> {
        MutableDocument src = db.newDocument(d.getName()).set("p", v);
        src.save();
        String json = src.toJSON().toString();
        MutableDocument back = db.newDocument(d.getName());
        back.fromJSON(new JSONObject(json));
        System.out.println("RESULT " + t + " " + v + " | toJSON " + json.replaceAll("\"@[^,}]*,?", "") + " | fromJSON reads " + back.get("p"));
      });
    }
    db.drop();
    System.exit(0);
  }
}
