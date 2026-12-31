"""The owner's page of the way in through the bot (pkg/service/access.py), under the group's page.

Off: two choices, by request (free) or paid (a paid tariff). Choosing paid walks through the prices and the way
to pay, one prompt after another, on the same page. Texts (prices, the way to pay, the terms) are typed in
reply to a prompt; the page waits for them in the state data of the route ('editing')."""
import html
import json

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from framework.controller import state_data
from framework.controller.message_tools import go_back_inline_button, message_sender, notify
from framework.controller.types import ControllerParams
from framework.system import telegram_exceptions
from framework.repository.storage_connection import Storage
from framework.system.bot_setup import bot
from lib.language import localization
from pkg.controller.user_controllers.common_controller import raise_error
from pkg.service import access, ads, onboarding
from pkg.service.access import Requests
from pkg.service.access_messages import send_declined, send_request
from pkg.service.access_providers import cryptobot, hook_key, tribute, yoomoney
from pkg.service.secret_box import seal
from project import constants
from pkg.service.chat import Chat
from pkg.service.tariff import Tariff
from pkg.service.user_storage import UserStorage
from pkg.system.logger import logger

ROUTE = 'chat_access'
EDITABLE = ('prices', 'payment', 'terms', 'cryptobot', 'yoomoney_wallet', 'yoomoney_secret', 'tribute_key',
            'tribute_map')


def _text(path: list, language_code: str | None, **kwargs) -> str:
    return localization.get_message(['access', 'owner', *path], language_code, **kwargs)


def _button(text: str, data: dict) -> dict:
    return {'text': text, 'callback_data': data}


async def _chat(params: ControllerParams) -> dict | None:
    chat_state = state_data.get_local_state_data(params['message'], 'chat')
    if not chat_state or 'id' not in chat_state:
        await raise_error(None, params['message'], 'state_data_none')
        return None
    return await Chat.find(chat_state['id'])


def _editing(params: ControllerParams) -> str | None:
    editing = (params['state_data'] or {}).get('editing')
    return editing if editing in EDITABLE else None


def _set_editing(params: ControllerParams, editing: str | None, **extra):
    """What the page waits for, with what that step needs (the wallet typed, the products of Tribute)."""
    state = {'editing': editing, **extra} if editing else {}
    UserStorage.add_user_state_data(params['message'].chat.id, ROUTE, state)
    params['state_data'] = state


def _wizard_step(chat: dict, editing: str) -> int | None:
    """Setting up paid entry for the first time: prices are step 1 of 2, the way to pay step 2."""
    if (chat.get('access_mode') or 'off') != 'paid':
        return None
    if editing == 'prices' and not access.plans_of(chat):
        return 1
    if editing not in ('prices', 'terms') and not access.ready_to_pay(chat):
        return 2
    return None


def _foreign_notice(chat: dict, currency: str, language_code: str | None) -> str:
    return _text(['errors', 'prices_currency', chat['access_provider']], language_code, currency=currency)


