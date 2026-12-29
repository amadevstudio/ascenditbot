-- migrate:up

-- A free group is up to 1000 members (pkg/service/group_size.py). members_checked_at: when its size was last asked;
-- over_free_until: found bigger on the free tariff, until then the bot still works in it.
alter table moderated_chats add column members_checked_at timestamp;
alter table moderated_chats add column over_free_until timestamp;


-- migrate:down

alter table moderated_chats drop column over_free_until;
alter table moderated_chats drop column members_checked_at;
