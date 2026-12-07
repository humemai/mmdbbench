import com.arcadedb.GlobalConfiguration;
import com.arcadedb.database.*;
import com.arcadedb.index.*;
import com.arcadedb.schema.*;

// java-schema.adoc and performance-tuning.adoc: "If not specified, the number of available cores is used" / "The default number of buckets per type equals the CPU core count".
public class DefaultBuckets {
  public static void main(String[] a) throws Exception {
    DatabaseFactory f = new DatabaseFactory(a[0]);
    if (f.exists()) f.open().drop();
    Database db = f.create();
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    System.out.println("availableProcessors = " + Runtime.getRuntime().availableProcessors() + ", arcadedb.typeDefaultBuckets = " + GlobalConfiguration.TYPE_DEFAULT_BUCKETS.getValueAsInteger());
    DocumentType doc = db.getSchema().createDocumentType("D");
    VertexType v = db.getSchema().createVertexType("V1");
    EdgeType e = db.getSchema().createEdgeType("E1");
    System.out.println("createDocumentType(\"D\") buckets: " + doc.getBuckets(false).size());
    System.out.println("createVertexType(\"V1\") buckets: " + v.getBuckets(false).size());
    System.out.println("createEdgeType(\"E1\") buckets: " + e.getBuckets(false).size());
    System.out.println("createDocumentType(\"D3\", 3) buckets: " + db.getSchema().createDocumentType("D3", 3).getBuckets(false).size());
    db.command("sql", "CREATE DOCUMENT TYPE S1");
    System.out.println("CREATE DOCUMENT TYPE S1 buckets: " + db.getSchema().getType("S1").getBuckets(false).size());
    db.close();
  }
}