async def _render(params: ControllerParams, chat: dict, notice: str | None = None):
    language_code = params['language_code']
    editing = _editing(params)
    mode = chat.get('access_mode') or 'off'
    tariff_id = await Chat.owner_tariff_id(chat['id'])
    paid_tariff = Tariff.is_paid(tariff_id)
    left = await access.sales_left(chat['id'], tariff_id)
    chat_name = html.escape(await Chat.name_of(chat))

    lines = [_text(['title'], language_code, chat_name=chat_name)]
    if notice:
        lines.insert(0, notice)
    rows = []

    def button(key: str, data: dict, **kwargs) -> dict:
        return _button(_text(['buttons', key], language_code, **kwargs), data)

    # One choice for what happens to outsiders: quietly, tell me, by request, paid
    current = access.outsiders_mode(chat)

    def mode_button(choice: str) -> dict:
        mark = _text(['buttons', 'current'], language_code) if choice == current else ''
        lock = _text(['buttons', 'locked'], language_code) if choice == 'paid' and left == 0 else ''
        return _button(mark + lock + _text(['buttons', 'modes', choice], language_code),
                       {'tp': 'acc_mode', 'm': choice})

    rows += [[mode_button('silent'), mode_button('alert')], [mode_button('request'), mode_button('paid')]]
    if mode == 'off':
        lines.append(_text(['intro'], language_code))
        lines.append(_text(['mode', current], language_code))
    else:
        lines.append(_text(['mode', mode], language_code))
        if mode == 'paid':
            plans = access.plans_of(chat)
            lines.append(_text(['prices'], language_code, plans=' · '.join(
                access.plan_text(plan, language_code) for plan in plans)) if plans
                else _text(['prices_none'], language_code))
            provider = chat.get('access_provider') or 'link'
            payment = chat.get('access_payment')
            foreign = access.foreign_currency(chat)
            if foreign is not None:
                lines.append(_foreign_notice(chat, foreign, language_code))
            elif provider != 'link' and access.ready_to_pay(chat):
                lines.append(_text(['payment_provider', provider], language_code,
                                   label=html.escape(chat.get('access_provider_label') or ''),
                                   url=_hook_url(chat)))
            elif provider == 'link' and payment:
                lines.append(_text(['payment'], language_code, payment=html.escape(payment)))
            else:
                lines.append(_text(['payment_none'], language_code))
        terms = chat.get('access_terms')
        lines.append(_text(['terms'], language_code, terms=html.escape(terms)) if terms
                     else _text(['terms_none'], language_code))
        lines.append(_text(['link'], language_code, link=access.join_link(chat['id'])))
        pending = await Requests.pending_count(chat['id'])
        if pending:
            lines.append(_text(['pending'], language_code, count=pending))
        if mode == 'paid' and access.effective_mode(chat, left) != 'paid':
            lines.append(_text(['paid_fallback' if left == 0 else 'paid_incomplete'], language_code))
        elif mode == 'paid' and not paid_tariff:
            lines.append(_text(['free_sales'], language_code, left=left, total=access.FREE_SALES))
        if chat.get('everyone_can_write'):
            lines.append(_text(['everyone_note'], language_code))

        if mode == 'paid':
            rows.append([button('prices', {'tp': 'acc_edit', 'f': 'prices'}),
                         button('payment', {'tp': 'acc_edit', 'f': 'payment'})])
        rows.append([button('terms', {'tp': 'acc_edit', 'f': 'terms'}), button('post', {'tp': 'acc_post'})])
        declined = len(await Requests.declined(chat['id']))
        if pending or declined:
            rows.append([*([button('requests', {'tp': 'acc_requests'}, count=pending)] if pending else []),
                         *([button('declined', {'tp': 'acc_declined'}, count=declined)] if declined else [])])

    if editing:
        # Waiting for the text: the title, the step of the walk through paid entry, the prompt
        lines = lines[:2 if notice else 1]
        step = _wizard_step(chat, editing)
        if step:
            lines.append(_text(['step'], language_code, step=step))
        state = params['state_data'] or {}
        wallet = state.get('wallet') or ''
        unmapped = next((plan for plan in access.plans_of(chat) if not plan.get('product_id')), None)
        lines.append(_text(['prompt', editing], language_code, currency=access.CURRENCIES[
            access.default_currency(language_code)]['symbol'], wallet=wallet, settings=yoomoney.SETTINGS_URL,
            url=f"{constants.hooks_url}/{yoomoney.NAME}/{hook_key(yoomoney.NAME, wallet)}" if wallet else '',
            plans=', '.join(access.plan_text(plan, language_code) for plan in access.plans_of(chat)),
            plan=access.plan_text(unmapped, language_code) if unmapped else ''))
        rows = []
        if editing == 'payment':
            # A link is typed; a provider that confirms payments is picked
            rows.append([button('use_cryptobot', {'tp': 'acc_edit', 'f': 'cryptobot'})])
            rows.append([button('use_yoomoney', {'tp': 'acc_edit', 'f': 'yoomoney_wallet'})])
            rows.append([button('use_tribute', {'tp': 'acc_edit', 'f': 'tribute_key'})])
        elif editing == 'tribute_map':
            rows += [[_button(product['name'], {'tp': 'acc_map', 'p': product['id']})]
                     for product in state.get('products', [])[:20]]
        elif editing in ('cryptobot', 'yoomoney_wallet', 'yoomoney_secret', 'tribute_key'):
            rows.append([button('other_ways', {'tp': 'acc_edit', 'f': 'payment'})])
        rows.append([button('cancel', {'tp': 'acc_cancel'})])
    else:
        rows.append([go_back_inline_button(language_code)])

    if mode == 'paid' and access.effective_mode(chat, left) == 'paid':
        await onboarding.step(params['message'].chat.id, params['message'].chat.username, 'paid_entry',
                              await Chat.name_of(chat), anyone=True, group=chat['service_id'])
    await message_sender(params['message'].chat.id, message_structures=[{
        'type': 'text', 'text': "\n\n".join(lines), 'reply_markup': rows, 'parse_mode': 'HTML',
        'disable_web_page_preview': True}])


