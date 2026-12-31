"""The owner's side in private chat, through the real dispatcher: /start, the menu, the free trial."""
import json

from lib.language import localization
from tests.bench import Bench, person

OWNER_RU = person(501, 'owner', 'ru')
OWNER_EN = person(502, 'john', 'en')


async def test_start_registers_and_greets(bench: Bench):
    """/start registers the user on the free tariff and greets them in their language: the first button adds
    the bot to a group right away (Telegram's picker with the rights), the menu is next to the guide"""
    for user, lang in ((OWNER_RU, 'ru'), (OWNER_EN, 'en')):
        await bench.private_message(user, '/start')
        [greeting] = [call for call in bench.telegram.sent_to(user['id']) if call.reply_markup is not None
                      and getattr(call.reply_markup, 'inline_keyboard', None)]
        assert greeting.text.startswith(localization.get_message(['welcome', 'introduction'], lang)), greeting.text
        assert greeting.text.endswith(localization.get_message(['welcome', 'add_hint'], lang)), greeting.text
        assert greeting.parse_mode == 'HTML'

        [add], [menu, guide] = greeting.reply_markup.inline_keyboard
        assert add.text == localization.get_message(['add_chat', 'add_to_group_button'], lang)
        assert 'startgroup=connect&admin=delete_messages+restrict_members+pin_messages' in add.url
        assert json.loads(menu.callback_data) == {'tp': 'menu'} and guide.url

    rows = await bench.sql('SELECT u.service_id, utc.tariff_id FROM users AS u '
                           'JOIN user_tariff_connections AS utc ON utc.user_id = u.id ORDER BY u.id')
    assert [(row['service_id'], row['tariff_id']) for row in rows] == [('501', 0), ('502', 0)]


async def test_start_twice_keeps_one_user(bench: Bench):
    """/start again does not make a second user or reset the tariff"""
    await bench.private_message(OWNER_RU, '/start')
    await bench.sql('UPDATE user_tariff_connections SET tariff_id = 2')
    await bench.private_message(OWNER_RU, '/start')
    rows = await bench.sql('SELECT utc.tariff_id FROM users AS u JOIN user_tariff_connections AS utc ON utc.user_id = u.id')
    assert [row['tariff_id'] for row in rows] == [2]


async def test_menu_starts_trial_once(bench: Bench):
    """the first menu says the 15-day trial started and what stays after it; the next one does not. Someone
    with no group is told where to start, and a balance short of the renewal is not raised two weeks early"""
    trial = localization.get_message(['subscription', 'free_trial'], 'en', days=15, groups=3)
    assert trial.startswith('🎁 <b>15 days of everything, free</b>') and 'one group of up to 1000 members stays free' in trial, trial
    await bench.private_message(OWNER_EN, '/start')
    bench.telegram.calls.clear()

    await bench.tap(OWNER_EN, json.dumps({'tp': 'menu'}))
    first = bench.telegram.texts_to(OWNER_EN['id']) + [
        call.text for call in bench.telegram.calls_of('editMessageText')]
    assert trial in first, first
    [menu] = [text for text in first if 'Main menu' in text]
    assert 'Start with <b>🆕 Add a group</b>' in menu and 'Insufficient' not in menu, menu

    bench.telegram.calls.clear()
    await bench.tap(OWNER_EN, json.dumps({'tp': 'menu'}))
    second = bench.telegram.texts_to(OWNER_EN['id']) + [
        call.text for call in bench.telegram.calls_of('editMessageText')]
    assert trial not in second, second
    assert second, 'the menu is shown again'


async def test_start_by_referral_link(bench: Bench):
    """/start from a referral link registers the newcomer, remembers who invited them and tells the inviter"""
    await bench.private_message(OWNER_RU, '/start')
    bench.telegram.calls.clear()

    await bench.private_message(OWNER_EN, f"/start referral_{OWNER_RU['id']}")
    [newcomer] = await bench.sql('SELECT ref_id FROM users WHERE service_id = $1', str(OWNER_EN['id']))
    [inviter] = await bench.sql('SELECT id FROM users WHERE service_id = $1', str(OWNER_RU['id']))
    assert newcomer['ref_id'] == inviter['id']
    intro = localization.get_message(['welcome', 'introduction'], 'en')
    assert any(text.startswith(intro) for text in bench.telegram.texts_to(OWNER_EN['id']))
    assert bench.telegram.texts_to(OWNER_RU['id']) == [
        localization.get_message(['subscription', 'fund', 'from_referral', 'initialed'], 'ru')]


# The first steps of a newcomer, as the bot's owners see them, and the reminder a day later

ADMIN_GROUP = -1000000000001


