The settings reference disagrees with `GlobalConfiguration` on the default of six settings, and four settings it lists are not in `GlobalConfiguration` at all (a `-D` property or `ALTER DATABASE` with such a name has nothing to set).

Defaults that differ (the engine value is what `GlobalConfiguration.findByKey(key).getDefValue()` returns):

| Setting | Documented default ([settings.adoc](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/settings.adoc)) | Engine default ([GlobalConfiguration](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/engine/src/main/java/com/arcadedb/GlobalConfiguration.java)) |
|---|---|---|
| `ha.appendBufferSize` | 4MB ([line 180](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/settings.adoc#L180)) | 32MB ([line 2066](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/engine/src/main/java/com/arcadedb/GlobalConfiguration.java#L2066)) |
| `ha.writeBufferSize` | 8MB ([line 247](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/settings.adoc#L247)) | 40MB ([line 2097](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/engine/src/main/java/com/arcadedb/GlobalConfiguration.java#L2097)) |
| `serverMetrics.logging` | true ([line 318](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/settings.adoc#L318)) | false ([line 1538](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/engine/src/main/java/com/arcadedb/GlobalConfiguration.java#L1538)) |
| `gremlin.engine` | auto ([line 364](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/settings.adoc#L364)) | java ([line 840](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/engine/src/main/java/com/arcadedb/GlobalConfiguration.java#L840)) |
| `gremlin.timeout` | 8000 ([line 366](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/settings.adoc#L366)) | 30000 ([line 858](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/engine/src/main/java/com/arcadedb/GlobalConfiguration.java#L858)) |
| `dateImplementation` | class java.util.Date ([line 352](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/settings.adoc#L352)) | java.time.LocalDate ([line 197](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/engine/src/main/java/com/arcadedb/GlobalConfiguration.java#L197)) |

Names the page lists that the engine does not have: [`ssl.keyStorePass`](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/settings.adoc#L259) (line 259), [`ssl.trustStorePass`](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/settings.adoc#L261) (line 261), [`server.httpTxExpireTimeout`](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/settings.adoc#L289) (line 289), [`flushOnlyAtClose`](https://github.com/ArcadeData/arcadedb-docs/blob/39c3681e14829c677128de3a7530ff6f211123ee/src/main/asciidoc/reference/settings.adoc#L356) (line 356). The engine has [`ssl.keyStorePassword`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/engine/src/main/java/com/arcadedb/GlobalConfiguration.java#L1457), [`ssl.trustStorePassword`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/engine/src/main/java/com/arcadedb/GlobalConfiguration.java#L1462) and [`server.httpSessionExpireTimeout`](https://github.com/ArcadeData/arcadedb/blob/b22b5e99547576dc8ce804d22fe9cdca4573cf29/engine/src/main/java/com/arcadedb/GlobalConfiguration.java#L1698) ("Timeout in seconds for a HTTP session (managing a transaction) to expire", default 5, where the page lists `httpTxExpireTimeout` with default 30). I found no `flushOnlyAtClose` or equivalent.

The `gremlin.engine` row also describes the old behavior in its text ("By default the `auto` setting uses the legacy `groovy` engine ..."), while the engine description says `java` is the default and `auto` is not recommended for security-critical deployments. `gremlin.timeout` is marked `@Deprecated` in the engine.

## Repro

One Java file against the engine API (`Database`, `database.command(...)`), no Python, no bindings. Compile it against the engine jars of a build and run it with the database path as the first argument. The block below is the whole file.

```java
import com.arcadedb.GlobalConfiguration;

// reference/settings.adoc: the documented default of each setting below, against the engine's own default.
public class SettingsDocs {
  public static void main(String[] a) {
    System.out.println("version " + com.arcadedb.Constants.getRawVersion() + " build " + com.arcadedb.Constants.getBuildNumber() + " java " + System.getProperty("java.version"));
    String[][] documented = {
      { "arcadedb.ha.appendBufferSize", "4MB" },
      { "arcadedb.ha.writeBufferSize", "8MB" },
      { "arcadedb.serverMetrics.logging", "true" },
      { "arcadedb.gremlin.engine", "auto" },
      { "arcadedb.gremlin.timeout", "8000" },
      { "arcadedb.dateImplementation", "class java.util.Date" },
      { "arcadedb.ssl.keyStorePass", "null (name as documented)" },
      { "arcadedb.ssl.trustStorePass", "null (name as documented)" },
      { "arcadedb.server.httpTxExpireTimeout", "30 (name as documented)" },
      { "arcadedb.flushOnlyAtClose", "false (name as documented)" },
    };
    for (String[] d : documented) {
      GlobalConfiguration g = GlobalConfiguration.findByKey(d[0]);
      System.out.println(d[0] + " | documented: " + d[1] + " | engine: " + (g == null ? "NO SUCH SETTING" : String.valueOf(g.getDefValue()) + " (" + g.getType().getSimpleName() + ")"));
    }
    for (String k : new String[] { "arcadedb.ssl.keyStorePassword", "arcadedb.ssl.trustStorePassword", "arcadedb.server.httpSessionExpireTimeout" }) {
      GlobalConfiguration g = GlobalConfiguration.findByKey(k);
      System.out.println(k + " | engine: " + (g == null ? "NO SUCH SETTING" : String.valueOf(g.getDefValue()) + " (" + g.getType().getSimpleName() + ")"));
    }
  }
}
```

I ran it against the engine jars of three builds, 26.10.1-SNAPSHOT at b22b5e99547576dc8ce804d22fe9cdca4573cf29 (current main), 26.10.1-SNAPSHOT at 04bb03ebec07fce19101595d65ca1e3bdf516755 and the 26.9.1 release (9cea8e848fa57d275b8d614328245508cd76614a), each on Temurin 25.0.4 with -XX:+UseCompactObjectHeaders and on Temurin 21.0.12. The output below is from main on JDK 25; the other five runs print the same lines (compared line by line, after removing the created flag that 26.9.1 does not print).

```
version 26.10.1-SNAPSHOT build b22b5e99547576dc8ce804d22fe9cdca4573cf29 java 25.0.4
arcadedb.ha.appendBufferSize | documented: 4MB | engine: 32MB (String)
arcadedb.ha.writeBufferSize | documented: 8MB | engine: 40MB (String)
arcadedb.serverMetrics.logging | documented: true | engine: false (Boolean)
arcadedb.gremlin.engine | documented: auto | engine: java (String)
arcadedb.gremlin.timeout | documented: 8000 | engine: 30000 (Long)
arcadedb.dateImplementation | documented: class java.util.Date | engine: class java.time.LocalDate (Class)
arcadedb.ssl.keyStorePass | documented: null (name as documented) | engine: NO SUCH SETTING
arcadedb.ssl.trustStorePass | documented: null (name as documented) | engine: NO SUCH SETTING
arcadedb.server.httpTxExpireTimeout | documented: 30 (name as documented) | engine: NO SUCH SETTING
arcadedb.flushOnlyAtClose | documented: false (name as documented) | engine: NO SUCH SETTING
arcadedb.ssl.keyStorePassword | engine: null (String)
arcadedb.ssl.trustStorePassword | engine: null (String)
arcadedb.server.httpSessionExpireTimeout | engine: 5 (Long)
```

The `-D` and `ALTER DATABASE` forms of the missing names were not run; the statement here is only that `GlobalConfiguration.findByKey` has no such key.

## Expected behavior

The page rows should carry the engine defaults and the real setting names. These are plain documentation edits.

## Related issues

The open issues in the docs repository (#452, #462, #463, #465, #468) are about settings that are missing from the page, not about wrong values. #7121 (closed) was an earlier sweep of GlobalConfiguration against its documentation (`txWalFiles`).