async def page(params: ControllerParams):
    call, message = params['call'], params['message']
    chat = await _chat(params)
    if chat is None:
        await notify(call, message, localization.get_message(['chat', 'errors', 'not_found'],
                                                             params['language_code']))
        return False

    # A text typed in reply to a prompt
    if call is None and message.text is not None and not message.text.startswith('/'):
        editing = _editing(params)
        if editing is None:
            await _render(params, chat, notice=_text(['errors', 'not_editing'], params['language_code']))
            return
        await _save(params, chat, editing, message.text.strip())
        return

    # Opening the page (or coming back to it) drops a prompt left unanswered
    _set_editing(params, None)
    await _render(params, chat)


async def _save(params: ControllerParams, chat: dict, editing: str, text: str):
    language_code = params['language_code']

    def error(notice: str):
        return _render(params, chat, notice=notice)

    if editing == 'cryptobot':
        await _connect_cryptobot(params, chat, text)
        return
    if editing in ('yoomoney_wallet', 'yoomoney_secret'):
        await _connect_yoomoney(params, chat, editing, text)
        return
    if editing == 'tribute_key':
        await _connect_tribute(params, chat, text)
        return
    if editing == 'tribute_map':
        await _render(params, chat, notice=_text(['errors', 'pick_product'], language_code))
        return

    if editing == 'prices':
        plans, bad = access.parse_plans(text, access.default_currency(language_code))
        if bad or not plans:
            await error(_text(['errors', 'prices_bad'], language_code,
                              lines=html.escape('\n'.join(bad or [text]))))
            return
        foreign = access.foreign_currency(chat, plans)
        if foreign is not None:
            await error(_foreign_notice(chat, foreign, language_code))
            return
        chat = await Chat.update_settings(chat['id'], {'access_plans': json.dumps(plans)})
        # The walk through paid entry: the way to pay comes next if there is none
        _set_editing(params, 'payment' if not access.ready_to_pay(chat) else None)
    else:
        limit = access.PAYMENT_LENGTH if editing == 'payment' else access.TERMS_LENGTH
        if len(text) > limit:
            await error(_text(['errors', 'too_long'], language_code, length=len(text), max=limit))
            return
        if editing == 'payment':
            # The owner's own link or requisites: they confirm each payment
            chat = await Chat.update_settings(chat['id'], {'access_provider': 'link', 'access_payment': text})
        else:
            chat = await Chat.update_settings(chat['id'], {'access_terms': None if text == '-' else text})
        _set_editing(params, None)
    await _render(params, chat, notice='✅ ' + _text(['toasts', 'saved'], language_code))


async def _connect_cryptobot(params: ControllerParams, chat: dict, token: str):
    """The token of the owner's Crypto Pay app: checked with getMe, kept encrypted, its message deleted."""
    language_code, message = params['language_code'], params['message']
    await _delete_typed(params)
    try:
        label = await cryptobot.connect(token.strip())
    except cryptobot.ProviderError as e:
        cryptobot.log_error('the token did not work', e)
        await _render(params, chat, notice=_text(['errors', 'cryptobot_token'], language_code))
        return
    chat = await Chat.update_settings(chat['id'], {
        'access_provider': cryptobot.NAME, 'access_secret': seal(token.strip()), 'access_provider_label': label})
    _set_editing(params, 'prices' if access.foreign_currency(chat) else None)
    await _render(params, chat, notice=_text(['toasts', 'cryptobot_connected'], language_code,
                                             label=html.escape(label)))


def _hook_url(chat: dict) -> str:
    provider = chat.get('access_provider') or ''
    return f"{constants.hooks_url}/{provider}/{chat.get('access_hook_key')}" if chat.get('access_hook_key') else ''


async def _delete_typed(params: ControllerParams):
    """A secret typed into the chat does not stay there."""
    message = params['message']
    try:
        await bot.delete_message(message.chat.id, message.message_id)
    except (telegram_exceptions.TelegramBadRequest, telegram_exceptions.TelegramForbiddenError):
        pass


