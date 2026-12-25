-- rewrite: the official Umbra SQL ported to SQLite (the same text)
SELECT Forum.id, Forum.title, Forum.creationDate, Forum.ModeratorPersonId, count(Message.MessageId) AS messageCount
  FROM Country
  JOIN City ON City.PartOfCountryId = Country.id
  JOIN Person ON Person.LocationCityId = City.id
  JOIN Forum ON Forum.ModeratorPersonId = Person.id
  JOIN Message ON Message.ContainerForumId = Forum.id
 WHERE Country.name = :country
   AND EXISTS (SELECT 1 FROM Message_hasTag_Tag mt
                 JOIN Tag ON Tag.id = mt.TagId
                 JOIN TagClass ON TagClass.id = Tag.TypeTagClassId
                WHERE mt.MessageId = Message.MessageId AND TagClass.name = :tagClass)
 GROUP BY Forum.id, Forum.title, Forum.creationDate, Forum.ModeratorPersonId
 ORDER BY messageCount DESC, Forum.id
 LIMIT 20
