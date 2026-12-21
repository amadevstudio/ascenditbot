import re
import uuid
from typing import TypedDict

from aiogram.exceptions import TelegramAPIError
from aiogram.types import LabeledPrice

from framework.system import telegram_types
from framework.system.bot_setup import bot
from framework.controller.message_tools import chat_id_sender
from lib.language import localization
from pkg.repository import tariff_repository
from pkg.service.payment import BalanceHandler
from pkg.service.tariff import Tariff
from pkg.service.message_sender import MessageSender
from pkg.service.user import User
from pkg.system.logger import logger
from project import constants


class StarsPayload(TypedDict):
    kind: str
    currency_code: str
    user_id: int
    amount: int
    nonce: str


class TelegramStarsPayment:
    CURRENCY_CODE = 'xtr'
    TELEGRAM_CURRENCY_CODE = 'XTR'
    PAYMENT_SERVICE = 'telegram_stars'

    # What a payment is for, the first part of its payload: the balance (fund), a month of a tariff (once<id>) or a
    # tariff paid every month by Telegram itself until the user cancels it (sub<id>)
    SUBSCRIPTION_SECONDS = 30 * 24 * 3600
    # Telegram charges the next month around the day this one ends: without a margin the tariff would be off for
    # a while each month
    SUBSCRIPTION_MARGIN_DAYS = 2

    @classmethod
    def build_payload(cls, user_id: int, amount: int, kind: str = 'fund') -> str:
        return f"{kind}:{cls.CURRENCY_CODE}:{user_id}:{amount}:{uuid.uuid4().hex}"

    @staticmethod
    def tariff_of(kind: str) -> int | None:
        match = re.fullmatch(r'(?:once|sub)(\d+)', kind)
        return int(match.group(1)) if match else None

    @classmethod
    async def tariff_link(cls, user_id: int, tariff: dict, title: str, description: str, subscription: bool) -> str:
        """A link that opens the payment of a month of the tariff, once or every month."""
        return await bot.create_invoice_link(
            title=title[:32], description=description[:255],
            payload=cls.build_payload(user_id, tariff['price'], f"{'sub' if subscription else 'once'}{tariff['id']}"),
            provider_token='', currency=cls.TELEGRAM_CURRENCY_CODE,
            prices=[LabeledPrice(label=title[:32], amount=tariff['price'])],
            subscription_period=cls.SUBSCRIPTION_SECONDS if subscription else None)

    @classmethod
    def parse_payload(cls, payload: str) -> StarsPayload | None:
        payload_parts = payload.split(':')
        if len(payload_parts) != 5:
            return None

        kind, currency_code, user_id, amount, nonce = payload_parts
        try:
            user_id = int(user_id)
            amount = int(amount)
        except ValueError:
            return None

        return {
            'kind': kind,
            'currency_code': currency_code,
            'user_id': user_id,
            'amount': amount,
            'nonce': nonce
        }

    @classmethod
    async def send_fund_invoice(
            cls, chat_id: int, user_id: int, amount: int, language_code: str) -> None:
        payload = cls.build_payload(user_id, amount)
        title = localization.get_message(
            ['subscription', 'fund', 'telegram_stars', 'invoice_title'], language_code)
        description = localization.get_message(
            ['subscription', 'fund', 'telegram_stars', 'invoice_description'], language_code,
            amount=amount)

        await bot.send_invoice(
            chat_id=chat_id,
            title=title,
            description=description,
            payload=payload,
            provider_token='',
            currency=cls.TELEGRAM_CURRENCY_CODE,
            prices=[LabeledPrice(label=title, amount=amount)]
        )

    @classmethod
    async def validate_payment(
            cls, service_id: int, currency_code: str, amount: int, payload: str) -> tuple[bool, str | None]:
        parsed_payload = cls.parse_payload(payload)
        if parsed_payload is None:
            return False, 'wrong_payload'

        if (parsed_payload['kind'] != 'fund' and cls.tariff_of(parsed_payload['kind']) is None) \
                or parsed_payload['currency_code'] != cls.CURRENCY_CODE:
            return False, 'wrong_payload'

        if currency_code != cls.TELEGRAM_CURRENCY_CODE:
            return False, 'wrong_currency'

        if parsed_payload['amount'] != amount:
            return False, 'wrong_amount'

        user = await User.get_by_id(parsed_payload['user_id'])
        if user is None or str(user['service_id']) != str(service_id):
            return False, 'wrong_user'

        return True, None

    @classmethod
    async def pre_checkout(cls, pre_checkout_query):
        is_valid, error = await cls.validate_payment(
            pre_checkout_query.from_user.id,
            pre_checkout_query.currency,
            pre_checkout_query.total_amount,
            pre_checkout_query.invoice_payload
        )

        if is_valid:
            await bot.answer_pre_checkout_query(pre_checkout_query.id, ok=True)
            return

        language_code = pre_checkout_query.from_user.language_code
        error_message = localization.get_message(
            ['subscription', 'fund', 'telegram_stars', 'checkout_error'], language_code)
        await bot.answer_pre_checkout_query(
            pre_checkout_query.id,
            ok=False,
            error_message=error_message
        )
        logger.warning('Telegram Stars pre-checkout rejected', error, pre_checkout_query)

    @classmethod
    async def successful_payment(cls, message: telegram_types.Message):
        payment = message.successful_payment
        is_valid, error = await cls.validate_payment(
            message.from_user.id,
            payment.currency,
            payment.total_amount,
            payment.invoice_payload
        )
        if not is_valid:
            logger.warning('Telegram Stars successful payment rejected', error, message)
            return

        parsed_payload = cls.parse_payload(payment.invoice_payload)
        if parsed_payload is None:
            logger.warning('Telegram Stars successful payment payload parse failed', message)
            return

        tariff_id = cls.tariff_of(parsed_payload['kind'])
        first_of_subscription = tariff_id is not None and bool(payment.is_first_recurring)
        # Subscribed anew (another tariff, or the same one again): the older subscriptions must not be charged too
        replaced = await tariff_repository.stars_subscriptions(parsed_payload['user_id']) \
            if first_of_subscription else []

        await BalanceHandler.funding({
            **({'tariff_id': tariff_id, 'extra_days': cls.SUBSCRIPTION_MARGIN_DAYS if first_of_subscription else 0}
               if tariff_id is not None else {}),
            'amount': payment.total_amount,
            'currency': cls.CURRENCY_CODE,
            'user_id': parsed_payload['user_id'],
            'service': cls.PAYMENT_SERVICE,
            'id': payment.telegram_payment_charge_id,
            'invoice_payload': payment.invoice_payload
        })

        for charge_id in replaced:
            if charge_id == payment.telegram_payment_charge_id:
                continue  # this very payment, told twice
            try:
                await bot.edit_user_star_subscription(
                    user_id=message.from_user.id, telegram_payment_charge_id=charge_id, is_canceled=True)
            except TelegramAPIError as e:
                # Cancelled by the user already, most likely. If not, they would pay twice: someone has to look
                logger.warning('Telegram Stars: cannot cancel the replaced subscription', charge_id, e)
                await MessageSender.notify_admins(
                    f"Stars: cannot cancel the replaced subscription of user {parsed_payload['user_id']}, "
                    f"charge {charge_id}: {e}")

    # A payment refunded by Telegram (or by the bot through refundStarPayment): the Stars went back to the user, so
    # the balance they bought goes too. Written to the history as a negative payment under its own service, with
    # the same charge id, so a repeated update takes nothing twice. A payment that bought a month of a tariff takes that
    # month back instead. The balance may go below zero: the tariff then
    # is not renewed until it is paid back. A referrer's reward days stay.
    REFUND_SERVICE = 'telegram_stars_refund'

    @classmethod
    async def refunded_payment(cls, message: telegram_types.Message):
        refund = message.refunded_payment
        parsed_payload = cls.parse_payload(refund.invoice_payload)
        user = await User.get_by_id(parsed_payload['user_id']) if parsed_payload else None
        if refund.currency != cls.TELEGRAM_CURRENCY_CODE or user is None \
                or str(user['service_id']) != str(message.from_user.id):
            logger.warning('Telegram Stars refund not matched to a user', refund, message.from_user.id)
            await MessageSender.notify_admins(
                f"Stars refund not matched: {refund.total_amount} {refund.currency} from tg {message.from_user.id}, "
                f"charge {refund.telegram_payment_charge_id}")
            return

        result = await Tariff.add_amount_with_payment_history(user['id'], -refund.total_amount, cls.CURRENCY_CODE, {
            'user_id': user['id'],
            'payment_service': cls.REFUND_SERVICE,
            'amount': -refund.total_amount,
            'currency_code': cls.CURRENCY_CODE,
            'external_payment_id': refund.telegram_payment_charge_id,
            'invoice_payload': refund.invoice_payload,
        })
        if result is None:
            logger.warning('Telegram Stars refund already processed', refund)
            return

        if await tariff_repository.bought_with(
                user['id'], cls.PAYMENT_SERVICE, refund.telegram_payment_charge_id):
            await tariff_repository.take_days(user['id'], constants.tariff_duration_days)
            result['balance'] = await Tariff.add_amount(user['id'], refund.total_amount, cls.CURRENCY_CODE)

        logger.warning('Telegram Stars refund', user['id'], refund.total_amount, result['balance'])
        await chat_id_sender(int(user['service_id']), message_structures=[{
            'type': 'text',
            'text': localization.get_message(
                ['subscription', 'fund', 'telegram_stars', 'refunded'], user['language_code'],
                amount=refund.total_amount, balance=result['balance']),
        }])
        await MessageSender.notify_admins(
            f"Stars refund: user {user['id']}, {refund.total_amount} XTR, new balance {result['balance']} XTR")