async def _connect_yoomoney(params: ControllerParams, chat: dict, editing: str, text: str):
    """The wallet, then (with the address to set in YooMoney) the secret of its HTTP notifications."""
    language_code = params['language_code']
    if editing == 'yoomoney_wallet':
        wallet = yoomoney.parse_wallet(text)
        if wallet is None:
            await _render(params, chat, notice=_text(['errors', 'yoomoney_wallet'], language_code))
            return
        _set_editing(params, 'yoomoney_secret', wallet=wallet)
        await _render(params, chat)
        return

    await _delete_typed(params)
    wallet = (params['state_data'] or {}).get('wallet')
    secret = text.strip()
    if not wallet:
        _set_editing(params, 'yoomoney_wallet')
        await _render(params, chat)
        return
    if len(secret) < 8 or ' ' in secret:
        await _render(params, chat, notice=_text(['errors', 'yoomoney_secret'], language_code))
        return
    chat = await Chat.update_settings(chat['id'], {
        'access_provider': yoomoney.NAME, 'access_secret': seal(json.dumps({'wallet': wallet, 'secret': secret})),
        'access_hook_key': hook_key(yoomoney.NAME, wallet), 'access_provider_label': f'{wallet[:4]}…{wallet[-4:]}'})
    rubles = access.foreign_currency(chat) is None
    _set_editing(params, None if rubles else 'prices')
    await _render(params, chat, notice=_text(['toasts', 'yoomoney_connected' if rubles else 'yoomoney_rubles'],
                                             language_code))


async def _connect_tribute(params: ControllerParams, chat: dict, api_key: str):
    """The API key: checked by listing the owner's digital products, then each term is mapped to one."""
    language_code = params['language_code']
    await _delete_typed(params)
    api_key = api_key.strip()
    try:
        products = await tribute.products(api_key)
    except tribute.ProviderError as e:
        tribute.log_error('the API key did not work', e)
        await _render(params, chat, notice=_text(['errors', 'tribute_key'], language_code))
        return
    if not products:
        await _render(params, chat, notice=_text(['errors', 'tribute_no_products'], language_code))
        return
    known = {str(product['id']) for product in products}
    plans = [plan if str(plan.get('product_id')) in known
             else {key: value for key, value in plan.items() if key not in ('product_id', 'product_name', 'url')}
             for plan in access.plans_of(chat)]
    chat = await Chat.update_settings(chat['id'], {
        'access_provider': tribute.NAME, 'access_secret': seal(json.dumps({'api_key': api_key})),
        'access_hook_key': hook_key(tribute.NAME, api_key), 'access_provider_label': 'Tribute',
        'access_plans': json.dumps(plans)})
    await _next_mapping(params, chat, products)


async def _next_mapping(params: ControllerParams, chat: dict, products: list[dict]):
    language_code = params['language_code']
    if any(not plan.get('product_id') for plan in access.plans_of(chat)):
        _set_editing(params, 'tribute_map', products=products)
        await _render(params, chat)
        return
    _set_editing(params, None)
    await _render(params, chat, notice=_text(['toasts', 'tribute_connected'], language_code, url=_hook_url(chat)))


async def map_product(params: ControllerParams):
    """A product of Tribute for the first term without one."""
    chat = await _chat(params)
    if chat is None:
        return
    state = params['state_data'] or {}
    products = state.get('products', [])
    product = next((p for p in products if str(p['id']) == str(state.get('p'))), None)
    await params['call'].answer()
    if product is None:
        await _render(params, chat)
        return
    plans = access.plans_of(chat)
    for plan in plans:
        if not plan.get('product_id'):
            plan.update({'product_id': product['id'], 'product_name': product['name'], 'url': product['link']})
            break
    chat = await Chat.update_settings(chat['id'], {'access_plans': json.dumps(plans)})
    await _next_mapping(params, chat, products)


async def set_mode(params: ControllerParams):
    call, language_code = params['call'], params['language_code']
    chat = await _chat(params)
    if chat is None:
        return
    mode = params['state_data'].get('m')
    if mode not in access.OUTSIDER_MODES:
        return
    if mode == 'paid' and await access.sales_left(chat['id'], await Chat.owner_tariff_id(chat['id'])) == 0:
        await notify(call, params['message'], _text(['errors', 'paid_only'], language_code), alert=True)
        return
    # Quietly and "tell me" are no way in, only the owner's alerts on or off
    settings = {'access_mode': mode} if mode in ('request', 'paid') else {
        'access_mode': 'off', 'owner_alerts': mode == 'alert'}
    chat = await Chat.update_settings(chat['id'], settings)
    # Paid entry without prices: straight to typing them
    _set_editing(params, 'prices' if mode == 'paid' and not access.plans_of(chat) else None)
    await notify(call, params['message'], _text(['toasts', f'{mode}_on'], language_code))
    await _render(params, chat)


