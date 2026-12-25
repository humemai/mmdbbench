// rewrite: LadybugDB has no second label on a node (`Message` is `Post:Comment`); `date_part` for `.year`, `label()` for the label test
MATCH (message:Post:Comment)
WHERE message.creationDate < $datetime
WITH count(*) AS total
MATCH (message:Post:Comment)
WHERE message.creationDate < $datetime AND message.content IS NOT NULL
WITH
  total,
  date_part('year', message.creationDate) AS year,
  label(message) = 'Comment' AS isComment,
  CASE WHEN message.length < 40 THEN 0 WHEN message.length < 80 THEN 1 WHEN message.length < 160 THEN 2 ELSE 3 END AS lengthCategory,
  message
WITH total, year, isComment, lengthCategory, count(*) AS messageCount, sum(message.length) AS sumMessageLength
RETURN
  year, isComment, lengthCategory, messageCount,
  CAST(sumMessageLength AS DOUBLE) / messageCount AS averageMessageLength,
  sumMessageLength,
  CAST(messageCount AS DOUBLE) / total AS percentageOfMessages
ORDER BY year DESC, isComment ASC, lengthCategory ASC
