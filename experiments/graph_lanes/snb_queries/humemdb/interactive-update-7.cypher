// From ldbc_snb_interactive_v1_impls cypher/queries (Apache-2.0, see ../NOTICE.txt), changed.
// rewrite: a relationship end is a node of one table and a write ends its statement, so the reply to a post, the reply to a comment, and the tags are statements of one transaction
MATCH (author:Person {id: $authorPersonId}), (country:Country {id: $countryId})
CREATE (author)<-[:HAS_CREATOR]-(c:Comment:Message {id: $commentId, creationDate: $creationDate, locationIP: $locationIP, browserUsed: $browserUsed, content: $content, length: $length})-[:IS_LOCATED_IN]->(country);
MATCH (c:Comment {id: $commentId}), (m:Post {id: $replyToPostId})
CREATE (c)-[:REPLY_OF]->(m);
MATCH (c:Comment {id: $commentId}), (m:Comment {id: $replyToCommentId})
CREATE (c)-[:REPLY_OF]->(m);
MATCH (c:Comment {id: $commentId})
UNWIND $tagIds AS tagId
MATCH (t:Tag {id: tagId})
CREATE (c)-[:HAS_TAG]->(t)
