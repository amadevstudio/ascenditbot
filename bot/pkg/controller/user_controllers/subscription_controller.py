from aiogram.exceptions import TelegramAPIError

from framework.controller import state_data
from framework.controller.message_tools import message_sender, go_back_inline_button, notify, go_back_inline_markup
from framework.controller.types import ControllerParams
from lib.language import localization
from pkg.controller.user_controllers.common_controller import raise_error
from pkg.service import onboarding
from pkg.service.payment import BalanceHandler, Payment
from pkg.service.tariff import Tariff
from pkg.service.telegram_stars import TelegramStarsPayment
from pkg.service.user import User
from pkg.service.user_storage import UserStorage
from pkg.system.logger import logger
from pkg.template.tariff.common import build_subscription_info, channels_count_text, price_text
from project import constants


async def page(params: ControllerParams):
    call, message = params['call'], params['message']

    user_id = await User.get_id_by_service_id(message.chat.id)

    tariff_message = localization.get_message(['subscription', 'show', 'text'], params['language_code'])

    referral_link = User.generate_referral_link(message.chat.id)
    tariff_message += "\n\n" + localization.get_message(
        ['subscription', 'referral'], params['language_code'], referral_link=referral_link)

    tariff_message += "\n\n" + localization.get_message(['tariffs', 'current'], params['language_code'])
    user_tariff_info = await Tariff.user_tariff_info(user_id)
    tariff_message += "\n\n" + build_subscription_info(user_tariff_info, params['language_code'])

    reply_markup = []
    choose_tariff_button = {
        'text': localization.get_message(['subscription', 'buttons', 'choose_tariff'], params['language_code']),
        'callback_data': {'tp': 'tariffs'}}
    reply_markup.append([choose_tariff_button])
    replenish_button = {
        'text': localization.get_message(['subscription', 'buttons', 'fund'], params['language_code']),
        'callback_data': {'tp': 'fund'}}
    reply_markup.append([replenish_button])
    reply_markup.append([go_back_inline_button(params['language_code'])])

    message_structures = [{
        'type': 'text',
        'text': tariff_message,
        'reply_markup': reply_markup,
        'parse_mode': 'HTML',
        'disable_web_page_preview': True
    }]
    await message_sender(message.chat.id, message_structures=message_structures)


async def tariffs(params: ControllerParams):
    call, message = params['call'], params['message']

    user_id = await User.get_id_by_service_id(message.chat.id)
    user_tariff_info = await Tariff.user_tariff_info(user_id)

    available_tariffs = await Tariff.tariffs_info(user_id)

    await onboarding.step(message.chat.id, message.chat.username, 'tariffs')

    tariffs_message = localization.get_message(['tariffs', 'index'], params['language_code'])
    reply_markup = []

    # A price in Stars is not set for every tariff: those are sold in the base currency
    known = {tariff['id'] for tariff in available_tariffs}
    available_tariffs = [*available_tariffs, *(
        tariff for tariff in await Tariff.tariffs_info_by_currency(constants.base_currency)
        if tariff['id'] not in known)]

    for tariff in available_tariffs:
        name = localization.get_message(['tariffs', 'list', tariff['id']], params['language_code'])
        price = price_text(tariff['price'], tariff['currency_code'], tariff.get('minor_units', 2))
        if tariff['id'] != Tariff.FREE_TARIFF_ID:
            tariffs_message += "\n\n" + localization.get_message(
                ['tariffs', 'line'], params['language_code'], name=name, price=price,
                groups=channels_count_text(tariff['channels_count'], params['language_code']).lower())
            name += f" – {price}"

        if tariff['id'] == user_tariff_info['tariff_id']:
            name = '* ' + name + ' ' + localization.get_message(
                ['tariffs', 'info', 'selected'], params['language_code'])
        reply_markup.append([{'text': name, 'callback_data': {'tp': 'change_tariff', 'id': tariff['id']}}])

    tariffs_message += "\n\n" + localization.get_message(['tariffs', 'features'], params['language_code'])
    tariffs_message += "\n\n" + localization.get_message(['tariffs', 'current'], params['language_code'])
    tariffs_message += "\n" + build_subscription_info(user_tariff_info, params['language_code'])

    reply_markup.append([go_back_inline_button(params['language_code'])])

    await message_sender(message.chat.id, message_structures=[{
        'type': 'text',
        'text': tariffs_message,
        'reply_markup': reply_markup,
        'parse_mode': 'HTML'
    }])


