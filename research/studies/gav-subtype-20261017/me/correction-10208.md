Correction to my verification comment above and my pre-verification on PR #10212: I wrote that the four openCypher counts of `Gav.java` were not served from the view on any build. That was wrong once #10212 is in: my probe looked for the view in the PROFILE rows, but an openCypher PROFILE returns its plan through `ResultSet.getExecutionPlan()`, so the probe could not see it. Read from the execution plan (`CypherPlans.java`, the same graph and view, JDK 25):

| query | main `a759246daa` | 26.10.2 `e5040d0339` | `4fc3a75d65` (#10212 merged) | `5fbf2c0ff8` (#10219 merged too) |
|---|---|---|---|---|
| `MATCH (a:V)-[:E]->(b:V)-[:E]->(c:V) RETURN count(*) AS n` | no view (`ExpandAll`) | no view (`ExpandAll`) | no view (`ExpandAll`) | view (`GAVFusedChain`) |
| `MATCH (a:V)-[:E]->(b:V)-[:E]->(c:V) WHERE b.x = 1 RETURN count(*) AS n` | no view (`ExpandAll`) | no view (`ExpandAll`) | no view (`ExpandAll`) | view (`GAVExpandAll`) |
| `MATCH (a:V)-[:E]->(b:V) RETURN count(*) AS n` | no view (`COUNT CHAIN PATHS`) | no view (`COUNT CHAIN PATHS`) | view (`COUNT CHAIN PATHS`) | view (`COUNT CHAIN PATHS`) |
| `MATCH ()-[r:E]->() RETURN count(r) AS n` | no view (`COUNT EDGES`) | no view (`COUNT EDGES`) | view (`COUNT EDGES`) | view (`COUNT EDGES`) |

So #10212 already serves the two counts that take the count push-down, and with #10219 (#10213) the two 2-hop counts are served too. The SQL rows and the vertex counts in my comments stand.
