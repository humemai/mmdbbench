-- Written for mmdbbench from the query's definition (LDBC SNB Interactive v1, IC14).
-- rewrite: SQL, since `allShortestPaths()` and returning a path are refused: one statement per level from the client, as the SQLite reference searches, and one for the replies of each direction of each pair of a path
-- The friends of the people of one level.
SELECT src, dst FROM Person_knows_Person WHERE src IN (SELECT value FROM json_each($frontier))
UNION ALL
SELECT dst, src FROM Person_knows_Person WHERE dst IN (SELECT value FROM json_each($frontier));
-- The weight of the replies of `x` to the messages of `y`: 1.0 for a post, 0.5 for a comment.
SELECT coalesce(sum(r.weight), 0.0) FROM (
  SELECT 1.0 AS weight FROM Comment_hasCreator_Person c
    JOIN Comment_replyOf_Post p ON p.src = c.src JOIN Post_hasCreator_Person m ON m.src = p.dst
    WHERE c.dst = $x AND m.dst = $y
  UNION ALL
  SELECT 0.5 FROM Comment_hasCreator_Person c
    JOIN Comment_replyOf_Comment p ON p.src = c.src JOIN Comment_hasCreator_Person m ON m.src = p.dst
    WHERE c.dst = $x AND m.dst = $y
) r
