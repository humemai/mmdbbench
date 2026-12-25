// From ldbc_snb_interactive_v1_impls cypher/queries (Apache-2.0, see ../NOTICE.txt), changed.
// rewrite: the shortest path is `* SHORTEST`, which needs an upper bound and does not match a person to itself
MATCH (person1:Person {id: $person1Id}), (person2:Person {id: $person2Id})
OPTIONAL MATCH path = (person1)-[:KNOWS* SHORTEST 1..30]-(person2)
RETURN CASE WHEN person1.id = person2.id THEN 0 WHEN path IS NULL THEN -1 ELSE length(path) END AS shortestPathLength
