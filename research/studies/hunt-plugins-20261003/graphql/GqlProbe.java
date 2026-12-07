import com.arcadedb.Constants;
import com.arcadedb.ContextConfiguration;
import com.arcadedb.database.Database;
import com.arcadedb.query.sql.executor.Result;
import com.arcadedb.query.sql.executor.ResultSet;
import com.arcadedb.server.ArcadeDBServer;

import java.net.ServerSocket;
import java.util.*;

/** GraphQL plugin vs SQL on one database: every query prints its rows next to the equivalent SQL. */
public class GqlProbe {
  static Database db;
  static String rows(String lang, String q, Object... params) {
    try (ResultSet rs = db.query(lang, q, params)) {
      StringBuilder sb = new StringBuilder();
      int n = 0;
      while (rs.hasNext()) { Result r = rs.next(); if (n++ < 12) sb.append(r.toJSON()).append(" ; "); }
      return n + " rows: " + sb;
    } catch (Throwable e) { return "ERROR " + e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage()).replace('\n', ' ').substring(0, Math.min(200, String.valueOf(e.getMessage()).length())); }
  }
  static void g(String label, String gql, String sql) {
    System.out.println("## " + label + "\n   GQL " + gql + "\n   => " + rows("graphql", gql) + (sql != null ? "\n   SQL " + sql + "\n   => " + rows("sql", sql) : ""));
  }
  public static void main(String[] args) throws Exception {
    System.out.println("engine " + Constants.getRawVersion() + " " + Constants.getBuildNumber() + ", java " + System.getProperty("java.version"));
    ContextConfiguration config = new ContextConfiguration();
    config.setValue("arcadedb.server.rootPath", args[0]);
    config.setValue("arcadedb.server.rootPassword", "huntplug-pw-1234");
    config.setValue("arcadedb.server.httpIncomingPort", free());
    ArcadeDBServer server = new ArcadeDBServer(config);
    server.start();
    db = server.getOrCreateDatabase("gdb");
    for (String s : new String[] {
        "CREATE VERTEX TYPE Person", "CREATE PROPERTY Person.id STRING", "CREATE PROPERTY Person.name STRING", "CREATE PROPERTY Person.age INTEGER", "CREATE PROPERTY Person.score DOUBLE",
        "CREATE PROPERTY Person.active BOOLEAN", "CREATE PROPERTY Person.nick STRING", "CREATE PROPERTY Person.big LONG", "CREATE PROPERTY Person.born DATE",
        "CREATE INDEX ON Person (id) UNIQUE",
        "CREATE EDGE TYPE KNOWS", "CREATE DOCUMENT TYPE Note", "CREATE PROPERTY Note.title STRING", "CREATE PROPERTY Note.order INTEGER", "CREATE PROPERTY Note.limit INTEGER",
        "CREATE DOCUMENT TYPE `Order`", "CREATE PROPERTY `Order`.total INTEGER", "CREATE DOCUMENT TYPE `Group`", "CREATE PROPERTY `Group`.label STRING",
        "INSERT INTO Person SET id='p1', name='Alice', age=30, score=1.5, active=true, nick='al', big=5000000000, born='2000-01-02'",
        "INSERT INTO Person SET id='p2', name='Bob', age=25, score=2.5, active=false",
        "INSERT INTO Person SET id='p4', name='Zoë 😀', age=null, score=3.0, active=true",
        "INSERT INTO Person SET id='p5', name='Alice', age=41",
        "CREATE EDGE KNOWS FROM (SELECT FROM Person WHERE id='p1') TO (SELECT FROM Person WHERE id='p2')",
        "CREATE EDGE KNOWS FROM (SELECT FROM Person WHERE id='p1') TO (SELECT FROM Person WHERE id='p3')",
        "CREATE EDGE KNOWS FROM (SELECT FROM Person WHERE id='p2') TO (SELECT FROM Person WHERE id='p1')",
        "INSERT INTO Note SET title='n1', `order`=1, `limit`=10", "INSERT INTO Note SET title='n2', `order`=2, `limit`=20",
        "INSERT INTO `Order` SET total=5", "INSERT INTO `Order` SET total=7", "INSERT INTO `Group` SET label='g1'",
    }) db.command("sql", s).close();
    db.command("sql", "INSERT INTO Person SET id='p3', name=:n, age=30, nick=null", Map.of("n", "O'Brien \"Q\" \\ x")).close();
    db.command("graphql", """
        type Query {
          allPeople: [Person]
          people(name: String, age: Int, score: Float, active: Boolean, nick: String, big: Long, id: ID): [Person]
          peopleWhere(where: WHERE): [Person]
          personById(id: ID): Person
          notes(order: Int, limit: Int, title: String): [Note]
          orders(total: Int): [Order]
          groups(label: String): [Group]
        }
        type Person { id: ID name: String age: Int score: Float active: Boolean nick: String big: Long born: String
          knows: [Person] @relationship(type: "KNOWS", direction: OUT)
          knownBy: [Person] @relationship(type: "KNOWS", direction: IN)
          both: [Person] @relationship(type: "KNOWS", direction: BOTH) }
        type Note { title: String order: Int limit: Int }
        type Order { total: Int }
        type Group { label: String }
        """).close();
    g("all", "{ allPeople { id name age } }", "select id, name, age from Person");
    g("by name", "{ people(name: \"Alice\") { id name } }", "select id, name from Person where name = 'Alice'");
    g("by age", "{ people(age: 30) { id } }", "select id from Person where age = 30");
    g("by active true", "{ people(active: true) { id } }", "select id from Person where active = true");
    g("by score", "{ people(score: 1.5) { id } }", "select id from Person where score = 1.5");
    g("by score int literal", "{ people(score: 3) { id } }", "select id from Person where score = 3");
    g("by nick null", "{ people(nick: null) { id } }", "select id from Person where nick is null");
    g("by big", "{ people(big: 5000000000) { id } }", "select id from Person where big = 5000000000");
    g("by id numeric-looking", "{ people(id: 1) { id } }", "select id from Person where id = '1'");
    g("two args", "{ people(name: \"Alice\", age: 41) { id } }", "select id from Person where name='Alice' and age=41");
    g("special chars", "{ people(name: \"O'Brien \\\"Q\\\" \\\\ x\") { id } }", null);
    g("unicode", "{ people(name: \"Zoë 😀\") { id } }", null);
    g("unicode escape", "{ people(name: \"Zo\\u00eb \\ud83d\\ude00\") { id } }", null);
    g("empty result", "{ people(name: \"nobody\") { id } }", null);
    g("personById", "{ personById(id: \"p1\") { id name born big } }", "select id, name, born, big from Person where id = 'p1'");
    g("personById missing", "{ personById(id: \"zzz\") { id name } }", null);
    g("missing props are null", "{ allPeople { id age score active nick born } }", "select id, age, score, active, nick, born from Person");
    g("where arg", "{ peopleWhere(where: \"age > 26 and name = 'Alice'\") { id } }", "select id from Person where age > 26 and name = 'Alice'");
    g("where arg empty", "{ peopleWhere(where: \"\") { id } }", "select id from Person");
    g("where arg bad sql", "{ peopleWhere(where: \"age >> \") { id } }", null);
    g("relationship out", "{ personById(id: \"p1\") { id knows { id name } } }", "select expand(out('KNOWS')) from Person where id='p1'");
    g("relationship in", "{ personById(id: \"p1\") { id knownBy { id } } }", "select expand(in('KNOWS')) from Person where id='p1'");
    g("relationship both", "{ personById(id: \"p1\") { id both { id } } }", "select expand(both('KNOWS')) from Person where id='p1'");
    g("relationship none", "{ personById(id: \"p4\") { id knows { id } } }", null);
    g("relationship 2 levels", "{ personById(id: \"p1\") { knows { id knows { id } } } }", null);
    g("keyword property arg order", "{ notes(order: 1) { title } }", "select title from Note where `order` = 1");
    g("keyword property arg limit", "{ notes(limit: 20) { title } }", "select title from Note where `limit` = 20");
    g("keyword property arg title", "{ notes(title: \"n1\") { title order limit } }", "select title, `order`, `limit` from Note where title = 'n1'");
    g("keyword type Order", "{ orders(total: 5) { total } }", "select total from `Order` where total = 5");
    g("keyword type Order, all", "{ orders { total } }", "select total from `Order`");
    g("keyword type Group", "{ groups(label: \"g1\") { label } }", "select label from `Group`");
    g("alias", "{ a: allPeople { n: name } }", null);
    g("typename", "{ allPeople { __typename id } }", null);
    g("introspect schema", "{ __schema { types { name kind } } }", null);
    g("introspect type Person", "{ __type(name: \"Person\") { name kind fields { name type { name kind } } } }", null);
    g("introspect type Note", "{ __type(name: \"Note\") { name fields { name } } }", null);
    g("introspect missing type", "{ __type(name: \"Nope\") { name } }", null);
    g("unknown query field", "{ nope { id } }", null);
    g("unknown selected field", "{ allPeople { id nope } }", null);
    g("unknown argument", "{ people(zzz: 1) { id } }", null);
    g("wrong arg type string for int", "{ people(age: \"x\") { id } }", null);
    g("int overflow arg", "{ people(age: 99999999999) { id } }", null);
    g("float for int arg", "{ people(age: 30.5) { id } }", null);
    g("syntax error", "{ allPeople { id }", null);
    g("empty query", "", null);
    g("only braces", "{}", null);
    g("two top-level fields", "{ allPeople { id } people(age: 30) { id } }", null);
    g("mutation", "mutation { x }", null);
    g("selection on scalar", "{ allPeople { id { x } } }", null);
    g("no selection set", "{ allPeople }", null);
    g("deep nesting 200", "{ personById(id: \"p1\") " + "{ knows ".repeat(200) + "{ id }" + " }".repeat(200) + " }", null);
    server.stop();
    System.exit(0);
  }
  static int free() throws Exception { try (ServerSocket s = new ServerSocket(0)) { return s.getLocalPort(); } }
}
