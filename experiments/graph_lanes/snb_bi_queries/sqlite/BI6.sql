-- rewrite: the official Umbra SQL ported to SQLite: its precomputed view `PopularityScoreQ06` (`dml/precomp`) is computed in the query for the likers it needs
WITH poster_w_liker AS MATERIALIZED (
    SELECT DISTINCT m.CreatorPersonId AS person1id, l.PersonId AS person2id
      FROM Tag
      JOIN Message_hasTag_Tag mt ON mt.TagId = Tag.id
      JOIN Message m ON m.MessageId = mt.MessageId
      LEFT JOIN Person_likes_Message l ON l.MessageId = m.MessageId
     WHERE Tag.name = :tag
), popularity AS MATERIALIZED (
    SELECT m.CreatorPersonId AS person2id, count(*) AS score
      FROM (SELECT DISTINCT person2id FROM poster_w_liker) p
      JOIN Message m ON m.CreatorPersonId = p.person2id
      JOIN Person_likes_Message l ON l.MessageId = m.MessageId
     GROUP BY m.CreatorPersonId
)
SELECT pl.person1id, sum(coalesce(ps.score, 0)) AS authorityScore
  FROM poster_w_liker pl LEFT JOIN popularity ps ON ps.person2id = pl.person2id
 GROUP BY pl.person1id
 ORDER BY authorityScore DESC, pl.person1id
 LIMIT 100
