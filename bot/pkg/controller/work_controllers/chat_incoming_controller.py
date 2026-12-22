import datetime
import time

from aiogram.enums import ContentType
from aiogram.types import EphemeralMessageParameters

from framework.system import telegram_types, telegram_exceptions
from framework.system.bot_setup import bot
from lib.language import localization
from pkg.repository import allowed_user_repository, chat_repository
from pkg.service import access
from pkg.service.chat import Chat
from pkg.service.allowed_user import full_name
from pkg.service.member_alerts import MemberAlerts
from pkg.service import ads, post_limit, topics
from pkg.service.post_limit import PostLimit
from pkg.service.tariff import Tariff
from pkg.system.logger import logger

# One notice per member per chat at most this often, so a flood of messages does not become a flood of notices
_NOTICE_INTERVAL_SECONDS = 600
_last_notice: dict[tuple[int, int, str], float] = {}
_TELEGRAM_SERVICE_ID = 777000
# What a member posts. Everything else (joins, pins, boosts, video chats, a changed timer...) is Telegram's own
# message about the group: never removed. A type this aiogram does not know yet is taken for a post
_POSTS = {
    ContentType.UNKNOWN, ContentType.TEXT, ContentType.ANIMATION, ContentType.AUDIO, ContentType.DOCUMENT,
    ContentType.LIVE_PHOTO, ContentType.PAID_MEDIA, ContentType.PHOTO, ContentType.STICKER, ContentType.STORY,
    ContentType.VIDEO, ContentType.VIDEO_NOTE, ContentType.VOICE, ContentType.CHECKLIST, ContentType.CONTACT,
    ContentType.DICE, ContentType.GAME, ContentType.POLL, ContentType.VENUE, ContentType.LOCATION,
    ContentType.INVOICE, ContentType.GIVEAWAY, ContentType.RICH_MESSAGE}


async def incoming_chat_message(message: telegram_types.Message, edited: bool = False):
    """A new message in a group, or an edit of an old one (edited): an edit by someone who may not write now (an
    access that has ended, an outsider's old message) goes as a new message would, but without the mute, the
    owner's alert and the posting limit: it is not a new post."""
    if message.from_user is None:
        logger.warning("Incoming chat message has no sender")
        return

    # A topic created, renamed, closed or reopened: remembered for the topics page (by an anonymous admin too, who
    # writes as a bot), never removed
    if message.chat.is_forum and topics.is_service(message):
        chat_data = await Chat.find_by({'service_id': str(message.chat.id)})
        if chat_data is not None:
            await topics.seen(chat_data['id'], message)
        return

    # Someone writing as a channel (from Channel_Bot): the whitelist is for them too, see _as_channel
    channel = message.sender_chat if message.sender_chat is not None \
        and message.sender_chat.type == 'channel' and not message.is_automatic_forward else None

    # Messages of bots, of anonymous admins (GroupAnonymousBot) and the posts a linked channel forwards to its
    # discussion group (sent by 777000, "Telegram") stay
    if channel is None and (message.from_user.is_bot or message.is_automatic_forward
                            or message.from_user.id == _TELEGRAM_SERVICE_ID):
        return

    if message.content_type not in _POSTS:
        return

    # Before anything is awaited: the other photos of an album are handled at the same time as this one
    is_ad = ads.is_ad(message)

    chat_service_id: int = message.chat.id
    sender = message.from_user

    # Validate chat: unknown, over the tariff limit, or paused by the owner
    chat_data = await Chat.find_by({'service_id': str(chat_service_id)})
    if chat_data is None:
        return
    # The topic is remembered even while the group is paused, so that the topics page lists it
    topic = await topics.seen(chat_data['id'], message)
    if chat_data['disabled'] or not chat_data['active']:
        return
    # A free topic: the bot leaves everyone alone there
    if topic is not None and not topic['protected']:
        return

    if channel is not None:
        await _as_channel(message, chat_data, channel, is_ad)
        return

    privileges = await allowed_user_repository.get_privileges(
        str(chat_service_id), str(sender.id), sender.username)
    whitelisted = privileges is not None and privileges['active']
    if privileges is not None:
        await allowed_user_repository.remember_member(
            privileges['id'], str(sender.id), sender.username, full_name(sender))

    # Everyone writes, but links and reposts are for the whitelist: the rest of what a member says stays
    ads_only = ads.mode_on(chat_data)
    allowed = whitelisted or chat_data.get('everyone_can_write', False) or (ads_only and not is_ad)
    is_admin = None

    # The owner and the admins write without being on the whitelist (moderated_chats.allow_administrators)
    if not allowed and chat_data.get('allow_administrators', True):
        is_admin = await Chat.is_administrator(chat_service_id, sender.id)
        allowed = is_admin

    if not allowed:
        if not await _remove(message):
            return
        await chat_repository.count_removed(chat_data['id'])
        free_topics = topic is not None and topic['has_free']
        if edited:
            await notify_removed(message, chat_data['id'], free_topics)
            return
        # A mute is for the whole group: with a free topic it would keep the member out of it too, and where
        # everyone writes a link is no reason to silence a member
        if not free_topics and not ads_only:
            await Chat.restrict_user(
                chat_service_id, sender.id, chat_data.get('restriction_duration_minutes', 5), message.chat.type,
                is_admin=is_admin)
        await notify_removed(message, chat_data['id'], free_topics)
        await MemberAlerts.removed(chat_data, message, topic_name=topic['name'] if topic is not None else None)
        return

    # Where only links and reposts need access, the limit is for them, not for the talk
    if not edited and (is_ad or not ads_only):
        await _apply_post_limit(message, chat_data, is_admin)


