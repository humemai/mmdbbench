// From ldbc_snb_interactive_v1_impls cypher/queries (Apache-2.0, see ../NOTICE.txt), changed.
// rewrite: an empty list ends a statement before its `CREATE`, so the node and each list are statements of one transaction
MATCH (p:Person {id: $moderatorPersonId})
CREATE (f:Forum {id: $forumId, title: $forumTitle, creationDate: $creationDate})-[:HAS_MODERATOR]->(p);
MATCH (f:Forum {id: $forumId})
UNWIND $tagIds AS tagId
MATCH (t:Tag {id: CAST(tagId AS INT64)})
CREATE (f)-[:HAS_TAG]->(t)
