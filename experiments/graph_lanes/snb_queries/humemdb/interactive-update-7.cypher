// From ldbc_snb_interactive_v1_impls cypher/queries (Apache-2.0, see ../NOTICE.txt), changed.
// rewrite: a relationship is created between nodes of one table each (`write.create.rel`), so the reply to a post and the reply to a comment are two statements of the same transaction
MATCH (author:Person {id: $authorPersonId}), (country:Country {id: $countryId})
CREATE (author)<-[:HAS_CREATOR]-(c:Comment:Message {id: $commentId, creationDate: $creationDate, locationIP: $locationIP, browserUsed: $browserUsed, content: $content, length: $length})-[:IS_LOCATED_IN]->(country)
WITH c
UNWIND $tagIds AS tagId
MATCH (t:Tag {id: tagId})
CREATE (c)-[:HAS_TAG]->(t);
MATCH (c:Comment {id: $commentId}), (m:Post {id: $replyToPostId})
CREATE (c)-[:REPLY_OF]->(m);
MATCH (c:Comment {id: $commentId}), (m:Comment {id: $replyToCommentId})
CREATE (c)-[:REPLY_OF]->(m)