def _admin_texts(bench: Bench) -> list[str]:
    return bench.telegram.texts_to(ADMIN_GROUP)


async def test_newcomer_steps_are_told_to_the_admin_group_once(bench: Bench):
    """a new person's /start, menu and "Add a group" each reach the admin group once, with the username;
    a second /start or menu tells nothing more"""
    await bench.private_message(OWNER_EN, '/start')
    await bench.private_message(OWNER_EN, '/start')
    await bench.tap(OWNER_EN, json.dumps({'tp': 'menu'}))
    await bench.tap(OWNER_EN, json.dumps({'tp': 'menu'}))
    await bench.private_message(OWNER_EN, '/add_chat')
    assert _admin_texts(bench) == [
        "👤 @john: новый пользователь, en, источник direct_unknown",
        "👤 @john: открыл меню",
        "👤 @john: открыл \"Добавить группу\"",
    ], _admin_texts(bench)


async def test_old_users_steps_are_not_told(bench: Bench):
    """someone who registered more than two weeks ago is no newcomer: their menu is not told"""
    await bench.owner(OWNER_RU)
    await bench.sql("UPDATE users SET created_at = LOCALTIMESTAMP - interval '15 days'")
    await bench.tap(OWNER_RU, json.dumps({'tp': 'menu'}))
    assert _admin_texts(bench) == []


async def test_group_added_from_start_starts_the_trial(bench: Bench):
    """added to a group from the first screen, without the menu: "connected" says the 15 days started, the
    tariff is the trial, and the admin group hears of the group"""
    import datetime
    from tests.bench import BOT_USER, administrator

    owner = await bench.owner(OWNER_EN)
    group = -100777
    bench.group_in_telegram(group, owner)
    bench.telegram.chats[group]['username'] = 'city_ads'
    await bench.feed({'my_chat_member': {
        'chat': {'id': group, 'type': 'supergroup', 'title': 'Ads'}, 'from': OWNER_EN,
        'date': int(datetime.datetime.now().timestamp()),
        'old_chat_member': {'status': 'left', 'user': BOT_USER}, 'new_chat_member': administrator(BOT_USER)}})

    connected = localization.get_message(['group', 'auto_connected'], 'en', chat_name='Ads')
    trial = localization.get_message(['subscription', 'free_trial'], 'en', days=15, groups=3)
    texts = bench.telegram.texts_to(OWNER_EN['id'])
    assert texts[0] == connected + "\n\n" + trial, texts
    [row] = await bench.sql('SELECT tariff_id, trial_was_activated FROM user_tariff_connections')
    assert row['tariff_id'] != 0 and row['trial_was_activated']
    assert "👤 @john: подключил группу, Ads, https://t.me/city_ads" in _admin_texts(bench), _admin_texts(bench)

    # The menu later does not announce the trial again
    bench.telegram.calls.clear()
    await bench.tap(OWNER_EN, json.dumps({'tp': 'menu'}))
    assert trial not in bench.telegram.texts_to(OWNER_EN['id'])


async def test_reminder_once_a_day_after_start_to_who_has_no_group(bench: Bench):
    """a day after /start, someone with no group gets one reminder with the add-to-group button; not before a
    day, not after three, not with a group, not when they blocked the bot, and never twice"""
    from pkg.service import onboarding

    fresh = person(601, 'fresh', 'ru')
    old = person(602, 'old', 'ru')
    blocked = person(603, 'gone', 'ru')
    today = person(604, 'today', 'ru')
    for user in (fresh, old, blocked, today):
        await bench.owner(user)
    with_group = await bench.owner(person(605, 'grouped', 'ru'))
    await bench.group(-100605, with_group)
    await bench.sql("UPDATE users SET created_at = LOCALTIMESTAMP - interval '25 hours' WHERE service_id <> '604'")
    await bench.sql("UPDATE users SET created_at = LOCALTIMESTAMP - interval '4 days' WHERE service_id = '602'")
    await bench.sql("UPDATE users SET blocked_at = LOCALTIMESTAMP WHERE service_id = '603'")

    await onboarding.reminder_round()
    await onboarding.reminder_round()

    reminder = localization.get_message(['onboarding', 'reminder'], 'ru')
    reminded = [call for call in bench.telegram.calls_of('sendMessage') if call.text == reminder]
    assert [int(call.chat_id) for call in reminded] == [601], reminded
    [add], [write] = reminded[0].reply_markup.inline_keyboard
    assert 'startgroup=connect' in add.url and write.url.endswith('?direct')
    assert "👤 id 601: получил напоминание подключить группу" in _admin_texts(bench), _admin_texts(bench)


