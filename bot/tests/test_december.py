"""December 2026: what the review found (albums and the posting limit, channels past the whitelist, service
messages, tariffs dropped by a failed page), links by access, a tariff bought in one tap, the free first sales."""
import datetime
import json

from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError

from lib.language import localization
from tests.bench import Bench, person
from tests.test_moderation import ALICE, GROUP, OWNER, STRANGER, _scene, _untouched


async def _paid(owner: dict):
    from pkg.service.tariff import Tariff
    await Tariff.change(owner['id'], 1, force=True)
    await Tariff.prolong(owner['id'], 30)


async def test_album_is_one_post(bench: Bench):
    """an ad with several photos is one post for the limit: all its photos stay, the next album goes whole"""
    owner, _ = await _scene(bench, post_limit=1, post_limit_hours=24)
    await _paid(owner)
    for _ in range(4):
        await bench.group_message(GROUP, ALICE, None, photo=PHOTO, media_group_id='album-1')
    assert not bench.telegram.calls_of('deleteMessage'), 'the first ad stays whole'
    for _ in range(3):
        await bench.group_message(GROUP, ALICE, None, photo=PHOTO, media_group_id='album-2')
    assert len(bench.telegram.calls_of('deleteMessage')) == 3, 'the second one goes whole'


PHOTO = [{'file_id': 'f', 'file_unique_id': 'u', 'width': 90, 'height': 90}]
CHANNEL_BOT = {'id': 136817688, 'is_bot': True, 'first_name': 'Channel', 'username': 'Channel_Bot'}


def _channel(chat_id: int, username: str) -> dict:
    return {'id': chat_id, 'type': 'channel', 'title': username, 'username': username}


async def test_writing_as_a_channel_is_checked(bench: Bench):
    """an outsider writing as their channel does not get past the whitelist; the group's linked channel, a channel
    on the whitelist and an anonymous admin do"""
    _, chat = await _scene(bench)
    bench.telegram.chats[GROUP]['linked_chat_id'] = -100444
    await bench.whitelist(chat, 'good_channel')
    for channel in (_channel(-100444, 'linked'), _channel(-100333, 'good_channel'),
                    {'id': GROUP, 'type': 'supergroup', 'title': 'the group itself'}):
        await bench.group_message(GROUP, CHANNEL_BOT, 'hi', sender_chat=channel)
    assert not bench.telegram.calls_of('deleteMessage')

    await bench.group_message(GROUP, CHANNEL_BOT, 'buy', sender_chat=_channel(-100555, 'spam_channel'))
    assert len(bench.telegram.calls_of('deleteMessage')) == 1
    assert not bench.telegram.calls_of('restrictChatMember', 'sendMessage'), 'nobody to mute or to tell'


async def test_service_messages_stay(bench: Bench):
    """a boost, a video chat or a changed timer is Telegram's message, not the member's: nobody is muted for it"""
    await _scene(bench)
    for service in ({'boost_added': {'boost_count': 1}}, {'video_chat_started': {}},
                    {'message_auto_delete_timer_changed': {'message_auto_delete_time': 86400}}):
        await bench.group_message(GROUP, STRANGER, None, **service)
    assert _untouched(bench), bench.telegram.calls


# Links and reposts by access

def _link(text: str = 'see https://shop.example') -> dict:
    offset = text.index('https')
    return {'entities': [{'type': 'url', 'offset': offset, 'length': len(text) - offset}]}


async def test_links_by_access(bench: Bench):
    """everyone writes, @nicknames too; a link or a repost from a channel goes with a notice about links, without a
    mute; the whitelist posts links"""
    await _scene(bench, ads_need_access=True)
    text = 'see https://shop.example'
    await bench.group_message(GROUP, STRANGER, 'selling a bike, write to @me')
    await bench.group_message(GROUP, ALICE, text, **_link(text))
    assert _untouched(bench), bench.telegram.calls

    await bench.group_message(GROUP, STRANGER, text, **_link(text))
    await bench.group_message(GROUP, STRANGER, 'news', forward_origin={
        'type': 'channel', 'date': 1, 'chat': _channel(-100555, 'shop'), 'message_id': 5})
    assert len(bench.telegram.calls_of('deleteMessage')) == 2
    assert not bench.telegram.calls_of('restrictChatMember')
    [notice] = bench.telegram.texts_to(GROUP)
    assert notice.startswith(localization.get_message(['work', 'removed_notice', 'ads'], 'en')), notice


