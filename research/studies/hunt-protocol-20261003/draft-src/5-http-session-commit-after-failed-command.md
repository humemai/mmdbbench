Title: HTTP session: after a failed command the session keeps running without its transaction, so later writes commit one by one and /commit answers 204 for work that was rolled back

In a `/begin` session, a command that fails (here a SQL syntax error, answered 400) rolls back the session's transaction, but the session stays registered. The next `/command` on that session answers 200 and its write is committed at once, outside any transaction: it is visible to other readers before `/commit`. `/commit` then answers 204, the same answer as a successful commit, although the writes made before the error are gone. In the repro, `http-1` (written before the error) is lost and `http-3` (written after it) is already committed before `/commit` is called, while the client was told every step succeeded except the failed statement.

Embedded, the same three statements in one transaction leave the transaction active after the failed one, and the commit stores `embedded-1` and `embedded-3`. The Postgres and Bolt plugins of the same server also roll back on the error, but they say so: Postgres refuses the next statement with "current transaction is aborted", and the Bolt driver's `commit()` fails with "Transaction can't be committed. It has been rolled back". Only the HTTP session reports success and keeps writing in autocommit.

Rolling back on a failed statement is what [`HttpSession.execute`](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/server/src/main/java/com/arcadedb/server/http/HttpSession.java#L206-L214) does on purpose. What is missing is the end of the session: [`PostCommitHandler`](https://github.com/ArcadeData/arcadedb/blob/cecb369df9f1ec0068a9143bef546a3d6f3e92ad/server/src/main/java/com/arcadedb/server/http/handler/PostCommitHandler.java#L52-L53) commits only `if (database.isTransactionActive())` and returns 204 either way. The HTTP reference describes this outcome as the bug fixed for the time-series endpoints in 26.10.1 ("it rolled the transaction back while leaving the session alive, so a later `/commit` reported success and the work was silently gone", #7734, #7859, #8063), and lists `500` for `/commit` when the transaction is "expired, not found, not begun".

**Repro**

```bash
javac -cp 'lib/*' -d cls HttpSessionCommitAfterError.java
java -Xmx4g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp 'lib/*:cls' HttpSessionCommitAfterError /tmp/HttpSessionCommitAfterError-root
```

`lib/` holds the server's jars (engine, network, server, and their dependencies). The program starts the server in-process and talks to it with the JDK HTTP client. On Temurin 21, use the same command without `-XX:+UseCompactObjectHeaders`.

```java
{{CODE:HttpSessionCommitAfterError}}
```

**Output** on main at `cecb369df9`, on Temurin 25 with compact object headers (the engine jar's build stamp names `04bb03ebec`, the last commit merged before `cecb369df9`). Temurin 21 prints the same lines apart from the Java version on the first line.

```
{{OUT:HttpSessionCommitAfterError}}
```

**Versions affected:** main `cecb369df9` (Temurin 25 and 21), main `417314c18` (2026-09-17), and 26.9.1 print the same lines.

**Expected:** once a failed command has rolled back the session's transaction, the session does not silently fall back to autocommit: later commands on it are refused (as a write naming an expired session is refused with 404), and `/commit` answers an error that says the transaction was rolled back, so the client does not report `http-1` as committed. Keeping the transaction open after a failed statement, as embedded does, would also be consistent; either way, `http-3` is not committed before `/commit`.
