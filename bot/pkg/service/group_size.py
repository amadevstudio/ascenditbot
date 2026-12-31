"""The free tariff covers one group of up to constants.free_members members.

Once a day the bot asks how big the free groups are. In a bigger one it works for constants.free_over_days more and
says so to its owner, then stops checking messages there until the group is smaller or a tariff is on. Groups that
are paused, or where the bot has no rights, are left alone: there is nothing to pay for."""
import datetime
import html

from aiogram import exceptions as telegram_exceptions

from framework.controller.message_tools import message_sender
from framework.repository.database_executor import databaseExecutor
from framework.system.bot_setup import bot
from lib.language import localization
from pkg.repository import tariff_repository
from pkg.repository.database_connection import Database
from pkg.service import onboarding
from pkg.service.chat import Chat
from pkg.service.user_storage import UserStorage
from pkg.system.logger import logger
from project import constants

db = Database()

# The group's owner in the bot; without one, whoever connected it first
_PAYER = """
    JOIN LATERAL (
        SELECT u.id AS user_id, u.service_id AS user_service_id, u.nickname, u.language_code, umcc.owner,
            COALESCE(utc.tariff_id, 0) AS tariff_id
        FROM user_moderated_chat_connections AS umcc
        INNER JOIN users AS u ON (u.id = umcc.user_id)
        LEFT JOIN user_tariff_connections AS utc ON (utc.user_id = u.id)
        WHERE umcc.moderated_chat_id = mc.id
        ORDER BY umcc.owner DESC, umcc.id
        LIMIT 1
    ) AS payer ON TRUE
"""


def free_until(chat: dict) -> datetime.datetime | None:
    """Until when the bot works for free in a group too big for it. A group kept in the user's state (JSON) has its
    dates as text."""
    until = chat.get('over_free_until')
    return datetime.datetime.fromisoformat(until) if isinstance(until, str) else until


def is_off(chat: dict) -> bool:
    """Too big for the free tariff, and the days given are over."""
    until = free_until(chat)
    return until is not None and until <= datetime.datetime.now()


async def round_() -> None:
    # A tariff is on: the size does not matter
    for chat in await databaseExecutor.run(db.fetchall, f"""
        SELECT mc.*, payer.* FROM moderated_chats AS mc {_PAYER}
        WHERE mc.over_free_until IS NOT NULL AND payer.tariff_id <> 0
    """) or []:
        await _fits(chat)

    for chat in await databaseExecutor.run(db.fetchall, f"""
        SELECT mc.*, payer.* FROM moderated_chats AS mc {_PAYER}
        WHERE mc.active AND payer.tariff_id = 0 AND (NOT mc.disabled OR mc.over_free_until IS NOT NULL)
            AND (mc.members_checked_at IS NULL OR mc.members_checked_at < LOCALTIMESTAMP - INTERVAL '23 hours')
        ORDER BY mc.id
    """) or []:
        try:
            await _check(chat)
        except Exception as e:
            logger.error(e, 'Group size: cannot check', chat['id'])


_TRANSIENT_TELEGRAM_ERRORS = (
    telegram_exceptions.TelegramNetworkError,
    telegram_exceptions.TelegramServerError,
    telegram_exceptions.TelegramRetryAfter,
)


async def _mark_checked(chat_id: int) -> None:
    """Stamp members_checked_at without overwriting moderated_chats.updated_at."""
    await databaseExecutor.run(
        db.execute_single_model,
        'UPDATE moderated_chats SET members_checked_at = LOCALTIMESTAMP WHERE id = %s',
        (chat_id,),
    )


async def _check(chat: dict) -> None:
    if await Chat.bot_rights_problem(chat['service_id']) is not None:
        await _mark_checked(chat['id'])
        return
    try:
        members = await bot.get_chat_member_count(int(chat['service_id']))
    except _TRANSIENT_TELEGRAM_ERRORS as e:
        logger.warning('Group size: Telegram did not say', chat['id'], e)
        return
    except telegram_exceptions.TelegramAPIError as e:
        await _mark_checked(chat['id'])
        logger.warning('Group size: Telegram did not say', chat['id'], e)
        return
    await _mark_checked(chat['id'])

    if members <= constants.free_members:
        if chat['over_free_until'] is not None:
            was_off = chat['disabled']
            await _fits(chat)
            if was_off and not (await Chat.find(chat['id']))['disabled']:
                await _tell(chat, 'back')
        return

    if chat['over_free_until'] is None:
        until = datetime.datetime.now() + datetime.timedelta(days=constants.free_over_days)
        await _set(chat['id'], over_free_until=until)
        await _tell(chat, 'over', members=members, date=until.strftime('%d.%m.%Y'))
        await onboarding.step(chat['user_service_id'], chat['nickname'], 'over_free',
                              f"{chat['name'] or ''}, {members}", anyone=True, group=chat['service_id'])
    elif is_off(chat) and not chat['disabled']:
        await _set(chat['id'], disabled=True)
        await _tell(chat, 'off', members=members)


async def _fits(chat: dict) -> None:
    await _set(chat['id'], over_free_until=None)
    if chat['owner']:
        # On, unless the tariff covers fewer groups
        tariff = (await tariff_repository.tariffs_model_hash())[chat['tariff_id']]
        await tariff_repository.update_user_moderated_chats(chat['user_id'], tariff['channels_count'])
    elif chat['disabled']:
        await _set(chat['id'], disabled=False)


async def _set(chat_id: int, **fields) -> None:
    await databaseExecutor.run(db.update_model, 'moderated_chats', {'id': chat_id, **fields})


async def _tell(chat: dict, key: str, **kwargs) -> None:
    language_code = chat['language_code']
    try:
        await message_sender(int(chat['user_service_id']), resending=True, message_structures=[{
            'type': 'text', 'parse_mode': 'HTML',
            'text': localization.get_message(
                ['group_size', key], language_code, chat_name=html.escape(chat['name'] or ''),
                limit=constants.free_members, **kwargs),
            'reply_markup': [] if key == 'back' else [[{
                'text': localization.get_message(['subscription', 'buttons', 'choose_tariff'], language_code),
                'callback_data': {'tp': 'tariffs'}}]]}])
        UserStorage.set_resend(int(chat['user_service_id']))
    except Exception as e:
        logger.warning('Group size: cannot tell the owner', chat['id'], e)
