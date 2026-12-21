import datetime
from decimal import Decimal, InvalidOperation, ROUND_DOWN
from typing import Generator

from pkg.repository import tariff_repository
from pkg.repository.tariff_repository import UserTariffInfoInterface, TariffInfoInterface, ProcessSubscriptionInterface
from pkg.service.service import Service

from project import constants
from project.types import UserTariffConnectionInterface, ErrorDictInterface, PaymentHistoryInterface, UserInterface, \
    CurrencyInterface


class Tariff(Service):
    # Moderates one chat for free, forever (tariffs.channels_count = 1 since 2026-11)
    FREE_TARIFF_ID = 0

    @staticmethod
    def is_paid(tariff_id: int | None) -> bool:
        """A paid tariff (or its trial): the paid features of groups work."""
        return tariff_id is not None and tariff_id != Tariff.FREE_TARIFF_ID

    @staticmethod
    async def tariff_info(tariff_id: int, user_id: int) -> TariffInfoInterface:
        tariff_info = await tariff_repository.tariff_info(tariff_id, user_id)

        if tariff_info is None:
            user_base_currency_code = await tariff_repository.get_currency_code_for_user(user_id)
            tariff_info: TariffInfoInterface = {
                'id': 0,
                'channels_count': 0,
                'currency_code': user_base_currency_code,
                'currency_title': user_base_currency_code.upper(),
                'minor_units': 2,
                'payment_provider': 'robokassa.ru',
                'price': 0
            }

        return tariff_info

    @staticmethod
    def user_amount(price: int, accuracy: int = 0, ndigits: int = 2) -> float:
        return Tariff.format_amount(price, minor_units=2, accuracy=accuracy, ndigits=ndigits)

    @staticmethod
    def format_amount(amount: int, minor_units: int = 2, accuracy: int = 0, ndigits: int | None = None) -> int | float:
        if ndigits is None:
            ndigits = minor_units

        divider = Decimal(10) ** minor_units
        quantum = Decimal(1) if minor_units == 0 else Decimal(1) / (Decimal(10) ** ndigits)
        rounded = (Decimal(int(amount) + int(accuracy)) / divider).quantize(quantum, rounding=ROUND_DOWN)

        integer_value = int(rounded)
        if rounded == integer_value:
            return integer_value

        return float(rounded)

    @staticmethod
    def parse_amount(amount: str | int | float, minor_units: int = 2) -> int | None:
        try:
            decimal_amount = Decimal(str(amount).replace(',', '.'))
        except (InvalidOperation, ValueError):
            return None

        if decimal_amount <= 0:
            return None

        quantum = Decimal(1) if minor_units == 0 else Decimal(1) / (Decimal(10) ** minor_units)
        if decimal_amount != decimal_amount.quantize(quantum):
            return None

        return int(decimal_amount * (Decimal(10) ** minor_units))

    @staticmethod
    async def user_tariff_info(user_id: int) -> UserTariffInfoInterface:
        tariff_info: UserTariffInfoInterface = await tariff_repository.user_tariff_info(user_id)
        if tariff_info is None:
            user_base_currency_code = await tariff_repository.get_currency_code_for_user(user_id)
            tariff_info = {
                'channels_count': 0,
                'currency_code': user_base_currency_code,
                'currency_title': user_base_currency_code.upper(),
                'minor_units': 2,
                'payment_provider': 'robokassa.ru',
                'price': 0,
                'balance': 0,
                'balances': await tariff_repository.user_balances(user_id),
                'end_date': None,
                'user_id': user_id,
                'tariff_id': 0,
                'trial_was_activated': False
            }

        # A subscription in Stars renews the tariff by itself: Telegram charges it, not the balance
        return {**tariff_info, 'auto_renewed': bool(await tariff_repository.stars_subscriptions(user_id))}

    # @staticmethod
    # def tariffs() -> list[TariffInterface]:
    #     return tariff_repository.tariffs()

    @staticmethod
    async def tariffs_info(user_id: int) -> list[TariffInfoInterface]:
        return await tariff_repository.tariffs_info(user_id)

    @staticmethod
    async def tariffs_info_by_currency(currency_code: str) -> list[TariffInfoInterface]:
        return await tariff_repository.tariffs_info_by_currency(currency_code)

    # @staticmethod
    # async def find(tariff_id: int) -> TariffInfoInterface | None:
    #     return await tariff_repository.find(tariff_id)

    @staticmethod
    async def initiate(user_id: int) -> UserTariffConnectionInterface:
        current_tariff = await tariff_repository.user_subscription(user_id)
        if current_tariff is not None:
            return current_tariff

        subscription: UserTariffConnectionInterface = {
            'user_id': user_id,
            'tariff_id': 0,
            'payment_currency_code': await tariff_repository.currency_code_for_user(user_id),
            'end_date': None,
            'trial_was_activated': False
        }

        return await tariff_repository.update_subscription(subscription, create=True)

    @staticmethod
    async def activate_trial(user_tariff_info: UserTariffInfoInterface) -> None | UserTariffConnectionInterface:
        if user_tariff_info['trial_was_activated'] is True:
            return None

        has_balance = any(balance['balance'] != 0 for balance in user_tariff_info.get('balances', []))
        if has_balance or user_tariff_info['end_date'] is not None \
                or user_tariff_info['tariff_id'] != 0:
            subscription: UserTariffConnectionInterface = {
                'user_id': user_tariff_info['user_id'],
                'trial_was_activated': True
            }
            return await tariff_repository.update_subscription(subscription)

        trial_tariff = await Tariff.tariff_info(constants.tariff_free_trail_id, user_tariff_info['user_id'])

        subscription: UserTariffConnectionInterface = {
            'user_id': user_tariff_info['user_id'],
            'tariff_id': trial_tariff['id'],
            'payment_currency_code': user_tariff_info['currency_code'],
            'end_date':
                datetime.datetime.now()
                + datetime.timedelta(days=constants.tariff_free_trail_days),
            'trial_was_activated': True
        }

        return await tariff_repository.update_subscription(subscription)

    @staticmethod
    async def change(user_id: int, chosen_tariff_id: int, force=False, charge_event_key: str | None = None) \
            -> UserTariffConnectionInterface | ErrorDictInterface:
        user_subscription = await Tariff.user_tariff_info(user_id)
        if user_subscription['tariff_id'] == chosen_tariff_id:
            return {'error': 'already_chosen'}

        chosen_tariff = await Tariff.tariff_info(chosen_tariff_id, user_id)
        user_tariff = await Tariff.tariff_info(user_subscription['tariff_id'], user_id)

        # How many the user must pay
        if force is False:
            if user_subscription['tariff_id'] == 0:
                change_sum = chosen_tariff['price']
                new_subscription_end_date = datetime.datetime.now() + datetime.timedelta(
                    days=constants.tariff_duration_days)

            else:
                # Do not take into account the current day, since part of it has passed, charge again
                if user_subscription['end_date'] is None:
                    days_left = constants.tariff_duration_days
                else:
                    days_left = (user_subscription['end_date'] - datetime.datetime.now()).days

                if days_left > 0:
                    # Change sum is positive when chosen tariff is more expensive
                    change_sum = int(
                        (days_left / constants.tariff_duration_days) * chosen_tariff['price']
                        - ((days_left - 1) / constants.tariff_duration_days) * user_tariff['price']
                    )
                else:
                    change_sum = chosen_tariff['price']

                new_subscription_end_date = (None if chosen_tariff['id'] == 0 else user_subscription['end_date'])

            # Days of the free trial are not money: leaving it gives nothing back
            if change_sum < 0 and not await tariff_repository.has_paid(user_id):
                change_sum = 0

            # Can the user pay for the best tariff?
            if change_sum > 0 and user_subscription['balance'] < change_sum:
                return {'error': 'not_enough_balance'}

        else:  # if force is True:
            change_sum = 0
            if user_subscription['tariff_id'] == 0:
                new_subscription_end_date = datetime.datetime.now()
            else:
                new_subscription_end_date = (None if chosen_tariff['id'] == 0 else user_subscription['end_date'])

        new_subscription: UserTariffConnectionInterface = {
            'user_id': user_id,
            'tariff_id': chosen_tariff['id'],
            'payment_currency_code': user_subscription['currency_code'],
            'end_date': new_subscription_end_date,
        }

        return await tariff_repository.update_subscription_with_balance_delta(
            new_subscription, -change_sum, user_subscription['currency_code'],
            charge_event_key=charge_event_key if force is False else None)

    @staticmethod
    async def buy(user_id: int, tariff_id: int, currency_code: str, event_key: str, price: int | None = None,
                  extra_days: int = 0) -> UserTariffConnectionInterface | ErrorDictInterface:
        """A month of the tariff from the balance in this currency, renewed in it afterwards. Nothing paid or
        promised is lost: the days left (of the trial too) are added, those of another tariff by their worth.
        `price` is what was asked for in the invoice, should the tariff's price have changed since."""
        chosen = await Tariff.tariff_info_by_currency(tariff_id, currency_code)
        if chosen is None or not chosen['price']:
            return {'error': 'unavailable'}
        price = price or chosen['price']
        info = await Tariff.user_tariff_info(user_id)
        balance = next((b['balance'] for b in info.get('balances', []) if b['currency_code'] == currency_code), 0)
        if balance < price:
            return {'error': 'not_enough_balance'}

        now = datetime.datetime.now()
        left = datetime.timedelta()
        if info['tariff_id'] and info['end_date'] is not None and info['end_date'] > now:
            left = info['end_date'] - now
            if info['tariff_id'] != tariff_id:
                # Every tariff has a price in the base currency
                old, new = [(await Tariff.tariff_info_by_currency(some_id, constants.base_currency))['price']
                            for some_id in (info['tariff_id'], tariff_id)]
                left = left * (old / new)
        return await tariff_repository.update_subscription_with_balance_delta({
            'user_id': user_id,
            'tariff_id': tariff_id,
            'payment_currency_code': currency_code,
            'end_date': now + left + datetime.timedelta(days=constants.tariff_duration_days + extra_days),
            'trial_was_activated': True,
        }, -price, currency_code, charge_event_key=event_key)

    @staticmethod
    async def add_amount(user_id: int, amount: int, currency_code: str) -> int:
        return await tariff_repository.increase_amount(user_id, amount, currency_code)

    @staticmethod
    async def prolong(user_id: int, days: int) -> datetime:
        return await tariff_repository.move_end_date(user_id, days)

    @staticmethod
    async def chats_number_satisfactory(user_chat_id: int, strong: bool = True) -> bool:
        return await tariff_repository.chats_number_satisfactory(str(user_chat_id), strong)

    @staticmethod
    async def process_all_subscription_validity() -> Generator[ProcessSubscriptionInterface, None, None]:
        user: ProcessSubscriptionInterface

        async for user in tariff_repository.process_subscriptions():
            yield user

    @staticmethod
    async def users_with_remaining_days(notify_about_days: int) -> Generator[UserInterface, None, None]:
        user: UserInterface

        async for user in tariff_repository.users_with_remaining_days(notify_about_days):
            yield user

    @staticmethod
    async def currency_code_for_user(user_id: int):
        return await tariff_repository.currency_code_for_user(user_id)

    @staticmethod
    async def enabled_currencies() -> list[CurrencyInterface]:
        return await tariff_repository.enabled_currencies()

    @staticmethod
    async def currency(currency_code: str) -> CurrencyInterface | None:
        return await tariff_repository.currency(currency_code)

    @staticmethod
    async def set_payment_currency(user_id: int, currency_code: str) -> UserTariffConnectionInterface | None:
        return await tariff_repository.set_payment_currency(user_id, currency_code)

    @staticmethod
    async def tariff_info_by_currency(tariff_id: int, currency_code: str) -> TariffInfoInterface:
        return await tariff_repository.tariff_info_by_currency(tariff_id, currency_code)

    @staticmethod
    async def add_payment_history(payment_history: PaymentHistoryInterface) -> PaymentHistoryInterface:
        return await tariff_repository.add_payment_history(payment_history)

    @staticmethod
    async def add_amount_with_payment_history(
            user_id: int, amount: int, currency_code: str, payment_history: PaymentHistoryInterface
    ) -> dict | None:
        return await tariff_repository.increase_amount_with_payment_history(
            user_id, amount, currency_code, payment_history)
