import com.arcadedb.Constants;
import com.arcadedb.ContextConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.server.ArcadeDBServer;

import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;

/** Persistent Redis commands (HSET/HGET/HMGET/HEXISTS/HDEL), checked against SQL on the same database. */
public class RedisPersist {
  static Socket s; static InputStream in; static OutputStream out;
  static int rd() throws Exception { int b = in.read(); if (b < 0) throw new EOFException(); return b; }
  static String line(StringBuilder raw) throws Exception { StringBuilder sb = new StringBuilder(); while (true) { int b = rd(); raw.append((char) b); if (b == '\n') break; sb.append((char) b); } return sb.toString(); }
  static void parse(StringBuilder raw) throws Exception {
    int t = rd(); raw.append((char) t);
    switch (t) {
      case '$': { String l = line(raw); int n = Integer.parseInt(l.trim()); if (n >= 0) for (int i = 0; i < n + 2; i++) raw.append((char) rd()); break; }
      case '*': { String l = line(raw); int n = Integer.parseInt(l.trim()); for (int i = 0; i < n; i++) parse(raw); break; }
      default: line(raw);
    }
  }
  static String cmd(String... a) throws Exception {
    StringBuilder sb = new StringBuilder("*" + a.length + "\r\n");
    for (String x : a) sb.append("$").append(x.getBytes(StandardCharsets.UTF_8).length).append("\r\n").append(x).append("\r\n");
    out.write(sb.toString().getBytes(StandardCharsets.UTF_8)); out.flush();
    StringBuilder raw = new StringBuilder();
    try { parse(raw); } catch (SocketTimeoutException e) { raw.append("<TIMEOUT>"); }
    byte[] bytes = raw.toString().getBytes(StandardCharsets.ISO_8859_1);
    return new String(bytes, StandardCharsets.UTF_8).replace("\r\n", "|");
  }
  static void p(String label, String... a) throws Exception { System.out.println(label + "\n   " + String.join(" ", a) + "\n   => " + cmd(a)); }
  static void sql(Database db, String q) {
    try (ResultSet rs = db.query("sql", q)) {
      StringBuilder sb = new StringBuilder();
      while (rs.hasNext()) sb.append(rs.next().toJSON()).append("\n      ");
      System.out.println("   SQL " + q + "\n      " + sb.toString().trim());
    } catch (Exception e) { System.out.println("   SQL " + q + " ERROR " + e); }
  }

