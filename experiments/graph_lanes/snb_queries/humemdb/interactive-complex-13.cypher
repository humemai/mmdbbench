// From ldbc_snb_interactive_v1_impls cypher/queries (Apache-2.0, see ../NOTICE.txt), changed.
// rewrite: `shortestPath()` takes both nodes inside it and an upper bound (64 hops), and a path's length is read in the same clause
// Q13. Single shortest path
OPTIONAL MATCH path = shortestPath((person1:Person {id: $person1Id})-[:KNOWS*..64]-(person2:Person {id: $person2Id}))
RETURN coalesce(length(path), -1) AS shortestPathLength
