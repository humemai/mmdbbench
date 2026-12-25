-- From ldbc_snb_interactive_v1_impls postgres/queries (Apache-2.0, see ../NOTICE.txt), ported to SQLite.
-- rewrite: ids and times are integers (epoch milliseconds), so no timestamp casts
select p_personid, p_firstname, p_lastname from message, person where m_messageid = :messageId and m_creatorid = p_personid
