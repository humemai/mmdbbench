-- From ldbc_snb_interactive_v1_impls postgres/queries (Apache-2.0, see ../NOTICE.txt), ported to SQLite.
-- rewrite: the date interval is the integer `:endDate`
select t_name, count(*) as postCount
from tag, message, message_tag recent, knows
where m_messageid = mt_messageid and mt_tagid = t_tagid and m_creatorid = k_person2id and m_c_replyof is null
  and k_person1id = :personId and m_creationdate >= :startDate and m_creationdate < :endDate
  and not exists (select * from
      (select distinct mt_tagid from message, message_tag, knows
       where k_person1id = :personId and k_person2id = m_creatorid and m_c_replyof is null and mt_messageid = m_messageid and m_creationdate < :startDate) tags
    where tags.mt_tagid = recent.mt_tagid)
group by t_name
order by postCount desc, t_name asc
limit 10
