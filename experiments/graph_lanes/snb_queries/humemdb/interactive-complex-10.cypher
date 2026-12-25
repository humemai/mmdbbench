// From ldbc_snb_interactive_v1_impls cypher/queries (Apache-2.0, see ../NOTICE.txt), changed.
// rewrite: no `datetime()`, so the birthday's month and day come from the epoch milliseconds by integer arithmetic; no list comprehension: the posts with a common tag are counted by a second `OPTIONAL MATCH`
// Q10. Friend recommendation
MATCH (person:Person {id: $personId})-[:KNOWS*2..2]-(friend),
       (friend)-[:IS_LOCATED_IN]->(city:City)
WHERE NOT friend=person AND
      NOT (friend)-[:KNOWS]-(person)
WITH person, city, friend, friend.birthday / 86400000 + 719468 AS z
WITH person, city, friend, z - (z / 146097) * 146097 AS doe
WITH person, city, friend, doe, (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365 AS yoe
WITH person, city, friend, doe - (365 * yoe + yoe / 4 - yoe / 100) AS doy
WITH person, city, friend, doy, (5 * doy + 2) / 153 AS mp
WITH person, city, friend, doy - (153 * mp + 2) / 5 + 1 AS day, CASE WHEN mp < 10 THEN mp + 3 ELSE mp - 9 END AS month
WHERE (month=$month AND day>=21) OR
        (month=($month%12)+1 AND day<22)
WITH DISTINCT friend, city, person
OPTIONAL MATCH (friend)<-[:HAS_CREATOR]-(post:Post)
OPTIONAL MATCH (post)-[:HAS_TAG]->(t:Tag)<-[:HAS_INTEREST]-(person)
WITH friend, city, post, count(t) AS hits
WITH friend, city, count(post) AS postCount, sum(CASE WHEN hits > 0 THEN 1 ELSE 0 END) AS commonPostCount
RETURN friend.id AS personId,
       friend.firstName AS personFirstName,
       friend.lastName AS personLastName,
       commonPostCount - (postCount - commonPostCount) AS commonInterestScore,
       friend.gender AS personGender,
       city.name AS personCityName
ORDER BY commonInterestScore DESC, personId ASC
LIMIT 10
