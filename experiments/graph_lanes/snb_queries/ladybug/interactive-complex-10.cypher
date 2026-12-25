// From ldbc_snb_interactive_v1_impls cypher/queries (Apache-2.0, see ../NOTICE.txt), changed.
// rewrite: `epoch_ms` and `date_part` for `datetime()`, and the list predicate over posts is an `EXISTS` per post
MATCH (person:Person {id: $personId})-[:KNOWS*2..2]-(friend),
       (friend)-[:IS_LOCATED_IN]->(city:City)
WHERE NOT friend=person AND
      NOT (friend)-[:KNOWS]-(person)
WITH person, city, friend, epoch_ms(friend.birthday) AS birthday
WHERE (date_part('month', birthday) = $month AND date_part('day', birthday) >= 21) OR
      (date_part('month', birthday) = ($month % 12) + 1 AND date_part('day', birthday) < 22)
WITH DISTINCT friend, city, person
OPTIONAL MATCH (friend)<-[:HAS_CREATOR]-(post:Post)
WITH friend, city, post,
     CASE WHEN post IS NULL THEN 0
          WHEN EXISTS { MATCH (post)-[:HAS_TAG]->(:Tag)<-[:HAS_INTEREST]-(person) } THEN 1
          ELSE 0 END AS common
WITH friend, city, count(post) AS postCount, sum(common) AS commonPostCount
RETURN friend.id AS personId,
       friend.firstName AS personFirstName,
       friend.lastName AS personLastName,
       commonPostCount - (postCount - commonPostCount) AS commonInterestScore,
       friend.gender AS personGender,
       city.name AS personCityName
ORDER BY commonInterestScore DESC, personId ASC
LIMIT 10