async def test_album_with_a_link_goes_whole(bench: Bench):
    """the link is in the caption of the first photo: the other photos of the album go with it"""
    await _scene(bench, ads_need_access=True)
    caption = 'see https://shop.example'
    await bench.group_message(GROUP, STRANGER, None, photo=PHOTO, media_group_id='a', caption=caption,
                              caption_entities=_link(caption)['entities'])
    await bench.group_message(GROUP, STRANGER, None, photo=PHOTO, media_group_id='a')
    await bench.group_message(GROUP, STRANGER, None, photo=PHOTO, media_group_id='b')
    assert len(bench.telegram.calls_of('deleteMessage')) == 2


async def test_limit_is_for_links_only_in_that_mode(bench: Bench):
    """with links by access the posting limit counts links, not the talk"""
    owner, _ = await _scene(bench, ads_need_access=True, post_limit=1, post_limit_hours=24)
    await _paid(owner)
    text = 'see https://shop.example'
    for _ in range(3):
        await bench.group_message(GROUP, ALICE, 'hello')
    await bench.group_message(GROUP, ALICE, text, **_link(text))
    assert not bench.telegram.calls_of('deleteMessage')
    await bench.group_message(GROUP, ALICE, text, **_link(text))
    assert len(bench.telegram.calls_of('deleteMessage')) == 1


async def test_who_writes_goes_through_three_modes(bench: Bench):
    """the button on the group's page: whitelist, links by access, everyone, whitelist again"""
    _, chat = await _scene(bench)
    await bench.private_message(OWNER, f"/start chat_{chat['id']}")
    seen = []
    for _ in range(3):
        await bench.tap(OWNER, json.dumps({'tp': 'switch_mode'}))
        [row] = await bench.sql('SELECT everyone_can_write, ads_need_access FROM moderated_chats')
        seen.append((row['everyone_can_write'], row['ads_need_access']))
    assert seen == [(False, True), (True, False), (False, False)]


# A failed page does not touch the tariff

async def test_a_failed_page_keeps_the_tariff(bench: Bench):
    """Telegram refuses a page, or the user blocked the bot: the tariff they paid for stays. A page that cannot be
    put on the previous message is sent anew"""
    owner = await bench.owner(OWNER)
    await _paid(owner)
    await bench.private_message(OWNER, '/menu')
    before = await bench.sql('SELECT tariff_id, end_date FROM user_tariff_connections')

    bench.telegram.answers['editMessageText'] = lambda m: TelegramBadRequest(m, 'Bad Request: message to edit not found')
    bench.telegram.calls.clear()
    await bench.tap(OWNER, json.dumps({'tp': 'subscription'}))
    assert bench.telegram.texts_to(OWNER['id']), 'sent anew'

    for error in (lambda m: TelegramBadRequest(m, "Bad Request: can't parse entities"),
                  lambda m: TelegramForbiddenError(m, 'Forbidden: bot was blocked by the user')):
        bench.telegram.answers['sendMessage'] = error
        import os
        os.environ['ENVIRONMENT'] = 'production'  # the logger raises errors in development
        try:
            await bench.private_message(OWNER, '/menu')
        finally:
            os.environ['ENVIRONMENT'] = 'development'
    assert await bench.sql('SELECT tariff_id, end_date FROM user_tariff_connections') == before
    [row] = await bench.sql('SELECT blocked_at FROM users')
    assert row['blocked_at'] is not None


# Buying a tariff

def _pay_links(bench: Bench) -> list[str]:
    page = [call for call in bench.telegram.calls_of('sendMessage', 'editMessageText')
            if int(call.chat_id or 0) == OWNER['id']][-1]
    return [button.text for row in page.reply_markup.inline_keyboard for button in row if button.url]