async def _as_channel(message: telegram_types.Message, chat_data: dict, channel: telegram_types.Chat, is_ad: bool):
    """A member may write as a channel of theirs, and Telegram does not say who it is: without this check any
    outsider with a channel would get past the whitelist. The group's linked channel and the channels on the
    whitelist (by @name or id) write. The message only goes: there is nobody to mute or to tell."""
    if chat_data.get('everyone_can_write', False) or (ads.mode_on(chat_data) and not is_ad):
        return
    privileges = await allowed_user_repository.get_privileges(
        str(message.chat.id), str(channel.id), channel.username)
    if privileges is not None and privileges['active']:
        return
    if await Chat.linked_channel_id(message.chat.id) in (channel.id, None):
        return
    if await _remove(message):
        await chat_repository.count_removed(chat_data['id'])


async def _apply_post_limit(message: telegram_types.Message, chat_data: dict, is_admin: bool | None):
    """A member over the group's posting limit loses the post and is told when the next one is possible.
    The limit is a paid setting: it is not applied while the owner is on the free tariff."""
    limit = post_limit.of_chat(chat_data)
    if limit is None:
        return
    if is_admin is None and chat_data.get('allow_administrators', True):
        is_admin = await Chat.is_administrator(message.chat.id, message.from_user.id)
    if is_admin:
        return
    if not Tariff.is_paid(await Chat.owner_tariff_id(chat_data['id'])):
        return

    next_at = PostLimit.take(message.chat.id, message.from_user.id, *limit, album=message.media_group_id)
    if next_at is None:
        return
    if not await _remove(message):
        return
    await chat_repository.count_removed(chat_data['id'])
    await notify_over_limit(message, limit, next_at)


async def _remove(message: telegram_types.Message) -> bool:
    try:
        await message.delete()
        return True
    except telegram_exceptions.TelegramForbiddenError as e:
        logger.warning(e)
    except telegram_exceptions.TelegramBadRequest as e:
        if "message can't be deleted" not in str(e) and "message to delete not found" not in str(e):
            logger.error(e)
    except Exception as e:
        logger.error(e)
    return False


def _notice_due(message: telegram_types.Message, kind: str) -> bool:
    key = (message.chat.id, message.from_user.id, kind)
    now = time.monotonic()
    if now - _last_notice.get(key, -_NOTICE_INTERVAL_SECONDS) < _NOTICE_INTERVAL_SECONDS:
        return False
    _last_notice[key] = now
    if len(_last_notice) > 10000:
        for old_key in [k for k, at in _last_notice.items() if now - at >= _NOTICE_INTERVAL_SECONDS]:
            del _last_notice[old_key]
    return True


async def _ephemeral(message: telegram_types.Message, text: str):
    """In a group with topics the notice goes to the topic of the message, not to the general one. A reply in a
    group without topics has a thread too (is_topic_message unset): the notice goes to the chat as it is."""
    try:
        await bot.send_message(
            message.chat.id, text,
            message_thread_id=message.message_thread_id if message.is_topic_message else None,
            ephemeral_message_parameters=EphemeralMessageParameters(receiver_user_id=message.from_user.id))
    except (telegram_exceptions.TelegramBadRequest, telegram_exceptions.TelegramForbiddenError) as e:
        logger.warning('Cannot send an ephemeral notice', e)
    except Exception as e:
        logger.error('Cannot send an ephemeral notice', e)


async def notify_removed(message: telegram_types.Message, chat_id: int, free_topics: bool = False):
    """Tell the member why the message disappeared, in a message only they can see (Bot API ephemeral messages).
    On the free tariff the notice also points to the bot. `free_topics`: the group has topics open to everyone."""
    if not _notice_due(message, 'removed'):
        return

    language_code = message.from_user.language_code
    free_line = "\n\n" + localization.get_message(
        ['work', 'removed_notice', 'free_topics'], language_code) if free_topics else ''
    chat = await Chat.find(chat_id)
    key = 'ads' if chat is not None and ads.mode_on(chat) else 'text'
    if chat is not None and await access.mode_now(chat) != 'off':
        await _ephemeral(message, localization.get_message(
            ['access', 'notice_ads' if key == 'ads' else 'notice'], language_code,
            link=access.join_link(chat_id)) + free_line)
        return
    text = localization.get_message(['work', 'removed_notice', key], language_code) + free_line
    if await Chat.owner_tariff_id(chat_id) == Tariff.FREE_TARIFF_ID:
        text += "\n\n" + localization.get_message(['work', 'removed_notice', 'promo'], language_code)
    await _ephemeral(message, text)


async def notify_over_limit(message: telegram_types.Message, limit: tuple[int, int], next_at: datetime.datetime):
    if not _notice_due(message, 'limit'):
        return

    language_code = message.from_user.language_code
    text = localization.get_message(
        ['work', 'limit_notice'], language_code, limit=post_limit.limit_text(*limit, language_code),
        wait=wait_text(next_at - datetime.datetime.now(datetime.timezone.utc), language_code))
    await _ephemeral(message, text)


def wait_text(left: datetime.timedelta, language_code: str | None) -> str:
    """"45 min", "3 h 20 min", "2 d 4 h": no clock time, which would be in a time zone not the member's."""
    minutes = max(1, -(-int(left.total_seconds()) // 60))
    days, hours, minutes = minutes // 1440, minutes % 1440 // 60, minutes % 60

    def unit(name: str, n: int) -> str:
        return localization.get_message(['work', 'wait_units', name], language_code, n=n)

    if days:
        parts = [unit('days', days)] + ([unit('hours', hours)] if hours else [])
    elif hours:
        parts = [unit('hours', hours)] + ([unit('minutes', minutes)] if minutes else [])
    else:
        parts = [unit('minutes', minutes)]
    return ' '.join(parts)
