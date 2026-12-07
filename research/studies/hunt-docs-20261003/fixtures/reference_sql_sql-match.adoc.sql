CREATE VERTEX TYPE Person
;;
CREATE EDGE TYPE Friend
;;
CREATE EDGE TYPE FriendOf
;;
CREATE EDGE TYPE Parent
;;
CREATE EDGE TYPE LivesIn
;;
CREATE EDGE TYPE BelongsTo
;;
CREATE VERTEX Person SET name='John', surname='Smith'
;;
CREATE VERTEX Person SET name='John', surname='Doe'
;;
CREATE VERTEX Person SET name='Frank', surname='Hermier'
;;
CREATE VERTEX Person SET name='Jenny', surname='Rose'
;;
CREATE VERTEX Person SET name='Joe', surname='Black'
;;
CREATE EDGE Friend FROM (SELECT FROM Person WHERE name='John' AND surname='Smith') TO (SELECT FROM Person WHERE name='John' AND surname='Doe')
;;
CREATE EDGE Friend FROM (SELECT FROM Person WHERE name='John' AND surname='Doe') TO (SELECT FROM Person WHERE name='Frank')
;;
CREATE EDGE Friend FROM (SELECT FROM Person WHERE name='John' AND surname='Doe') TO (SELECT FROM Person WHERE name='Jenny')
;;
CREATE EDGE Friend FROM (SELECT FROM Person WHERE name='Joe') TO (SELECT FROM Person WHERE name='Jenny')
