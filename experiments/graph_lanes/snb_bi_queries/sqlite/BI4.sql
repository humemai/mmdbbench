-- rewrite: the official Umbra SQL ported to SQLite: its precomputed view `Top100PopularForumsQ04` (`dml/precomp`) is computed in the query
WITH ForumMembershipPerCountry AS (
    SELECT fm.ForumId, count(*) AS numberOfMembers, City.PartOfCountryId AS CountryId
      FROM Forum_hasMember_Person fm
      JOIN Person ON Person.id = fm.PersonId
      JOIN City ON City.id = Person.LocationCityId
     GROUP BY City.PartOfCountryId, fm.ForumId
), Top100 AS MATERIALIZED (
    SELECT Forum.id AS id, max(numberOfMembers) AS maxNumberOfMembers
      FROM ForumMembershipPerCountry f JOIN Forum ON Forum.id = f.ForumId
     WHERE Forum.creationDate > :date
     GROUP BY Forum.id
     ORDER BY maxNumberOfMembers DESC, Forum.id
     LIMIT 100
), Members AS MATERIALIZED (
    SELECT DISTINCT fm.PersonId AS id FROM Top100 t JOIN Forum_hasMember_Person fm ON fm.ForumId = t.id
)
SELECT au.id, au.firstName, au.lastName, au.creationDate, count(m.MessageId) AS messageCount
  FROM Members
  JOIN Person au ON au.id = Members.id
  LEFT JOIN Message m ON m.CreatorPersonId = au.id AND m.ContainerForumId IN (SELECT id FROM Top100)
 GROUP BY au.id, au.firstName, au.lastName, au.creationDate
 ORDER BY messageCount DESC, au.id
 LIMIT 100
