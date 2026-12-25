// From ldbc_snb_interactive_v1_impls cypher/queries (Apache-2.0, see ../NOTICE.txt), changed.
// rewrite: LadybugDB has no second label on a node (the node is a `Post`); an empty list ends a statement before its `CREATE`, so the node and each list are statements of one transaction
MATCH (author:Person {id: $authorPersonId}), (country:Country {id: $countryId}), (forum:Forum {id: $forumId})
CREATE (author)<-[:HAS_CREATOR]-(p:Post {
    id: $postId,
    creationDate: $creationDate,
    locationIP: $locationIP,
    browserUsed: $browserUsed,
    language: $language,
    content: CASE $content WHEN '' THEN NULL ELSE $content END,
    imageFile: CASE $imageFile WHEN '' THEN NULL ELSE $imageFile END,
    length: $length
  })<-[:CONTAINER_OF]-(forum), (p)-[:IS_LOCATED_IN]->(country);
MATCH (p:Post {id: $postId})
UNWIND $tagIds AS tagId
MATCH (t:Tag {id: CAST(tagId AS INT64)})
CREATE (p)-[:HAS_TAG]->(t)
