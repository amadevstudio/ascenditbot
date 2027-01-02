"""Messages the bot sends people on its own (alerts, requests, reminders, notices), outside the menu: one place that
knows who has blocked it. They are not written to until they come back; a refusal marks them at once."""
from aiogram.types import InlineKeyboardMarkup

from framework.controller.message_tools import message_sender
from framework.system import telegram_exceptions
from framework.system.bot_setup import bot
from pkg.repository import user_repository
from pkg.service import departures, trail
from pkg.service.user_storage import UserStorage
from pkg.system.logger import logger


async def write(service_id: int | str, notice: str, text: str, markup: InlineKeyboardMarkup | None = None) -> bool:
    """Whether it has reached them. `notice`: what it is about, for the journal of those who left."""
    if await user_repository.is_blocked(str(service_id)):
        return False
    try:
        await bot.send_message(int(service_id), text, parse_mode='HTML', reply_markup=markup,
                               disable_web_page_preview=True)
    except telegram_exceptions.TelegramForbiddenError:
        await departures.blocked(service_id, found_by='refusal')
        return False
    except telegram_exceptions.TelegramBadRequest as e:
        logger.warning('Cannot write to', service_id, notice, e)
        return False
    trail.noticed(service_id, notice)
    # The next screen of the menu is a new message below this one, not an edit of an older one
    UserStorage.set_resend(int(service_id))
    return True


async def write_page(service_id: int | str, notice: str, message_structures: list) -> None:
    """The same for a message made of the menu's structures; the menu's sender marks a refusal itself."""
    if await user_repository.is_blocked(str(service_id)):
        return
    await message_sender(int(service_id), resending=True, message_structures=message_structures)
    if await user_repository.is_blocked(str(service_id)):
        return
    trail.noticed(service_id, notice)
    UserStorage.set_resend(int(service_id))
