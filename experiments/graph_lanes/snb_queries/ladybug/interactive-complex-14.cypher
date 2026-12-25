// From ldbc_snb_interactive_v1_impls cypher/queries (Apache-2.0, see ../NOTICE.txt), changed.
// rewrite: no list comprehension or `reduce`: the paths are `* ALL SHORTEST` and each pair's replies are summed by `OPTIONAL MATCH`
MATCH path = (person1:Person {id: $person1Id})-[:KNOWS* ALL SHORTEST 1..30]-(person2:Person {id: $person2Id})
WITH properties(nodes(path), 'id') AS ids
UNWIND range(1, size(ids) - 1) AS i
WITH ids, i, ids[i] AS x, ids[i + 1] AS y
OPTIONAL MATCH (:Person {id: x})<-[:HAS_CREATOR]-(:Comment)-[:REPLY_OF]->(m:Post:Comment)-[:HAS_CREATOR]->(:Person {id: y})
WITH ids, i, x, y, sum(CASE WHEN m IS NULL THEN 0.0 WHEN label(m) = 'Post' THEN 1.0 ELSE 0.5 END) AS forth
OPTIONAL MATCH (:Person {id: y})<-[:HAS_CREATOR]-(:Comment)-[:REPLY_OF]->(m:Post:Comment)-[:HAS_CREATOR]->(:Person {id: x})
WITH ids, i, forth, sum(CASE WHEN m IS NULL THEN 0.0 WHEN label(m) = 'Post' THEN 1.0 ELSE 0.5 END) AS back
WITH ids, sum(forth + back) AS pathWeight
RETURN ids AS personIdsInPath, pathWeight
ORDER BY pathWeight DESC
