import com.arcadedb.*;
import com.arcadedb.database.*;
import com.arcadedb.database.Record;
import com.arcadedb.database.async.*;
import com.arcadedb.graph.*;
import com.arcadedb.schema.*;
import com.arcadedb.query.sql.executor.*;
import java.util.*;

// java-embeddeddoc.adoc: three of the four examples copied from the page, one method each (the fourth is in the next file); javac output is the result.
public class EmbeddedDocExamples {
  // java-embeddeddoc.adoc, code block starting at line 26
  void example1(Database db, Database database) throws Exception {
    db.transaction( (tx) -> {
      // CREATE THE SCHEMA (NEED ONLY ONCE BEFORE CREATING RECORDS)
      DocumentType employee = db.getSchema().createDocumentType("Employee");
      DocumentType company = db.getSchema().createDocumentType("Company");

      // CREATE DOCUMENTS
      MutableDocument jay = db.newDocument("Employee", "firstName", "Jay", "lastName", "Miner");

      EmbeddedDocument commodore = jay.newEmbeddedDocument("Company", "worksAt").set("compamyName", "Commodore", "since", 2010);

      // MAKE THE MAIN DOCUMENT PERSISTENT
      jay.save();
    });
  }

  // java-embeddeddoc.adoc, code block starting at line 65
  void example2(Database db, Database database) throws Exception {
    db.transaction( (tx) -> {
      // CREATE THE SCHEMA (NEED ONLY ONCE BEFORE CREATING RECORDS)
      VertexType employee = db.getSchema().createVertexType("Employee");
      VertexType company = db.getSchema().createVertexType("Company");
      EdgeType worksAt = db.getSchema().createEdgeType("WorksAt");

      // CREATE THE GRAPH
      MutableVertex jay = db.newVertex("Employee").set("firstName", "Jay", "lastName", "Miner").save();
      MutableVertex commodore = db.newVertex("Company").set("name", "Commodore").save();
      jay.newEdge("WorksAt", commodore, "since", 2010);
    });
  }

  // java-embeddeddoc.adoc, code block starting at line 107
  void example4(Database db, Database database) throws Exception {
    db.transaction( (tx) -> {
      ResultSet result = db.query( "SQL", "select from Employee where firstName = ? and lastName = ?", "Jay", "Miner" );
      Vertex jay = result.next();

      EmbeddedDocument residenceAddress = (EmbeddedDocument) jay.get("residenceAddress");
      System.out.println( "Jay's lives in " + residenceAddress.getString("city") );
    });
  }
}
