"""The last thing a person did in the bot and the last message it sent them on its own: by name, never the text.
Kept in Redis, read when they leave (pkg/service/departures.py)."""
import datetime
import json

from aiogram.types import CallbackQuery, Message

from framework.repository.storage_connection import Storage

_KEPT_FOR_SECONDS = 180 * 24 * 3600
_COMMANDS = {'start', 'menu', 'my_chats', 'stats', 'userscount', 'add_chat', 'subscription', 'settings', 'access',
             'help'}


def _save(service_id: int | str, kind: str, name: str) -> None:
    connection, key = Storage().connection, f'trail:{service_id}'
    connection.hset(key, mapping={kind: name[:32], f'{kind}_at': datetime.datetime.now().isoformat()})
    connection.expire(key, _KEPT_FOR_SECONDS)


def did(service_id: int | str, event: Message | CallbackQuery) -> None:
    _save(service_id, 'action', action_of(event))


def noticed(service_id: int | str, notice: str) -> None:
    _save(service_id, 'notice', notice)


def action_of(event: Message | CallbackQuery) -> str:
    """A button by its "tp", a command by its name (an unknown one may hold anything, so it is not kept)."""
    if isinstance(event, CallbackQuery):
        try:
            return str(json.loads(event.data or '').get('tp') or 'button')
        except (ValueError, AttributeError):
            return 'button'
    if not event.text:
        return 'attachment'
    if not event.text.startswith('/'):
        return 'text'
    words = event.text[1:].split()
    command = words[0].split('@')[0].lower() if words else ''
    if command == 'start' and len(words) > 1 and words[1].startswith('j_'):
        return '/start j'
    return f'/{command}' if command in _COMMANDS else '/other'


def last(service_id: int | str) -> dict:
    """{'action', 'action_at', 'notice', 'notice_at'}, each None when not known."""
    saved = Storage().connection.hgetall(f'trail:{service_id}') or {}
    saved = {_text(key): _text(value) for key, value in saved.items()}
    return {'action': saved.get('action'), 'action_at': _moment(saved.get('action_at')),
            'notice': saved.get('notice'), 'notice_at': _moment(saved.get('notice_at'))}


def _text(value: bytes | str) -> str:
    return value.decode() if isinstance(value, bytes) else value


def _moment(value: str | None) -> datetime.datetime | None:
    return datetime.datetime.fromisoformat(value) if value else None
