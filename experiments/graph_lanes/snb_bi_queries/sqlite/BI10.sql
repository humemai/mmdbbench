-- rewrite: the official Umbra SQL ported to SQLite: the distances 3 to 4 are fixed in the text, as in the official one
WITH friends AS (
    SELECT Person2Id FROM Person_knows_Person WHERE Person1Id = :personId
), ff AS MATERIALIZED (
    SELECT Person2Id FROM friends
    UNION
    SELECT b.Person2Id FROM friends f JOIN Person_knows_Person b ON f.Person2Id = b.Person1Id
), three AS MATERIALIZED (
    SELECT DISTINCT c.Person2Id AS Person2Id FROM ff JOIN Person_knows_Person c ON c.Person1Id = ff.Person2Id
), between_3_and_4_hops AS (
    SELECT DISTINCT d.Person2Id AS Person2Id FROM three t JOIN Person_knows_Person d ON d.Person1Id = t.Person2Id
    EXCEPT
    SELECT Person2Id FROM ff
), friend_list AS MATERIALIZED (
    SELECT f.Person2Id AS friendId
      FROM between_3_and_4_hops f
      JOIN Person p ON p.id = f.Person2Id
      JOIN City ON City.id = p.LocationCityId
      JOIN Country ON Country.id = City.PartOfCountryId AND Country.name = :country
), messages AS MATERIALIZED (
    SELECT DISTINCT f.friendId, m.MessageId
      FROM friend_list f
      JOIN Message m ON m.CreatorPersonId = f.friendId
      JOIN Message_hasTag_Tag mt ON mt.MessageId = m.MessageId
      JOIN Tag ON Tag.id = mt.TagId
      JOIN TagClass ON TagClass.id = Tag.TypeTagClassId
     WHERE TagClass.name = :tagClass
)
SELECT m.friendId, Tag.name, count(*) AS messageCount
  FROM messages m
  JOIN Message_hasTag_Tag mt ON mt.MessageId = m.MessageId
  JOIN Tag ON Tag.id = mt.TagId
 GROUP BY m.friendId, Tag.name
 ORDER BY messageCount DESC, Tag.name, m.friendId
 LIMIT 100
