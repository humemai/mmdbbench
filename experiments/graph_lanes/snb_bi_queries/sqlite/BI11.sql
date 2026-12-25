-- rewrite: the official Umbra SQL ported to SQLite (the same text)
WITH p AS MATERIALIZED (
    SELECT Person.id AS PersonId, k.Person2Id AS FriendId
      FROM Country
      JOIN City ON City.PartOfCountryId = Country.id
      JOIN Person ON Person.LocationCityId = City.id
      JOIN Person_knows_Person k ON k.Person1Id = Person.id
     WHERE Country.name = :country AND :startDate <= k.creationDate AND k.creationDate <= :endDate
)
SELECT count(*)
  FROM p p1
  JOIN p p2 ON p1.FriendId = p2.PersonId
  JOIN p p3 ON p2.FriendId = p3.PersonId AND p3.FriendId = p1.PersonId
 WHERE p1.PersonId < p2.PersonId AND p2.PersonId < p3.PersonId
