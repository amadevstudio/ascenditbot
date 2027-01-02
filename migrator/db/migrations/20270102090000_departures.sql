-- migrate:up

-- Who left and when (pkg/service/departures.py): a person blocked the bot, or a group took its rights away or
-- removed it. What came right before is the name of the step or of the bot's message, never its text.
create table departures (
    id bigserial primary key,
    -- blocked | rights_lost | removed
    kind varchar(16) not null,
    -- event (Telegram said so at once) | refusal (found when the bot wrote to them)
    found_by varchar(16) not null,
    -- The person, or the owner of the group
    user_id bigint references users (id) on delete cascade,
    moderated_chat_id bigint references moderated_chats (id) on delete set null,
    happened_at timestamp not null default localtimestamp,
    last_action varchar(32),
    last_action_at timestamp,
    last_notice varchar(32),
    last_notice_at timestamp,
    -- Unblocked the bot, or gave the rights back
    returned_at timestamp
);

create index departures_user_id_idx on departures (user_id);
create index departures_moderated_chat_id_idx on departures (moderated_chat_id);


-- migrate:down

drop table departures;
