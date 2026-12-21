"""Links and reposts, for the groups where everyone writes and only these need access (moderated_chats.ads_need_access).

Boards of ads mostly live by the rule "your own things for free, business through the admin", and what tells
business from the rest is a link or a repost from a channel. Nicknames and phone numbers do not count: private
sellers leave them too. An album is one post: its text is on one of its photos, so a link there marks them all."""
from framework.repository.storage_connection import Storage

_LINKS = ('url', 'text_link')
_ALBUM_SECONDS = 600


def mode_on(chat: dict) -> bool:
    return bool(chat.get('ads_need_access')) and not chat.get('everyone_can_write')


def writers(chat: dict) -> str:
    """whitelist, ads (everyone, but links and reposts by access) or everyone: who may write in the group."""
    return 'everyone' if chat.get('everyone_can_write') else 'ads' if chat.get('ads_need_access') else 'whitelist'


def _has_ad(message) -> bool:
    if any(entity.type in _LINKS for entity in (message.entities or []) + (message.caption_entities or [])):
        return True
    # A repost: from a channel or a group, a story, or a message made through a bot (they carry its buttons)
    origin = message.forward_origin
    return (origin is not None and origin.type in ('channel', 'chat')) or message.story is not None \
        or message.reply_markup is not None


def is_ad(message) -> bool:
    found = _has_ad(message)
    if message.media_group_id is None:
        return found
    connection, key = Storage().connection, f'album_ad:{message.chat.id}:{message.media_group_id}'
    if found:
        connection.set(key, 1, ex=_ALBUM_SECONDS)
        return True
    return bool(connection.exists(key))
