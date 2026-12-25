-- rewrite: the official Umbra SQL ported to SQLite (the same text)
WITH PersonWithInterest AS (
    SELECT pt.PersonId FROM Person_hasInterest_Tag pt JOIN Tag t ON pt.TagId = t.id WHERE t.name = :tag
), FriendsOfInterested AS MATERIALIZED (
    SELECT k.Person1Id AS InterestedId, k.Person2Id AS FriendId FROM PersonWithInterest p JOIN Person_knows_Person k ON p.PersonId = k.Person1Id
)
SELECT k1.InterestedId, k2.InterestedId, count(k1.FriendId) AS mutualFriendCount
  FROM FriendsOfInterested k1 JOIN FriendsOfInterested k2 ON k1.FriendId = k2.FriendId
 WHERE k1.InterestedId != k2.InterestedId
   AND NOT EXISTS (SELECT 1 FROM Person_knows_Person k3 WHERE k3.Person1Id = k2.InterestedId AND k3.Person2Id = k1.InterestedId)
 GROUP BY k1.InterestedId, k2.InterestedId
 ORDER BY mutualFriendCount DESC, k1.InterestedId, k2.InterestedId
 LIMIT 20
