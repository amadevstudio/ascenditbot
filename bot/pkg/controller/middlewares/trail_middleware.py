from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware

from framework.system import telegram_types
from pkg.service import departures, trail
from pkg.system.logger import logger


class TrailMiddleware(BaseMiddleware):
    """Remembers the last step a person made in the private chat, for the journal of those who leave, and takes
    the "blocked" mark off: whoever writes has not blocked the bot."""

    async def __call__(
            self, handler: Callable[[telegram_types.Message, Dict[str, Any]], Awaitable[Any]],
            entity: telegram_types.Message | telegram_types.CallbackQuery,
            data: dict[str, Any]):
        message = entity if isinstance(entity, telegram_types.Message) else entity.message
        if message is not None and message.chat.type == 'private':
            try:
                trail.did(message.chat.id, entity)
                await departures.returned(message.chat.id)
            except Exception as e:
                logger.error(e, 'Trail: cannot remember the step', message.chat.id)
        return await handler(entity, data)