async def _paid_stars(bench: Bench, invoice, charge: str, **extra):
    chat = {'id': OWNER['id'], 'type': 'private', 'first_name': 'Test'}
    await bench.feed({'message': bench._message(chat, OWNER, None, successful_payment={
        'currency': 'XTR', 'total_amount': invoice.prices[0].amount, 'invoice_payload': invoice.payload,
        'telegram_payment_charge_id': charge, 'provider_payment_charge_id': '', **extra})})


async def _tariff(bench: Bench) -> tuple[int, float]:
    [row] = await bench.sql('SELECT tariff_id, end_date FROM user_tariff_connections')
    days = (row['end_date'] - datetime.datetime.now()).total_seconds() / 86400 if row['end_date'] else 0
    return row['tariff_id'], round(days, 1)


async def test_tariff_in_one_tap_with_stars(bench: Bench):
    """a tariff tapped with nothing on the balance: Stars monthly, Stars once, a card. The payment turns the tariff
    on; next month's charge adds 30 days; another subscription cancels the first one"""
    await bench.owner(OWNER)
    await bench.private_message(OWNER, '/subscription')
    await bench.tap(OWNER, json.dumps({'tp': 'tariffs'}))
    await bench.tap(OWNER, json.dumps({'tp': 'change_tariff', 'id': 1}))
    assert _pay_links(bench) == ['⭐ 350 Stars каждый месяц', '⭐ 350 Stars один раз', '💳 300 ₽ картой']
    monthly, once = bench.telegram.calls_of('createInvoiceLink')
    assert monthly.subscription_period == 2592000 and once.subscription_period is None
    assert '👤 @owner: открыл оплату, 3 чата' in bench.telegram.texts_to(-1000000000001)

    await _paid_stars(bench, monthly, 'c1', is_recurring=True, is_first_recurring=True)
    await _paid_stars(bench, monthly, 'c1', is_recurring=True, is_first_recurring=True)  # told twice
    assert await _tariff(bench) == (1, 32.0)
    assert any('тариф включён' in text for text in bench.telegram.texts_to(OWNER['id']))
    await _paid_stars(bench, monthly, 'c2', is_recurring=True)
    assert await _tariff(bench) == (1, 62.0)
    assert not bench.telegram.calls_of('editUserStarSubscription')

    await bench.tap(OWNER, json.dumps({'tp': 'change_tariff', 'id': 2}))
    monthly = bench.telegram.calls_of('createInvoiceLink')[-2]
    await _paid_stars(bench, monthly, 'c3', is_recurring=True, is_first_recurring=True)
    assert (await _tariff(bench))[0] == 2
    [cancelled] = bench.telegram.calls_of('editUserStarSubscription')
    assert cancelled.telegram_payment_charge_id == 'c2' and cancelled.is_canceled
    [row] = await bench.sql("SELECT balance FROM user_balances WHERE currency_code = 'xtr'")
    assert row['balance'] == 0


async def test_card_payment_turns_the_chosen_tariff_on(bench: Bench):
    """paid by card on the trial: the tariff picked on the payment page is on for a month, the trial days left
    are added by their worth"""
    from pkg.service.payment import BalanceHandler
    from pkg.service.tariff import Tariff

    owner = await bench.owner(OWNER)
    await Tariff.activate_trial(await Tariff.user_tariff_info(owner['id']))
    await bench.private_message(OWNER, '/subscription')
    await bench.tap(OWNER, json.dumps({'tp': 'tariffs'}))
    await bench.tap(OWNER, json.dumps({'tp': 'change_tariff', 'id': 2}))
    price = (await Tariff.tariff_info_by_currency(2, 'rub'))['price']
    await BalanceHandler.funding({'service': 'robokassa', 'user_id': owner['id'], 'amount': price,
                                  'currency': 'rub', 'id': 'card-1'})
    tariff_id, days = await _tariff(bench)
    assert tariff_id == 2 and days == round(30 + 15 * 30000 / price, 1), days