async def test_reminder_to_who_blocked_the_bot_marks_them(bench: Bench):
    """the reminder bounces (the bot was blocked without the update reaching it): the person is marked blocked"""
    from aiogram import exceptions as telegram_exceptions
    from pkg.service import onboarding

    await bench.owner(OWNER_RU)
    await bench.sql("UPDATE users SET created_at = LOCALTIMESTAMP - interval '25 hours'")
    bench.telegram.answers['sendMessage'] = lambda method: (
        telegram_exceptions.TelegramForbiddenError(method, 'Forbidden: bot was blocked by the user')
        if int(method.chat_id) == OWNER_RU['id'] else bench.telegram._message(method))
    await onboarding.reminder_round()
    [row] = await bench.sql('SELECT blocked_at, onboarding_reminded_at FROM users')
    assert row['blocked_at'] is not None and row['onboarding_reminded_at'] is not None


async def test_no_reminder_for_who_came_to_write_in_someones_group(bench: Bench):
    """/start j_<group>: someone who wants to write in another's group is not asked to connect their own"""
    from pkg.service import onboarding

    owner = await bench.owner(OWNER_RU)
    chat = await bench.group(-100700, owner)
    await bench.private_message(OWNER_EN, f"/start j_{chat['id']}")
    [row] = await bench.sql('SELECT member_only, onboarding_reminded_at FROM users WHERE service_id = $1',
                            str(OWNER_EN['id']))
    assert row['member_only'] is True and row['onboarding_reminded_at'] is None
    await bench.sql("UPDATE users SET created_at = LOCALTIMESTAMP - interval '25 hours'")
    bench.telegram.calls.clear()
    await onboarding.reminder_round()
    reminder = localization.get_message(['onboarding', 'reminder'], 'en')
    assert reminder not in bench.telegram.texts_to(OWNER_EN['id'])


async def test_member_only_user_separated_from_owner_funnel_and_promoted_on_start(bench: Bench):
    """a j_<group> visitor does not inflate owner stats or fire a blocked onboarding alert; a plain /start
    later promotes them into the owner funnel"""
    import datetime
    from tests.bench import BOT_USER
    from pkg.service import onboarding

    owner = await bench.owner(OWNER_RU)
    await bench.sql('UPDATE users SET is_admin = TRUE WHERE id = $1', owner['id'])
    chat = await bench.group(-100700, owner, access_mode='request')
    visitor = person(777, 'buyer', 'en')

    await bench.private_message(visitor, f"/start j_{chat['id']}")
    # Blocking the bot must not send an owner-onboarding alert
    bench.telegram.calls.clear()
    await bench.feed({'my_chat_member': {
        'chat': {'id': visitor['id'], 'type': 'private', 'first_name': 'Test'}, 'from': visitor,
        'date': int(datetime.datetime.now().timestamp()),
        'old_chat_member': {'status': 'member', 'user': BOT_USER},
        'new_chat_member': {'status': 'kicked', 'user': BOT_USER, 'until_date': 0}}})
    assert not _admin_texts(bench), _admin_texts(bench)

    # Admin stats separate member-only visitors from owner counts and tariffs
    bench.telegram.calls.clear()
    await bench.private_message(OWNER_RU, '/usersCount')
    page = bench.telegram.texts_to(OWNER_RU['id'])[-1]
    assert '👥 <b>Пользователи: 1</b>' in page, page
    assert 'только доступ в чужие 1' in page, page
    assert 'заблокировали бота' not in page, page
    assert '🎫 <b>Тарифы: бесплатный 0</b>' in page, page

    # Later unblocks and sends plain /start: promoted into the owner funnel
    await bench.feed({'my_chat_member': {
        'chat': {'id': visitor['id'], 'type': 'private', 'first_name': 'Test'}, 'from': visitor,
        'date': int(datetime.datetime.now().timestamp()),
        'old_chat_member': {'status': 'kicked', 'user': BOT_USER, 'until_date': 0},
        'new_chat_member': {'status': 'member', 'user': BOT_USER}}})
    bench.telegram.calls.clear()
    await bench.private_message(visitor, '/start')
    [row] = await bench.sql('SELECT member_only FROM users WHERE service_id = $1', str(visitor['id']))
    assert row['member_only'] is False
    assert '👤 @buyer: новый пользователь, en, источник direct_unknown' in _admin_texts(bench), _admin_texts(bench)

    await bench.sql("UPDATE users SET created_at = LOCALTIMESTAMP - interval '25 hours' WHERE service_id = $1",
                    str(visitor['id']))
    bench.telegram.calls.clear()
    await onboarding.reminder_round()
    reminder = localization.get_message(['onboarding', 'reminder'], 'en')
    assert reminder in bench.telegram.texts_to(visitor['id'])
