"""The command menus of the bot (setMyCommands), set on every start so that the code is the one place they live:
in private for everyone (/stats among them: a group owner's numbers), in groups for their admins (/allow, /deny,
/settings). /usersCount, the bot owner's habit from yourcast, does the same as /stats and stays out of the menus."""
from aiogram import Bot
from aiogram.types import BotCommand, BotCommandScope, BotCommandScopeAllChatAdministrators, \
    BotCommandScopeAllPrivateChats, BotCommandScopeDefault

from lib.language import localization
from pkg.system.logger import logger

PRIVATE = ['menu', 'my_chats', 'stats', 'add_chat', 'subscription', 'settings', 'access', 'help']
GROUP = ['allow', 'deny', 'settings']

# The menu in English for every language but Russian
LANGUAGES = [None, 'ru']


def commands(kind: str, names: list[str], language_code: str | None) -> list[BotCommand]:
    return [BotCommand(command=name, description=localization.get_message(
        ['commands', kind, name], language_code or 'en')) for name in names]


async def _set(bot: Bot, scope: BotCommandScope, build) -> None:
    for language_code in LANGUAGES:
        await bot.set_my_commands(build(language_code), scope=scope, language_code=language_code)


async def _set_profile(bot: Bot) -> None:
    """What people see before /start: the bot's page (short description, also sent with a shared link to the bot)
    and the empty chat (description). Written only when changed: Telegram allows few changes a day."""
    for language_code in LANGUAGES:
        def text(key: str) -> str:
            return localization.get_message(['profile', key], language_code or 'en')

        about = (await bot.get_my_short_description(language_code=language_code)).short_description
        if about != text('about'):
            await bot.set_my_short_description(text('about'), language_code=language_code)
        description = (await bot.get_my_description(language_code=language_code)).description
        if description != text('description'):
            await bot.set_my_description(text('description'), language_code=language_code)


async def set_bot_commands(bot: Bot) -> None:
    try:
        await _set_profile(bot)
    except Exception as e:
        logger.error('Cannot set the profile', e)
    try:
        await _set(bot, BotCommandScopeAllPrivateChats(), lambda lang: commands('private', PRIVATE, lang))
        # No menu by default (it was set in BotFather once), so members of groups see none: the group commands
        # are for admins and are ignored from others
        for language_code in LANGUAGES:
            await bot.delete_my_commands(scope=BotCommandScopeDefault(), language_code=language_code)
        await _set(bot, BotCommandScopeAllChatAdministrators(), lambda lang: commands('group', GROUP, lang))
    except Exception as e:
        # A menu is a convenience: the bot works without it
        logger.error('Cannot set the command menus', e)
