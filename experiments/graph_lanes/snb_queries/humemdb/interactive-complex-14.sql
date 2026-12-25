-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1, IC14).
-- rewrite: SQL, since `allShortestPaths()` and returning a path are refused: a search per level up to 12 hops, the paths walked back, and each pair's replies summed
WITH RECURSIVE
  k(a, b) AS (SELECT src, dst FROM Person_knows_Person UNION ALL SELECT dst, src FROM Person_knows_Person),
  walk(id, d) AS (
    SELECT $person1Id, 0
    UNION
    SELECT k.b, w.d + 1 FROM walk w JOIN k ON k.a = w.id WHERE w.d < 12 AND w.id <> $person2Id
  ),
  dist(id, d) AS MATERIALIZED (SELECT id, min(d) FROM walk GROUP BY id),
  back(id, d, path) AS (
    SELECT id, d, CAST(id AS TEXT) FROM dist WHERE id = $person2Id
    UNION ALL
    SELECT p.id, p.d, p.id || ',' || b.path FROM back b JOIN k ON k.a = b.id JOIN dist p ON p.id = k.b AND p.d = b.d - 1
  ),
  paths(path) AS (SELECT '[' || path || ']' FROM back WHERE d = 0),
  pairs(path, x, y) AS (
    SELECT p.path, j.value, json_extract(p.path, '$[' || (j.key + 1) || ']')
    FROM paths p, json_each(p.path) j WHERE j.key + 1 < json_array_length(p.path)
  ),
  replies(x, y, weight) AS (
    SELECT c.dst, m.dst, 1.0 FROM Comment_hasCreator_Person c
      JOIN Comment_replyOf_Post r ON r.src = c.src JOIN Post_hasCreator_Person m ON m.src = r.dst
    UNION ALL
    SELECT c.dst, m.dst, 0.5 FROM Comment_hasCreator_Person c
      JOIN Comment_replyOf_Comment r ON r.src = c.src JOIN Comment_hasCreator_Person m ON m.src = r.dst
  )
SELECT p.path,
       (SELECT coalesce(sum(r.weight), 0.0) FROM pairs s JOIN replies r ON (r.x = s.x AND r.y = s.y) OR (r.x = s.y AND r.y = s.x)
        WHERE s.path = p.path) AS pathWeight
FROM paths p
ORDER BY pathWeight DESC