async def test_leaving_the_trial_gives_no_money(bench: Bench):
    """the free trial left for the free tariff: nothing appears on the balance"""
    from pkg.service.tariff import Tariff

    owner = await bench.owner(OWNER)
    await Tariff.activate_trial(await Tariff.user_tariff_info(owner['id']))
    await Tariff.change(owner['id'], 0)
    assert not await bench.sql('SELECT 1 FROM user_balances WHERE balance <> 0')


async def test_end_of_the_tariff_has_a_button(bench: Bench):
    """the message about the tariff that has ended opens the tariffs in one tap"""
    from pkg.background.async_tasks.subscription_handler import subscription_handler_round

    owner = await bench.owner(OWNER)
    await _paid(owner)
    await bench.sql("UPDATE user_tariff_connections SET end_date = LOCALTIMESTAMP - interval '1 hour'")
    await subscription_handler_round()
    [told] = bench.telegram.sent_to(OWNER['id'])
    [[button]] = told.reply_markup.inline_keyboard
    await bench.tap(OWNER, button.callback_data)
    assert any('Тарифы' in (call.text or '') for call in bench.telegram.calls_of('sendMessage', 'editMessageText'))


# The first sales are free

async def test_first_sales_are_free(bench: Bench):
    """on the free tariff the group sells its free entries, the owner hears how many are left; then members can only
    ask, and the owner gets a button to the tariffs"""
    from pkg.service import access

    owner, chat = await _scene(bench, access_mode='paid', access_payment='https://pay.example/x',
                               access_plans=json.dumps([{'days': 30, 'amount': '1000', 'currency': 'RUB'}]))
    for n in range(access.FREE_SALES):
        assert await access.mode_now(await _chat_row(chat['id'])) == 'paid', n
        buyer = person(900 + n, f'buyer{n}', 'ru')
        await bench.tap(buyer, json.dumps({'tp': 'js', 'c': chat['id'], 'd': 30}))
        [request] = await bench.sql("SELECT id FROM access_requests WHERE status = 'pending'")
        await bench.tap(OWNER, json.dumps({'tp': 'ar', 'r': request['id'], 'd': 30}))
        [entry] = await bench.sql('SELECT expires_at FROM allowed_users WHERE user_service_id = $1', str(900 + n))
        assert entry['expires_at'] is not None
    assert await access.mode_now(await _chat_row(chat['id'])) == 'request'
    texts = bench.telegram.texts_to(OWNER['id'])
    assert sum('Осталось бесплатных продаж' in text for text in texts) == access.FREE_SALES - 1, texts
    assert sum('это было бесплатно' in text for text in texts) == 1
    assert sum('впервые продал' in text for text in bench.telegram.texts_to(-1000000000001)) == 1

    await _paid(owner)
    assert await access.mode_now(await _chat_row(chat['id'])) == 'paid'


async def _chat_row(chat_id: int) -> dict:
    from pkg.service.chat import Chat
    return dict(await Chat.find(chat_id))


async def test_profile_texts(bench: Bench):
    """the bot's page and the empty chat are described in English and Russian, within Telegram's lengths, and not
    written again when they are the same"""
    from pkg.service.bot_commands import set_bot_commands

    await set_bot_commands(bench.bot)
    about, description = (bench.telegram.calls_of(name) for name in ('setMyShortDescription', 'setMyDescription'))
    assert [call.language_code for call in about] == [call.language_code for call in description] == [None, 'ru']
    assert all(len(call.short_description) <= 120 for call in about), [len(c.short_description) for c in about]
    assert all(len(call.description) <= 512 for call in description), [len(c.description) for c in description]

    bench.telegram.answers['getMyShortDescription'] = lambda m: {
        'short_description': about[1 if m.language_code else 0].short_description}
    bench.telegram.answers['getMyDescription'] = lambda m: {
        'description': description[1 if m.language_code else 0].description}
    before = len(bench.telegram.calls_of('setMyDescription', 'setMyShortDescription'))
    await set_bot_commands(bench.bot)
    assert len(bench.telegram.calls_of('setMyDescription', 'setMyShortDescription')) == before
