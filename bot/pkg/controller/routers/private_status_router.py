"""The user blocks or unblocks the bot: Telegram sends my_chat_member in the private chat. Kept in users.blocked_at
for the admin numbers (pkg/repository/stats_repository.py): the people the bot can still reach. When and after
what they left: pkg/service/departures.py."""
from aiogram import F, Router
from aiogram.types import ChatMemberUpdated

from pkg.service import departures
from pkg.system.logger import logger


def private_status_router() -> Router:
    router = Router()

    @router.my_chat_member(F.chat.type == 'private')
    async def private_status_changed(event: ChatMemberUpdated):
        blocked = event.new_chat_member.status == 'kicked'
        try:
            if blocked:
                await departures.blocked(event.chat.id, event.chat.username)
            else:
                await departures.returned(event.chat.id)
        except Exception as e:
            logger.error(e, 'Private status: cannot save', event.chat.id, blocked)

    return router
