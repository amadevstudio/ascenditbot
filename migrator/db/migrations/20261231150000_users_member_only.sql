-- migrate:up

-- Someone who came by t.me/<bot>?start=j_<group> to ask or pay to write in another's group, not to set up
-- their own. Cleared when they open a plain /start or connect a group.
alter table users add column member_only boolean not null default false;

-- Backfill: users whose onboarding_reminded_at was stamped on the spot when opening j_<group> and who have
-- never connected a group of their own.
update users as u
set member_only = true,
    onboarding_reminded_at = null
where u.onboarding_reminded_at is not null
  and u.onboarding_reminded_at - u.created_at < interval '1 minute'
  and not exists (select 1 from user_moderated_chat_connections as c where c.user_id = u.id);


-- migrate:down

alter table users drop column member_only;