async def change_tariff(params: ControllerParams):
    """A tariff picked: on at once when the balance covers it (or it is a cheaper one), else the ways to pay. The
    current one picked again: a month more."""
    call, message, current_state_data = params['call'], params['message'], params['state_data']

    chosen_tariff_id = current_state_data.get('id', None)

    user_id = await User.get_id_by_service_id(message.chat.id)

    if user_id is None:
        await raise_error(call, message, 'user_none')
        return

    charge_event_key = f"tariff-callback:{call.id}" if call is not None else None
    info = await Tariff.user_tariff_info(user_id)
    chosen = await Tariff.tariff_info_by_currency(chosen_tariff_id, info['currency_code'])
    if chosen_tariff_id == info['tariff_id'] == Tariff.FREE_TARIFF_ID:
        result = {'error': 'already_chosen'}
    elif chosen is not None and chosen['price'] < info['price']:
        result = await Tariff.change(user_id, chosen_tariff_id, charge_event_key=charge_event_key)
    elif chosen_tariff_id == info['tariff_id']:
        result = {'error': 'not_enough_balance'}  # the balance renews it by itself: paying now is for more days
    else:
        result = await Tariff.buy(user_id, chosen_tariff_id, info['currency_code'], charge_event_key)

    if 'error' in result:
        if result['error'] in ('not_enough_balance', 'unavailable'):
            await payment_page(params, user_id, chosen_tariff_id)
        else:
            await notify(call, message, localization.get_message(
                ['subscription', 'errors', result['error']], params['language_code']), alert=True)
        return False

    await notify(call, message, localization.get_message(['subscription', 'updated'], params['language_code']))
    await tariffs(params)


async def payment_page(params: ControllerParams, user_id: int, tariff_id: int):
    """The ways to pay for a month of the tariff, each a link that opens the payment: Stars every month or once,
    and a card for Russian speakers. The tariff turns on when the payment comes."""
    call, message, language_code = params['call'], params['message'], params['language_code']
    user = await User.get_by_id(user_id)

    def text(key: str, **kwargs) -> str:
        return localization.get_message(['tariffs', 'pay', key], language_code, **kwargs)

    name = localization.get_message(['tariffs', 'list', tariff_id], language_code)
    rows, groups = [], ''

    stars = await Tariff.tariff_info_by_currency(tariff_id, TelegramStarsPayment.CURRENCY_CODE)
    if stars is not None and stars['price']:
        groups = channels_count_text(stars['channels_count'], language_code).lower()
        for subscription in (True, False):
            try:
                rows.append([{
                    'text': text('stars_monthly' if subscription else 'stars_once', amount=stars['price']),
                    'url': await TelegramStarsPayment.tariff_link(
                        user_id, stars, f"{constants.bot_name}: {groups}", text('description', groups=groups),
                        subscription)}])
            except TelegramAPIError as e:
                logger.error(e, 'Cannot make a Stars payment link')

    by_card = constants.base_currency if (language_code or '').startswith('ru') or not rows else None
    card = await Tariff.tariff_info_by_currency(tariff_id, by_card) if by_card is not None else None
    if card is not None and card['price']:
        groups = channels_count_text(card['channels_count'], language_code).lower()
        link = Payment.generate_payment_link(
            Tariff.format_amount(card['price'], card['minor_units']), user, by_card, Payment.get_fund_service())
        if isinstance(link, str):
            rows.append([{'text': text('card', price=price_text(card['price'], by_card, card['minor_units'])),
                          'url': link}])

    if not rows:
        await raise_error(call, message, 'unexpected')
        return

    BalanceHandler.remember_choice(user_id, tariff_id)
    await onboarding.step(message.chat.id, message.chat.username, 'payment', groups, anyone=True)

    rows.append([{'text': text('back'), 'callback_data': {'tp': 'tariffs'}}])
    if call is not None:
        await call.answer()
    await message_sender(message.chat.id, message_structures=[{
        'type': 'text', 'text': text('page', name=name, groups=groups), 'parse_mode': 'HTML', 'reply_markup': rows}])


async def fund_balance_page(params: ControllerParams):
    call, message = params['call'], params['message']

    message_text = localization.get_message(
        ['subscription', 'fund', 'page'], params['language_code'])
    message_text += "\n\n" + localization.get_message(
        ['subscription', 'show', 'balance_warning'], params['language_code'])

    reply_markup = []
    for currency in await Tariff.enabled_currencies():
        reply_markup.append([{
            'text': currency['title'],
            'callback_data': {'tp': 'fund_currency', 'currency': currency['code']}
        }])

    reply_markup.append([go_back_inline_button(params['language_code'])])

    await message_sender(message.chat.id, message_structures=[{
        'type': 'text',
        'text': message_text,
        'reply_markup': reply_markup,
        'parse_mode': 'HTML'
    }])


