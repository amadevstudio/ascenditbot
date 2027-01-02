"""The journal of those who left (departures): see pkg/service/departures.py."""
import datetime

from framework.repository.database_executor import databaseExecutor
from pkg.repository.database_connection import Database

db = Database()


async def add(kind: str, found_by: str, user_id: int | None, chat_id: int | None, action: str | None,
              action_at: datetime.datetime | None, notice: str | None, notice_at: datetime.datetime | None) -> None:
    await databaseExecutor.run(db.execute_single_model, """
        INSERT INTO departures (kind, found_by, user_id, moderated_chat_id, last_action, last_action_at,
            last_notice, last_notice_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    """, (kind, found_by, user_id, chat_id, action, action_at, notice, notice_at))


async def person_returned(user_id: int) -> None:
    await databaseExecutor.run(db.execute_single_model, """
        UPDATE departures SET returned_at = LOCALTIMESTAMP
        WHERE user_id = %s AND kind = 'blocked' AND returned_at IS NULL
    """, (user_id,))


async def group_returned(chat_service_id: str) -> None:
    await databaseExecutor.run(db.execute_single_model, """
        UPDATE departures SET returned_at = LOCALTIMESTAMP
        WHERE moderated_chat_id = (SELECT id FROM moderated_chats WHERE service_id = %s)
            AND kind <> 'blocked' AND returned_at IS NULL
    """, (chat_service_id,))
