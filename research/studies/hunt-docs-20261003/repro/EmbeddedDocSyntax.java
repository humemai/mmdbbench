import com.arcadedb.*;
import com.arcadedb.database.*;
import com.arcadedb.database.Record;
import com.arcadedb.database.async.*;
import com.arcadedb.graph.*;
import com.arcadedb.schema.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

// java-embeddeddoc.adoc: the third example copied from the page; javac output is the result.
public class EmbeddedDocSyntax {
  // java-embeddeddoc.adoc, code block starting at line 83
  void example3(Database db, Database database) throws Exception {
    db.transaction( (tx) -> {
      // CREATE THE SCHEMA (NEED ONLY ONCE BEFORE CREATING RECORDS)
      VertexType employee = db.getSchema().createVertexType("Employee");
      VertexType company = db.getSchema().createVertexType("Company");
      EdgeType worksAt = db.getSchema().createEdgeType("WorksAt");
      DocumentType address = db.getSchema().createDocumentType("Address");

      // CREATE THE GRAPH + EMBEDDED DOCUMENTS
      MutableVertex jay = db.newVertex("Employee").set("firstName", "Jay", "lastName", "Miner").save();
      jay.newEmbeddedDocument("Address", "residenceAddress").set("city", "San Francisco", "state": "CA", "country": "USA");

      MutableVertex commodore = db.newVertex("Company").set("name", "Commodore").save();
      commodore.newEmbeddedDocument("Address", "hqAddress").set("city", "Palo Alto", "state": "CA", "country": "USA");
      commodore.newEmbeddedDocument("Address", "ukAddress").set("city", "London", "state": "London", "country": "UK");

      jay.newEdge("WorksAt", commodore, "since", 2010);
    });
  }
}
