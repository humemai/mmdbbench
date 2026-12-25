// rewrite: LadybugDB has no second label on a node (`Message` is `Post:Comment`), and the pattern predicate is `NOT EXISTS`
MATCH (tag:Tag {name: $tag})<-[:HAS_TAG]-(message:Post:Comment), (message)<-[:REPLY_OF]-(comment:Comment)-[:HAS_TAG]->(relatedTag:Tag)
WHERE NOT EXISTS { MATCH (comment)-[:HAS_TAG]->(tag) }
RETURN relatedTag.name AS name, count(DISTINCT comment) AS comments
ORDER BY comments DESC, name ASC
LIMIT 100
