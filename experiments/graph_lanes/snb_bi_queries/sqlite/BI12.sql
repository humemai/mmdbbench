-- rewrite: the official Umbra SQL ported to SQLite: the list parameter is a JSON array
WITH person_w_posts AS (
    SELECT Person.id, count(m.MessageId) AS messageCount
      FROM Person
      LEFT JOIN Message m
        ON Person.id = m.CreatorPersonId
       AND m.content IS NOT NULL
       AND m.length < :lengthThreshold
       AND m.creationDate > :startDate
       AND m.RootPostLanguage IN (SELECT value FROM json_each(:languages))
     GROUP BY Person.id
)
SELECT messageCount, count(*) AS personCount FROM person_w_posts GROUP BY messageCount ORDER BY personCount DESC, messageCount DESC
