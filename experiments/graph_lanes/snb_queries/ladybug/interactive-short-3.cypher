// From ldbc_snb_interactive_v1_impls cypher/queries (Apache-2.0, see ../NOTICE.txt), changed.
// rewrite: no `toInteger()`, and ids are integers already
MATCH (n:Person {id: $personId })-[r:KNOWS]-(friend)
RETURN
    friend.id AS personId,
    friend.firstName AS firstName,
    friend.lastName AS lastName,
    r.creationDate AS friendshipCreationDate
ORDER BY
    friendshipCreationDate DESC,
    personId ASC
