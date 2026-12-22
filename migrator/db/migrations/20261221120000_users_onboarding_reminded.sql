-- migrate:up

-- When the bot reminded a newcomer with no group to connect one (pkg/service/onboarding.py); null until then.
-- Once per person; set at once for who came by a link to write in someone's group.
alter table users add column onboarding_reminded_at timestamp;


-- migrate:down

alter table users drop column onboarding_reminded_at;
