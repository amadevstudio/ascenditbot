"""Who leaves the bot: the block caught at once or by a refusal, the journal with the step before it, no messages to
those who left, the word to the admin group, and buyers kept from paying an owner nobody can reach."""
import datetime
import json

from aiogram.exceptions import TelegramForbiddenError

from tests.bench import BOT_ID, BOT_USER, Bench, administrator, member, person
from tests.test_access import BUYER, GROUP, HELPER, OWNER, _buttons, _last_to, _paid_scene, _press, _scene

ADMIN_GROUP = -1000000000001


async def _status(bench: Bench, user: dict, new: str):
    def state(status: str) -> dict:
        return {'status': status, 'user': BOT_USER, **({'until_date': 0} if status == 'kicked' else {})}

    await bench.feed({'my_chat_member': {
        'chat': bench._private_chat(user), 'from': user, 'date': int(datetime.datetime.now().timestamp()),
        'old_chat_member': state('member' if new == 'kicked' else 'kicked'), 'new_chat_member': state(new)}})


def _refuse(bench: Bench, *users: dict):
    """These people have blocked the bot, and Telegram has not said so yet."""
    ids = {user['id'] for user in users}
    sent = iter(range(9000, 10000))

    def answer(method):
        if int(method.chat_id) in ids:
            return TelegramForbiddenError(method, 'Forbidden: bot was blocked by the user')
        return {'message_id': next(sent), 'date': 0, 'chat': {'id': int(method.chat_id), 'type': 'private'}}

    bench.telegram.answers['sendMessage'] = answer


async def _journal(bench: Bench) -> list[dict]:
    return await bench.sql('SELECT * FROM departures ORDER BY id')


async def test_block_is_written_down_with_the_step_before_it(bench: Bench):
    """a newcomer opens the tariffs and blocks the bot: one row with the step, never the text they wrote; the admin
    group hears after how long and after what; the same block twice is one row; coming back closes the row"""
    user = person(901, 'leaver', 'ru')
    await bench.private_message(user, '/start')
    await bench.private_message(user, 'my secret text')
    await bench.tap(user, '{"tp":"tariffs"}')
    await _status(bench, user, 'kicked')
    await _status(bench, user, 'kicked')
    [row] = await _journal(bench)
    assert (row['kind'], row['found_by'], row['last_action']) == ('blocked', 'event', 'tariffs'), row
    assert row['last_action_at'] is not None and row['returned_at'] is None
    told = [text for text in bench.telegram.texts_to(ADMIN_GROUP) if 'заблокировал' in text]
    assert told == ['👤 @leaver: заблокировал бота, через 1 мин., последнее действие: тарифы'], told

    await _status(bench, user, 'member')
    [row] = await _journal(bench)
    assert row['returned_at'] is not None

    await bench.private_message(user, 'my secret text')
    await _status(bench, user, 'kicked')
    assert (await _journal(bench))[1]['last_action'] == 'text'
    # No event of the unblock, but they write: the bot is not blocked
    await bench.private_message(user, '/menu')
    [row] = await bench.sql("SELECT blocked_at FROM users WHERE service_id = '901'")
    assert row['blocked_at'] is None and (await _journal(bench))[1]['returned_at'] is not None


async def test_refusal_marks_the_block_and_nothing_more_is_sent(bench: Bench):
    """the owner blocked the bot while it was off: the first alert Telegram refuses marks it, the admin group hears
    which group is left alone though the owner is an old user, and the next alerts are not sent at all"""
    chat = await _scene(bench)
    await bench.sql("UPDATE users SET created_at = LOCALTIMESTAMP - interval '90 days'")
    _refuse(bench, OWNER)
    await bench.group_message(GROUP, BUYER, 'hello')
    [row] = await _journal(bench)
    assert (row['kind'], row['found_by']) == ('blocked', 'refusal'), row
    [told] = [text for text in bench.telegram.texts_to(ADMIN_GROUP) if 'заблокировал' in text]
    assert 'через 90 дн.' in told and 'группы: ' in told and (chat['name'] or str(GROUP)) in told, told

    bench.telegram.calls.clear()
    await bench.group_message(GROUP, person(702, 'other', 'en'), 'hello')
    assert bench.telegram.sent_to(OWNER['id']) == []


async def test_last_message_of_the_bot_is_in_the_journal(bench: Bench):
    """left after the bot wrote on its own: the journal and the admin group name that message"""
    await _scene(bench)
    await bench.group_message(GROUP, BUYER, 'hello')
    assert bench.telegram.sent_to(OWNER['id'])
    await _status(bench, OWNER, 'kicked')
    [row] = await _journal(bench)
    assert row['last_notice'] == 'outsider', row
    assert any('после сообщения бота: оповещение о постороннем' in text
               for text in bench.telegram.texts_to(ADMIN_GROUP)), bench.telegram.texts_to(ADMIN_GROUP)


