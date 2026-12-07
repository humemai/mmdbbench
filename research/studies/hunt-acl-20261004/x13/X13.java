public class X13 {
  public static void main(String[] a) throws Exception {
    try { m(a); } finally { System.out.flush(); Runtime.getRuntime().halt(0); }
  }
  static void m(String[] a) throws Exception {
    H.start(a[0], null);
    H.serverCmd("root", H.ROOTPW, "create database acl");
    H.rootCmd("acl", "sql", "CREATE DOCUMENT TYPE D"); H.rootCmd("acl", "sql", "INSERT INTO D SET v=1");
    // gSchema: may update the schema, may read; gEmpty: no database-level rights, may create D
    System.out.println("group gSchema: " + H.http("root", H.ROOTPW, "POST", "/api/v1/server/groups", "{\"database\":\"acl\",\"name\":\"gSchema\",\"access\":[\"updateSchema\"],\"types\":{\"*\":{\"access\":[\"readRecord\"]}}}")[0]);
    System.out.println("group gEmpty: " + H.http("root", H.ROOTPW, "POST", "/api/v1/server/groups", "{\"database\":\"acl\",\"name\":\"gEmpty\",\"access\":[],\"types\":{\"*\":{\"access\":[\"createRecord\"]}}}")[0]);
    System.out.println("group gNoKey: " + H.http("root", H.ROOTPW, "POST", "/api/v1/server/groups", "{\"database\":\"acl\",\"name\":\"gNoKey\",\"types\":{\"*\":{\"access\":[\"createRecord\"]}}}")[0]);
    String[][] users = { {"uSchemaFirst", "gSchema", "gEmpty"}, {"uEmptyFirst", "gEmpty", "gSchema"}, {"uNoKeyLast", "gSchema", "gNoKey"} };
    for (String[] u : users) {
      System.out.println("user " + u[0] + " groups [" + u[1] + ", " + u[2] + "]: " + H.http("root", H.ROOTPW, "POST", "/api/v1/server/users", "{\"name\":\"" + u[0] + "\",\"password\":\"password-12345\",\"databases\":{\"acl\":[\"" + u[1] + "\",\"" + u[2] + "\"]}}")[0]);
      String[] r1 = H.cmd(u[0], "password-12345", "acl", "sql", "CREATE DOCUMENT TYPE T" + u[0]);
      String[] r2 = H.cmd(u[0], "password-12345", "acl", "sql", "SELECT FROM D");
      String[] r3 = H.cmd(u[0], "password-12345", "acl", "sql", "INSERT INTO D SET v=2");
      System.out.println("  " + u[0] + " create type: " + r1[0] + " | select: " + r2[0] + " | insert: " + r3[0]);
    }
    H.server.stop();
  }
}
