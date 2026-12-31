"""The free tariff covers one group of up to 1000 members (pkg/service/group_size.py)."""
import datetime

from lib.language import localization
from tests.bench import Bench, person

OWNER = person(501, 'owner', 'ru')
GROUP = -100701


async def _round(bench: Bench, members: int, days_later: int = 0) -> list[str]:
    """A daily check with the group of this size; what the owner was told."""
    from pkg.service import group_size

    bench.telegram.chats[GROUP]['members'] = members
    bench.telegram.calls.clear()
    await bench.sql("UPDATE moderated_chats SET members_checked_at = NULL, "
                    f"over_free_until = over_free_until - interval '{days_later} days'")
    await group_size.round_()
    return bench.telegram.texts_to(OWNER['id'])


async def _off(bench: Bench) -> bool:
    [row] = await bench.sql('SELECT disabled FROM moderated_chats WHERE service_id = $1', str(GROUP))
    return row['disabled']


def _text(key: str, **kwargs) -> str:
    return localization.get_message(['group_size', key], 'ru', chat_name=f'Group {GROUP}', limit=1000, **kwargs)


async def _group(bench: Bench) -> dict:
    owner = await bench.owner(OWNER)
    await bench.group(GROUP, owner, name=f'Group {GROUP}')
    return owner


async def test_group_of_1000_is_free(bench: Bench):
    """1000 members are free; the size is asked once a day"""
    from pkg.service import group_size

    await _group(bench)
    assert await _round(bench, 1000) == [] and not await _off(bench)
    await group_size.round_()
    assert len(bench.telegram.calls_of('getChatMemberCount')) == 1


async def test_bigger_free_group_works_a_week_more(bench: Bench):
    """more than 1000: the owner is told once and has 7 days, then the bot stops there; smaller again, it is back"""
    await _group(bench)
    date = (datetime.datetime.now() + datetime.timedelta(days=7)).strftime('%d.%m.%Y')
    assert await _round(bench, 1001) == [_text('over', members=1001, date=date)]
    assert '👤 id 501: группа больше бесплатного размера, Group -100701, 1001, закрытая, ссылки нет' in \
        bench.telegram.texts_to(-1000000000001), bench.telegram.texts_to(-1000000000001)
    assert await _round(bench, 1200, days_later=6) == [] and not await _off(bench)
    assert await _round(bench, 1200, days_later=1) == [_text('off', members=1200)] and await _off(bench)
    assert await _round(bench, 1200) == [] and await _off(bench)
    assert await _round(bench, 990) == [_text('back')] and not await _off(bench)


async def test_tariff_brings_a_big_group_back(bench: Bench):
    """off for its size: a tariff turns it on at once, whatever the size; back on the free one, 7 days again"""
    from pkg.service.tariff import Tariff

    owner = await _group(bench)
    await _round(bench, 5000)
    await _round(bench, 5000, days_later=7)
    assert await _off(bench)

    # The free tariff's groups counted again (the bonus for subscribing does it): still off
    from pkg.repository import tariff_repository
    await tariff_repository.update_user_moderated_chats(owner['id'], 1)
    assert await _off(bench)

    await Tariff.change(owner['id'], 1, force=True)
    assert not await _off(bench)
    assert await _round(bench, 5000) == [] and not await _off(bench)

    await Tariff.change(owner['id'], 0, force=True)
    assert not await _off(bench)
    assert len(await _round(bench, 5000)) == 1 and not await _off(bench)


async def test_big_group_without_the_bot_is_left_alone(bench: Bench):
    """the bot is no admin there, or the group is paused: nothing is told"""
    from tests.bench import BOT_ID, BOT_USER

    await _group(bench)
    bench.telegram.members[(GROUP, BOT_ID)] = {'status': 'member', 'user': BOT_USER}
    assert await _round(bench, 5000) == []
    await bench.sql('UPDATE moderated_chats SET active = FALSE')
    assert await _round(bench, 5000) == [] and not bench.telegram.calls_of('getChatMemberCount')


async def test_group_page_says_the_size_is_the_reason(bench: Bench):
    """the group's page: until when it is free, then why it is off"""
    import json

    await _group(bench)
    [chat] = await bench.sql('SELECT id FROM moderated_chats')

    async def page() -> str:
        bench.telegram.calls.clear()
        await bench.tap(OWNER, json.dumps({'tp': 'chat', 'id': chat['id']}))
        return bench.telegram.texts_to(OWNER['id'])[-1]

    await _round(bench, 1500)
    assert 'бесплатно бот работает здесь до' in await page()
    # A setting switched: the page is drawn from the group kept in the user's state
    bench.telegram.calls.clear()
    await bench.tap(OWNER, json.dumps({'tp': 'switch_admins'}))
    await bench.tap(OWNER, json.dumps({'tp': 'switch_admins'}))
    assert 'бесплатно бот работает здесь до' in bench.telegram.calls_of('sendMessage', 'editMessageText')[-1].text
    await _round(bench, 1500, days_later=7)
    assert 'участников больше 1000, нужен тариф' in await page()


async def test_routine_size_check_preserves_updated_at(bench: Bench):
    """the daily size check stamps members_checked_at without overwriting moderated_chats.updated_at"""
    await _group(bench)
    old = datetime.datetime(2024, 1, 1, 12, 0, 0)
    await bench.sql('UPDATE moderated_chats SET updated_at = $1', old)
    await _round(bench, 500)
    [row] = await bench.sql('SELECT updated_at, members_checked_at FROM moderated_chats')
    assert row['updated_at'] == old and row['members_checked_at'] is not None


async def test_size_check_retries_transient_error_but_stamps_permanent(bench: Bench):
    """a transient Telegram error leaves members_checked_at unset so the next round retries; a permanent error
    stamps it so dead groups are not polled every hour"""
    from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError
    from pkg.service import group_size

    await _group(bench)
    bench.telegram.answers['getChatMemberCount'] = lambda method: TelegramNetworkError(method, 'timeout')
    await group_size.round_()
    [row] = await bench.sql('SELECT members_checked_at FROM moderated_chats')
    assert row['members_checked_at'] is None

    bench.telegram.answers['getChatMemberCount'] = lambda method: TelegramBadRequest(method, 'chat not found')
    await group_size.round_()
    [row] = await bench.sql('SELECT members_checked_at FROM moderated_chats')
    assert row['members_checked_at'] is not None