async def test_notices_of_the_hourly_round_skip_those_who_left(bench: Bench):
    """the notice about the tariff goes to those the bot can write to only"""
    from pkg.service.private_message import write_page

    await bench.owner(OWNER)
    page = [{'type': 'text', 'text': 'The tariff ends tomorrow'}]
    await write_page(OWNER['id'], 'tariff', page)
    assert len(bench.telegram.sent_to(OWNER['id'])) == 1
    await _status(bench, OWNER, 'kicked')
    await write_page(OWNER['id'], 'tariff', page)
    assert len(bench.telegram.sent_to(OWNER['id'])) == 1


async def test_buyer_is_not_asked_to_pay_an_owner_who_left(bench: Bench):
    """paid entry by the owner's own link, the owner has blocked the bot: no prices on the page, and a price opened
    before does not show where to pay; with another manager who can be reached, or a payment service, all is as usual"""
    chat = await _paid_scene(bench)
    await bench.private_message(BUYER, f'/start j_{chat["id"]}')
    price = _press(_last_to(bench, BUYER), '7 дней')
    await _status(bench, OWNER, 'kicked')

    await bench.tap(BUYER, price)
    assert 'не платите' in bench.telegram.calls_of('answerCallbackQuery')[-1].text
    page = _last_to(bench, BUYER)
    assert 'pay.example' not in str(page) and 'не платите' in page.text and _buttons(page) == [], page.text

    helper = await bench.owner(HELPER)
    await bench.sql('INSERT INTO user_moderated_chat_connections (user_id, moderated_chat_id, owner, created_at, '
                    'updated_at) VALUES ($1, $2, FALSE, NOW(), NOW())', helper['id'], chat['id'])
    await bench.private_message(BUYER, f'/start j_{chat["id"]}')
    assert '7 дней' in _buttons(_last_to(bench, BUYER))[0]['text']


async def test_request_that_reaches_nobody_is_kept_and_said_so(bench: Bench):
    """"I paid" is tapped and only then the bot finds that the owner left: the request waits, the buyer is told to
    write to the owner; back in the bot, the owner can be reminded again"""
    chat = await _paid_scene(bench)
    await bench.private_message(BUYER, f'/start j_{chat["id"]}')
    await bench.tap(BUYER, _press(_last_to(bench, BUYER), '7 дней'))
    paid = _press(_last_to(bench, BUYER), 'Я оплатил')
    _refuse(bench, OWNER)
    await bench.tap(BUYER, paid)
    answer = bench.telegram.calls_of('answerCallbackQuery')[-1]
    assert answer.show_alert and 'Заявка сохранена' in answer.text and len(answer.text) <= 200, answer
    [request] = await bench.sql('SELECT status FROM access_requests')
    assert request['status'] == 'pending'
    page = _last_to(bench, BUYER)
    assert 'Заявка сохранена и ждёт' in page.text, page.text
    assert [b['text'] for b in _buttons(page)] == [b['text'] for b in _buttons(page) if 'Отменить' in b['text']]

    del bench.telegram.answers['sendMessage']
    await bench.private_message(OWNER, '/start')
    await bench.sql("UPDATE access_requests SET created_at = NOW() - interval '2 days'")
    await bench.private_message(BUYER, f'/start j_{chat["id"]}')
    await bench.tap(BUYER, _press(_last_to(bench, BUYER), 'Напомнить'))
    assert 'Напомнили' in bench.telegram.calls_of('answerCallbackQuery')[-1].text


async def test_group_that_lost_the_bot_is_in_the_journal(bench: Bench):
    """the rights taken away, given back, the bot removed: a row each time, closed when the rights are back"""
    await _scene(bench)

    async def became(old: dict, new: dict):
        bench.telegram.members[(GROUP, BOT_ID)] = new
        await bench.feed({'my_chat_member': {
            'chat': {'id': GROUP, 'type': 'supergroup', 'title': 'Ads'}, 'from': OWNER,
            'date': int(datetime.datetime.now().timestamp()), 'old_chat_member': old, 'new_chat_member': new}})

    await became(administrator(BOT_USER), member(BOT_USER))
    [row] = await _journal(bench)
    assert row['kind'] == 'rights_lost' and row['moderated_chat_id'] and row['user_id'] and not row['returned_at']
    await became(member(BOT_USER), administrator(BOT_USER))
    [row] = await _journal(bench)
    assert row['returned_at'] is not None
    await became(administrator(BOT_USER), {'status': 'left', 'user': BOT_USER})
    assert [row['kind'] for row in await _journal(bench)] == ['rights_lost', 'removed']