async def edit(params: ControllerParams):
    chat = await _chat(params)
    if chat is None:
        return
    field = params['state_data'].get('f')
    _set_editing(params, field if field in EDITABLE else None)
    await params['call'].answer()
    await _render(params, chat)


async def cancel(params: ControllerParams):
    chat = await _chat(params)
    if chat is None:
        return
    _set_editing(params, None)
    await params['call'].answer()
    await _render(params, chat)


async def post(params: ControllerParams):
    """What "Button in the group" does, before it does it: the message the members will see, then "Post"."""
    language_code = params['language_code']
    chat = await _chat(params)
    if chat is None:
        return
    text = _text(['post_confirm'], language_code, chat_name=html.escape(await Chat.name_of(chat)),
                 text=html.escape(localization.get_message(['access', 'group_post', 'text_ads' if ads.mode_on(chat) else 'text'], language_code)),
                 button=html.escape(localization.get_message(['access', 'group_post', 'button'], language_code)))
    await message_sender(params['message'].chat.id, message_structures=[{
        'type': 'text', 'text': text, 'parse_mode': 'HTML', 'reply_markup': [
            [_button(_text(['buttons', 'post_go'], language_code), {'tp': 'acc_post_go'})],
            [_button(_text(['buttons', 'cancel'], language_code), {'tp': 'acc_cancel'})]]}])


def _post_key(chat_id: int) -> str:
    return f'group_post:{chat_id}'


async def post_go(params: ControllerParams):
    """The message in the group with a button to the group's page in the bot, pinned if the bot may pin; the one
    posted before is deleted, so that the group has one."""
    call, language_code = params['call'], params['language_code']
    chat = await _chat(params)
    if chat is None:
        return
    # The members read it in the group: in the owner's language, the group's most likely one
    markup = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
        text=localization.get_message(['access', 'group_post', 'button'], language_code),
        url=access.join_link(chat['id']))]])
    storage = Storage().connection
    previous = storage.get(_post_key(chat['id']))
    if previous:
        try:
            await bot.delete_message(int(chat['service_id']), int(previous))
        except (telegram_exceptions.TelegramBadRequest, telegram_exceptions.TelegramForbiddenError):
            pass  # deleted by hand already, or too old for the bot to delete
    try:
        sent = await bot.send_message(int(chat['service_id']), localization.get_message(
            ['access', 'group_post', 'text_ads' if ads.mode_on(chat) else 'text'], language_code), reply_markup=markup)
    except (telegram_exceptions.TelegramBadRequest, telegram_exceptions.TelegramForbiddenError) as e:
        logger.warning('Cannot post the way in to a group', chat['service_id'], e)
        await notify(call, params['message'], _text(['toasts', 'post_failed'], language_code), alert=True)
        return
    try:
        await bot.pin_chat_message(int(chat['service_id']), sent.message_id, disable_notification=True)
        toast = 'posted'
    except (telegram_exceptions.TelegramBadRequest, telegram_exceptions.TelegramForbiddenError):
        toast = 'posted_unpinned'
    storage.set(_post_key(chat['id']), sent.message_id)
    await notify(call, params['message'], _text(['toasts', toast], language_code), alert=toast != 'posted')
    await _render(params, chat)


async def declined(params: ControllerParams):
    """Those declined in the last days, below the page, each with Undo: the request waits again and the mute is
    lifted."""
    call, language_code = params['call'], params['language_code']
    chat = await _chat(params)
    if chat is None:
        return
    found = await Requests.declined(chat['id'])
    if not found:
        await notify(call, params['message'], _text(['toasts', 'no_declined'], language_code))
        return
    await notify(call, params['message'], _text(['toasts', 'declined_sent'], language_code))
    named = {**chat, 'name': await Chat.name_of(chat)}
    for request in found:
        await send_declined(named, request, params['message'].chat.id, language_code)


async def requests(params: ControllerParams):
    """The requests waiting for an answer, again, below the page: one message each, with its buttons."""
    call, language_code = params['call'], params['language_code']
    chat = await _chat(params)
    if chat is None:
        return
    waiting = await Requests.pending(chat['id'])
    if not waiting:
        await notify(call, params['message'], _text(['toasts', 'no_requests'], language_code))
        return
    await notify(call, params['message'], _text(['toasts', 'requests_sent'], language_code))
    named = {**chat, 'name': await Chat.name_of(chat)}
    for request in waiting:
        await send_request(named, request, only_to=params['message'].chat.id)
