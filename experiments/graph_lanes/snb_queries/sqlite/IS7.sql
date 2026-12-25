-- From ldbc_snb_interactive_v1_impls postgres/queries (Apache-2.0, see ../NOTICE.txt), ported to SQLite.
-- rewrite: ids and times are integers (epoch milliseconds), so no timestamp casts
select p2.m_messageid, p2.m_content, p2.m_creationdate, p_personid, p_firstname, p_lastname,
  (case when exists (select 1 from knows where p1.m_creatorid = k_person1id and p2.m_creatorid = k_person2id) then 1 else 0 end)
from message p1, message p2, person
where p1.m_messageid = :messageId and p2.m_c_replyof = p1.m_messageid and p2.m_creatorid = p_personid
order by p2.m_creationdate desc, p2.m_creatorid asc
