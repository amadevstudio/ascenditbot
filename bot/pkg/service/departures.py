"""Who leaves, when and after what.

A person blocks the bot: Telegram says so at once; if the bot missed it, the first message Telegram refuses says
it. A group takes the bot's rights away or removes it. Each is a row of `departures` with the last step and the
last message before it. The bot's owners hear of a newcomer who left and of the owner of a working group: its
requests for access then reach nobody."""
import datetime

from pkg.repository import chat_repository, departure_repository, user_repository
from pkg.service import onboarding, trail
from pkg.system.logger import logger

# What the admin group reads; a step not listed here is shown by its name in the code
_ACTIONS = {
    '/start': "старт", '/start j': "страница доступа в группу", '/menu': "меню", 'menu': "меню", 'text': "текст",
    'attachment': "вложение", '/my_chats': "мои группы", 'my_chats': "мои группы", 'chat': "страница группы",
    '/add_chat': "добавить группу", 'add_chat': "добавить группу", '/subscription': "тарифы", 'tariffs': "тарифы",
    'subscription': "тарифы", 'change_tariff': "выбор тарифа", 'fund': "оплата", 'fund_amount': "оплата",
    'fund_currency': "оплата", '/help': "справка", 'help': "справка", '/settings': "настройки", 'settings': "настройки",
    '/access': "мои доступы", '/stats': "статистика", 'chat_whitelist': "белый список", 'chat_access': "посторонние",
    'acc_mode': "посторонние", 'jo': "страница доступа в группу", 'jp': "выбор срока доступа",
    'js': "заявка на доступ", 'jr': "напоминание владельцу группы", 'jc': "отмена заявки", 'ar': "одобрение заявки",
    'aj': "отказ по заявке",
}
_NOTICES = {
    'reminder': "напоминание подключить группу", 'outsider': "оповещение о постороннем", 'expiry': "конец срока доступа",
    'request': "заявка на доступ", 'decision': "ответ на заявку", 'sale': "продажа доступа", 'tariff': "тариф",
    'bonus': "бонус за подписку", 'group_size': "размер группы", 'group': "подключение группы", 'provider': "оплата в группе",
}


async def blocked(service_id: int | str, username: str | None = None, found_by: str = 'event') -> None:
    """Counted once: the event and a refusal may both come."""
    user = await user_repository.mark_blocked(str(service_id))
    if user is None:
        return
    before = trail.last(service_id)
    await _journal('blocked', found_by, user['id'], None, before)
    groups = [chat['name'] or chat['service_id'] for chat in await chat_repository.owner_working_chats(user['id'])]
    details = [_after(user['created_at']), _last_step(before), f"группы: {', '.join(groups)}" if groups else None]
    await onboarding.step(service_id, username or user['nickname'], 'blocked', ', '.join(filter(None, details)),
                          anyone=bool(groups))


async def returned(service_id: int | str) -> None:
    """Unblocked the bot, or wrote to it: whoever writes has not blocked it."""
    user = await user_repository.mark_unblocked(str(service_id))
    if user is not None:
        await departure_repository.person_returned(user['id'])


async def group_lost(kind: str, chat_id: int, owner: dict | None) -> None:
    await _journal(kind, 'event', owner['id'] if owner else None, chat_id,
                   trail.last(owner['service_id']) if owner else {})


async def group_back(chat_service_id: int) -> None:
    await departure_repository.group_returned(str(chat_service_id))


async def _journal(kind: str, found_by: str, user_id: int | None, chat_id: int | None, before: dict) -> None:
    try:
        await departure_repository.add(kind, found_by, user_id, chat_id, before.get('action'), before.get('action_at'),
                                       before.get('notice'), before.get('notice_at'))
    except Exception as e:
        logger.error(e, 'Departures: cannot write down', kind, user_id, chat_id)


def _after(since: datetime.datetime) -> str:
    minutes = int((datetime.datetime.now() - since).total_seconds() // 60)
    if minutes < 120:
        return f"через {max(minutes, 1)} мин."
    return f"через {minutes // 60} ч." if minutes < 48 * 60 else f"через {minutes // 1440} дн."


def _last_step(before: dict) -> str | None:
    """What came last: their own step or the bot's message."""
    action, notice = before.get('action'), before.get('notice')
    if notice and (not action or before['notice_at'] > before['action_at']):
        return f"после сообщения бота: {_NOTICES.get(notice, notice)}"
    return f"последнее действие: {_ACTIONS.get(action, action)}" if action else None
