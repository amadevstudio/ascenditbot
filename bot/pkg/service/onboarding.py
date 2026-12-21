"""A new person's first steps in the bot.

The bot's owners see each step of someone who registered in the last two weeks in the admin group (started, opened
the menu, opened "Add a group", connected a group, blocked the bot): with one or two newcomers a week, that is the
funnel, person by person. And a day after /start, whoever has no group yet gets one reminder with the button that
connects one."""
from aiogram import exceptions as telegram_exceptions
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from framework.repository.database_executor import databaseExecutor
from framework.repository.storage_connection import Storage
from framework.system.bot_setup import bot
from lib.language import localization
from pkg.repository import user_repository
from pkg.repository.database_connection import Database
from pkg.service.message_sender import MessageSender
from pkg.system.logger import logger
from project.i18n_owner_tools import ADD_TO_GROUP_URL

db = Database()

# Steps are told for people this new; each step once
_NEW_FOR_DAYS = 14
_STEP_TOLD_FOR_SECONDS = _NEW_FOR_DAYS * 24 * 3600

STEPS = {
    'start': "новый пользователь",
    'menu': "открыл меню",
    'add_chat': "открыл \"Добавить группу\"",
    'connected': "подключил группу",
    'paid_entry': "настроил платный вход",
    'first_sale': "впервые продал право писать",
    'tariffs': "открыл тарифы",
    'payment': "открыл оплату",
    'reminded': "получил напоминание подключить группу",
    'blocked': "заблокировал бота",
}

SUPPORT_URL = 'https://t.me/ascendit_channel?direct'


def who(service_id: int | str, username: str | None) -> str:
    return f"@{username}" if username else f"id {service_id}"


async def step(service_id: int | str, username: str | None, name: str, detail: str = '', anyone: bool = False) -> None:
    """Tells the admin group that a new person made this step (once per step), or, with `anyone`, whoever made it:
    the steps to money are rare enough to hear of each. Never fails the caller."""
    try:
        user = await databaseExecutor.run(db.fetchone, f"""
            SELECT id FROM users
            WHERE service_id = %s AND (%s::boolean OR created_at > LOCALTIMESTAMP - INTERVAL '{_NEW_FOR_DAYS} days')
        """, (str(service_id), anyone))
        if user is None:
            return
        if not Storage().connection.set(f"onboarding:{service_id}:{name}", 1, nx=True, ex=_STEP_TOLD_FOR_SECONDS):
            return
        await MessageSender.notify_admins(
            f"👤 {who(service_id, username)}: {STEPS[name]}" + (f", {detail}" if detail else ''))
    except Exception as e:
        logger.error(e, 'Onboarding: cannot tell the step', service_id, name)


def add_to_group_markup(language_code: str | None) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=localization.get_message(['add_chat', 'add_to_group_button'], language_code),
                              url=ADD_TO_GROUP_URL)],
        [InlineKeyboardButton(text=localization.get_message(['help', 'contact_button'], language_code),
                              url=SUPPORT_URL)]])


async def no_reminder(service_id: int | str) -> None:
    """Someone who came to write in another's group: "connect your group" is not for them."""
    await databaseExecutor.run(db.execute_single_model, """
        UPDATE users SET onboarding_reminded_at = LOCALTIMESTAMP
        WHERE service_id = %s AND onboarding_reminded_at IS NULL
    """, (str(service_id),))


async def reminder_round() -> None:
    """Once, a day to three after /start: no group connected and the bot not blocked. The row is marked before
    the message goes, so a failed send is not retried every hour."""
    users = await databaseExecutor.run(db.fetchall, """
        UPDATE users SET onboarding_reminded_at = LOCALTIMESTAMP
        WHERE id IN (
            SELECT u.id FROM users AS u
            WHERE u.created_at < LOCALTIMESTAMP - INTERVAL '1 day'
              AND u.created_at > LOCALTIMESTAMP - INTERVAL '3 days'
              AND u.onboarding_reminded_at IS NULL AND u.blocked_at IS NULL
              AND NOT EXISTS (SELECT 1 FROM user_moderated_chat_connections AS c WHERE c.user_id = u.id)
        ) AND onboarding_reminded_at IS NULL
        RETURNING service_id, language_code
    """)
    for user in users or []:
        try:
            await bot.send_message(
                int(user['service_id']), localization.get_message(['onboarding', 'reminder'], user['language_code']),
                parse_mode='HTML', reply_markup=add_to_group_markup(user['language_code']))
        except telegram_exceptions.TelegramForbiddenError:
            await user_repository.set_blocked(user['service_id'], True)
            continue
        except telegram_exceptions.TelegramBadRequest as e:
            logger.warning('Onboarding: cannot remind', user['service_id'], e)
            continue
        await step(user['service_id'], None, 'reminded')