async def fund_currency_page(params: ControllerParams):
    call, message, current_state_data = params['call'], params['message'], params['state_data']

    user = await User.find_by_service_id(message.chat.id)
    currency_code = current_state_data.get('currency', None)
    if currency_code is None:
        currency_code = await Tariff.currency_code_for_user(user['id'])

    UserStorage.add_user_state_data(message.chat.id, 'fund_currency', {'currency': currency_code})

    available_tariffs = await Tariff.tariffs_info_by_currency(currency_code)

    message_text = localization.get_message(
        ['subscription', 'fund', 'currency_page'], params['language_code'], currency=currency_code)
    message_text += "\n\n" + localization.get_message(
        ['subscription', 'fund', 'page'], params['language_code'])

    reply_markup = []
    reply_markup_row_buffer = []

    for tariff in available_tariffs:
        if tariff['price'] == 0:
            continue

        reply_markup_row_buffer.append({
            'text': f"{Tariff.format_amount(tariff['price'], tariff.get('minor_units', 2))} {currency_code}",
            'callback_data': {
                'tp': 'fund_amount',
                'amount': tariff['price'],
                'currency': currency_code
            }})

        if len(reply_markup_row_buffer) == 3:
            reply_markup.append(reply_markup_row_buffer)
            reply_markup_row_buffer = []

    if len(reply_markup_row_buffer) > 0:
        reply_markup.append(reply_markup_row_buffer)

    reply_markup.append([go_back_inline_button(params['language_code'])])

    await message_sender(message.chat.id, message_structures=[{
        'type': 'text',
        'text': message_text,
        'reply_markup': reply_markup,
        'parse_mode': 'HTML'
    }])


async def fund_link_page(params: ControllerParams):
    call, message, current_state_data = params['call'], params['message'], params['state_data']

    user = await User.find_by_service_id(message.chat.id)
    user_currency_code = state_data.decode_call_data(call).get('currency', None) if call is not None else None
    if user_currency_code is None:
        user_currency_code = current_state_data.get('currency', None)
    if user_currency_code is None:
        user_currency_code = UserStorage.get_user_state_data(message.chat.id, 'fund_currency').get('currency', None)
    if user_currency_code is None:
        user_currency_code = await Tariff.currency_code_for_user(user['id'])

    currency = await Tariff.currency(user_currency_code)
    if currency is None:
        await notify(call, message, localization.get_message(
            ['subscription', 'fund', 'errors', 'wrong_currency'], params['language_code']))
        logger.warning(f"Wrong currency for user with id #{user['id']}, #{user_currency_code}")
        return False

    decoded_call_data = state_data.decode_call_data(call) if call is not None else {}
    if call is not None:
        try:
            amount = int(decoded_call_data.get('amount', 0))
        except (TypeError, ValueError):
            amount = None
    else:
        summa = message.text  # Payment.is_test
        amount = Tariff.parse_amount(summa, currency['minor_units'])

    if amount is None or amount <= 0:
        await notify(call, message, localization.get_message(
            ['subscription', 'fund', 'errors', 'wrong_amount'], params['language_code']))
        return False

    if currency['payment_provider'] == TelegramStarsPayment.PAYMENT_SERVICE:
        await TelegramStarsPayment.send_fund_invoice(
            message.chat.id, user['id'], amount, params['language_code'])
        await notify(call, message, localization.get_message(
            ['subscription', 'fund', 'telegram_stars', 'invoice_sent'], params['language_code']))
        return

    fund_service = Payment.get_fund_service()
    provider_amount = Tariff.format_amount(amount, currency['minor_units'])
    fund_link = Payment.generate_payment_link(provider_amount, user, user_currency_code, fund_service)
    if isinstance(fund_link, dict) and 'error' in fund_link:
        await notify(call, message, localization.get_message(
            ['subscription', 'fund', 'errors', 'wrong_currency'], params['language_code']))
        logger.warning(f"Wrong currency for user with id #{user['id']}, #{user_currency_code}")
        return False

    message_text = localization.get_message(
            ['subscription', 'fund', 'fund_link_message'], params['language_code'], link=fund_link)

    await message_sender(message.chat.id, message_structures=[{
        'type': 'text',
        'text': message_text,
        'reply_markup': go_back_inline_markup(params['language_code'])
    }])