  public static void main(String[] args) throws Exception {
    System.out.println("engine " + Constants.getRawVersion() + " " + Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    ContextConfiguration config = new ContextConfiguration();
    config.setValue("arcadedb.server.rootPath", args[0]);
    config.setValue("arcadedb.server.rootPassword", "huntplug-pw-1234");
    config.setValue("arcadedb.server.httpIncomingPort", free());
    config.setValue("arcadedb.server.plugins", "Redis:com.arcadedb.redis.RedisProtocolPlugin");
    int port = free();
    config.setValue("arcadedb.redis.port", port);
    config.setValue("arcadedb.redis.host", "127.0.0.1");
    ArcadeDBServer server = new ArcadeDBServer(config);
    server.start();
    Database db = server.getOrCreateDatabase("rdb");
    db.command("sql", "CREATE DOCUMENT TYPE Account").close();
    db.command("sql", "CREATE PROPERTY Account.id LONG").close();
    db.command("sql", "CREATE INDEX ON Account (id) UNIQUE").close();
    db.command("sql", "CREATE PROPERTY Account.email STRING").close();
    db.command("sql", "CREATE INDEX ON Account (email) UNIQUE").close();
    db.command("sql", "CREATE DOCUMENT TYPE Code").close();
    db.command("sql", "CREATE PROPERTY Code.zip STRING").close();
    db.command("sql", "CREATE INDEX ON Code (zip) UNIQUE").close();
    try {
      s = new Socket("127.0.0.1", port); s.setSoTimeout(3000); in = new BufferedInputStream(s.getInputStream()); out = s.getOutputStream();
      p("auth", "AUTH", "root", "huntplug-pw-1234");
      p("hset 1", "HSET", "rdb.Account", "{'id':123,'email':'jay@x.com','name':'Jay'}");
      p("hset index-form args: HSET db Type json", "HSET", "rdb", "Account", "{'id':124,'email':'k@x.com','name':'Kay','n':null,'u':'é€','nested':{'a':[1,2,{'b':3}]}}");
      sql(db, "select from Account order by id");
      p("hget by id", "HGET", "rdb.Account[id]", "123");
      p("hget by email", "HGET", "rdb.Account[email]", "jay@x.com");
      p("hget missing", "HGET", "rdb.Account[id]", "999");
      p("hget by rid", "HGET", "rdb", "#1:0");
      p("hexists by id", "HEXISTS", "rdb.Account[id]", "123");
      p("hexists missing", "HEXISTS", "rdb.Account[id]", "999");
      p("hmget with missing", "HMGET", "rdb.Account[id]", "123", "999", "124");
      p("hset dup unique", "HSET", "rdb", "Account", "{'id':123,'email':'dup@x.com'}");
      p("hset two docs, second dup (atomic?)", "HSET", "rdb", "Account", "{'id':200,'email':'e200@x.com'}", "{'id':123,'email':'dup2@x.com'}");
      sql(db, "select count(*) as n from Account");
      p("hset count of 3", "HSET", "rdb", "Account", "{'id':301}", "{'id':302}", "{'id':303}");
      p("hset zero docs", "HSET", "rdb", "Account");
      p("hset unknown type", "HSET", "rdb", "NoSuchType", "{'a':1}");
      p("hset bad json", "HSET", "rdb", "Account", "{'id':400,");
      p("hset non-object json", "HSET", "rdb", "Account", "[1,2]");
      p("hset string id as string", "HSET", "rdb", "Account", "{'id':'500','email':'e500@x.com'}");
      p("hget string-typed id 500", "HGET", "rdb.Account[id]", "500");
      p("hset big id", "HSET", "rdb", "Account", "{'id':9223372036854775807,'email':'big'}");
      p("hget big id", "HGET", "rdb.Account[id]", "9223372036854775807");
      p("hset id overflow", "HSET", "rdb", "Account", "{'id':9223372036854775808,'email':'over'}");
      sql(db, "select id, email from Account order by id");
      p("hget key not number", "HGET", "rdb.Account[id]", "abc");
      p("hget key empty", "HGET", "rdb.Account[id]", "");
      p("hget key with spaces/plus", "HGET", "rdb.Account[id]", " 123");
      p("hget key +123", "HGET", "rdb.Account[id]", "+123");
      p("hget key 0123", "HGET", "rdb.Account[id]", "0123");
      p("hget key 123.0", "HGET", "rdb.Account[id]", "123.0");
      p("hget key 1e2", "HGET", "rdb.Account[id]", "123e0");
      p("hset zip 007", "HSET", "rdb", "Code", "{'zip':'007'}");
      p("hset zip 7", "HSET", "rdb", "Code", "{'zip':'7'}");
      p("hget zip 007", "HGET", "rdb.Code[zip]", "007");
      p("hget zip 7", "HGET", "rdb.Code[zip]", "7");
      p("hget zip 7.0", "HGET", "rdb.Code[zip]", "7.0");
      p("hget no such index", "HGET", "rdb.Nope[id]", "1");
      p("hget no such db", "HGET", "nodb.Account[id]", "1");
      p("hget index with space/quote", "HGET", "rdb.Account[id", "1");
      p("hdel by key", "HDEL", "rdb.Account[id]", "301", "999");
      sql(db, "select id from Account where id in [301,302]");
      p("hget rid of record", "HMGET", "rdb", "#1:0");
      sql(db, "select @rid, id from Account where id = 302");
      p("hdel by rid (docs: HDEL deletes by record's id)", "HDEL", "rdb", "#1:0");
      sql(db, "select @rid, id from Account where id = 123");
      p("hget by rid after hdel", "HGET", "rdb", "#1:0");
      p("hdel rid with dot-style", "HDEL", "rdb.#1:1", "#1:1");
      sql(db, "select count(*) as n from Account");
      p("hdel missing key", "HDEL", "rdb.Account[id]", "424242");
      p("hdel composite? no index", "HDEL", "rdb.Account[nope]", "1");
      p("hget rid missing", "HGET", "rdb", "#1:999");
      p("hget rid bad bucket", "HGET", "rdb", "#99:0");
      p("hget rid garbage", "HGET", "rdb", "#abc");
      p("hdel rid missing", "HDEL", "rdb.#1:999", "x");
      p("hmget rids", "HMGET", "rdb", "#1:2", "#1:999");
      p("hexists rid", "HEXISTS", "rdb", "#1:2");
      p("hset db-only json transient", "HSET", "rdb", "{'id':'sess1','v':1}");
      p("hget transient", "HGET", "rdb", "sess1");
      p("hexists transient", "HEXISTS", "rdb", "sess1");
      p("hdel transient", "HDEL", "rdb", "sess1");
      p("hget transient after", "HGET", "rdb", "sess1");
      p("hset transient no id", "HSET", "rdb", "{'v':1}");
      p("hset transient numeric id", "HSET", "rdb", "{'id':5,'v':1}");
      p("hget transient numeric id", "HGET", "rdb", "5");
      p("ping alive", "PING");
    } finally {
      server.stop();
    }
    System.exit(0);
  }
  static int free() throws Exception { try (ServerSocket s = new ServerSocket(0)) { return s.getLocalPort(); } }
}
