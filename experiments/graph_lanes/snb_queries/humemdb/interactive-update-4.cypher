// From ldbc_snb_interactive_v1_impls cypher/queries (Apache-2.0, see ../NOTICE.txt), changed.
// rewrite: a write ends its statement, so the forum and its tags are statements of one transaction
MATCH (p:Person {id: $moderatorPersonId})
CREATE (f:Forum {id: $forumId, title: $forumTitle, creationDate: $creationDate})-[:HAS_MODERATOR]->(p);
MATCH (f:Forum {id: $forumId})
UNWIND $tagIds AS tagId
MATCH (t:Tag {id: tagId})
CREATE (f)-[:HAS_TAG]->(t)
