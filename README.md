# Ascendit Bot

A Telegram bot that decides who may write in a group: a whitelist, access by request, or paid access.

**[Open the bot](https://t.me/ascenditbot?start=src_github)** · [Website](https://amadevstudio.github.io/ascenditbot/) · [Setup guide](https://t.me/ascendit_channel/21) · [Инструкция на русском](https://t.me/ascendit_channel/13)

- **Whitelist.** Only the people you allow can write. Everyone else's messages are deleted, and the sender is muted for as long as you set.
- **Links by access.** Everyone can talk, but links and reposts from channels need your permission. Made for classifieds and city chats.
- **Requests and paid access.** A newcomer asks for access or pays you directly for a term: your own link, CryptoBot, YooMoney or Tribute. The bot takes no commission, and access ends on its own.
- **Posting limits**, for example one ad a day. An album counts as one post.
- **Topics.** In a forum group you choose which topics are protected and which are free.

One group is free. The bot speaks English and Russian.

The rest of this page is for developers.

## Setup

- `touch env/.env.local` and set variables:
  - *TELEGRAM_BOT_TOKEN*
  - *TELEGRAM_ADMIN_GROUP_ID*
  - optional: *TELEGRAM_API_ID* and *TELEGRAM_API_HASH* from https://my.telegram.org (API development tools):
    the bot then asks Telegram (MTProto) about groups' topics by id, finds topics in a group's history and keeps
    their names current. Without them topics are learned from messages only.
- `docker compose build`
- `docker compose up`
- `docker compose run migrator -e POSTGRES_URL up`
- If necessary, `sudo chmod u+x scripts/own_project.sh && ./scripts/own_project.sh`

Additional steps for production:
- Create administrator user and perform all steps from him
- Set additional variables:
  - *ENVIRONMENT=production*
  - *POSTGRES_PASSWORD*
  - *POSTGRES_URL="postgres://${POSTGRES_USER}:${POSTGRES_PASSWORD}@${POSTGRES_SERVER}:${POSTGRES_PORT}/${POSTGRES_DB}?sslmode=disable"*
  - *REDIS_PASSWORD*
- Use docker compose command with prod file: `docker compose -f docker-compose.yml -f docker-compose.prod.yml build`
- And run in background `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d`

### Pycharm
- Set bot folder: RClick on ./bot -> Mark directory as -> Mark as Sources Root
- For Community version you can use local packages environment for packages mapping:
  - `cd bot && python -m venv venv`
  - In Pycharm set Python Interpreter as existing Virtual Environment using venv
  - `source venv/bin/activate`
  - `python -m pip install virtualenv`
  - `deactivate`

### ~~Fast developing~~
<details>
  <summary>Deprecated due to the addition of auto-reload</summary>
  Run compose and stop the bot container<br>
  <code>docker compose up</code><br>
  Then in new terminal run<br>
  <code>docker compose stop -t 1 bot && docker compose run --rm -p 3000:3000 bot</code><br>  
  Works like a ⚡️
</details>

### After generate files using Docker
<details>
  <summary>Required depending on environment</summary>
  Because Docker may run as root, you may need to take ownership of the project files after they are created from containers.<br>
  For example, when creating a new migration with migrator.<br>
  To do so, use  
  <code>./scripts/own_project.sh</code>
</details>

## Tests
`./scripts/test.sh` runs the bot with a fake Telegram against a throwaway database and Redis
(Docker only, no secrets). How it works and how to add a case: [bot/tests/README.md](bot/tests/README.md).

## Migrations
Using [dbmate](https://github.com/amacneil/dbmate)
as migration engine.

Create new migration with  
`docker compose run migrator -e POSTGRES_URL new create_users_table`  
Migrate with  
`docker compose run migrator -e POSTGRES_URL migrate`  
View help and rest of the commands with  
`docker compose run migrator --help`

Commit `migrator/db/schema.sql` together with migrations after running dbmate locally or in a controlled development environment. Production should apply migrations without writing schema dumps back into the server checkout.

Don't forget to own the project if necessary.
