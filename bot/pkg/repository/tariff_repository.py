import datetime
from typing import TypedDict, Generator, Literal, List

from framework.repository.database_executor import databaseExecutor
from pkg.repository import database_helpers
from pkg.repository.database_connection import Database
from project import constants
from project.constants import default_currency
from project.types import CurrencyInterface, TariffInterface, UserBalanceInterface, UserTariffConnectionInterface, \
    TariffInfoInterface, UserInterface, PaymentHistoryInterface

db = Database()


class UserTariffInfoInterface(TypedDict, total=True):
    channels_count: int
    currency_code: str
    currency_title: str
    minor_units: int
    payment_provider: str
    price: int
    balance: int
    balances: list[UserBalanceInterface]
    end_date: datetime.datetime | None
    user_id: int
    tariff_id: int | None
    trial_was_activated: bool


class ProlongableUserWithTariffIdInterface(UserInterface):
    prolongable: bool
    tariff_id: int


class ProcessSubscriptionInterface(TypedDict):
    user: UserInterface
    action: Literal['prolonged', 'disabled']
    prolongable: bool


# async def find(tariff_id: int) -> TariffInterface | None:
#     return await databaseExecutor.run(db.find_model, 'tariffs', {'id': tariff_id})


def _tariff_prices_for_currency_selection(currency_code: str = 'payment_currency_code') -> str:
    return f"""
        tp.currency_code = {currency_code}
    """


async def enabled_currencies() -> list[CurrencyInterface]:
    return await databaseExecutor.run(db.fetchall, """
        SELECT *
        FROM currencies
        WHERE enabled IS TRUE
        ORDER BY code ASC
    """)


async def currency(currency_code: str) -> CurrencyInterface | None:
    return await databaseExecutor.run(db.fetchone, """
        SELECT *
        FROM currencies
        WHERE code = %s AND enabled IS TRUE
    """, (currency_code,))


async def ensure_user_balances(user_id: int):
    await databaseExecutor.run(db.execute_single_model, """
        INSERT INTO user_balances (user_id, currency_code, balance, created_at, updated_at)
        SELECT %s, c.code, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        FROM currencies AS c
        WHERE c.enabled IS TRUE
        ON CONFLICT (user_id, currency_code) DO NOTHING
    """, (user_id,))


async def user_balances(user_id: int) -> list[UserBalanceInterface]:
    await ensure_user_balances(user_id)
    return await databaseExecutor.run(db.fetchall, """
        SELECT ub.*, c.title AS currency_title, c.minor_units, c.payment_provider
        FROM user_balances AS ub
        INNER JOIN currencies AS c ON (c.code = ub.currency_code)
        WHERE ub.user_id = %s AND c.enabled IS TRUE
        ORDER BY ub.currency_code ASC
    """, (user_id,))


async def currency_code_for_user(user_id: int) -> str:
    result = await databaseExecutor.run(db.fetchone, f"""
        SELECT
            CASE
                WHEN c.enabled IS TRUE THEN c.code
                ELSE %s
            END AS currency_code
        FROM users AS u
        LEFT JOIN user_tariff_connections AS utc ON (utc.user_id = u.id)
        LEFT JOIN lang_country_curr_codes AS lccc ON (lccc.language_code = u.language_code)
        LEFT JOIN currencies AS c ON (c.code = COALESCE(utc.payment_currency_code, lccc.currency_code, %s))
        WHERE u.id = %s
        LIMIT 1
    """, (constants.default_currency, constants.default_currency, user_id,))
    if result is None:
        return constants.default_currency

    return result['currency_code']


async def set_payment_currency(user_id: int, currency_code: str) -> UserTariffConnectionInterface | None:
    currency = await databaseExecutor.run(db.fetchone, """
        SELECT code FROM currencies WHERE code = %s AND enabled IS TRUE
    """, (currency_code,))
    if currency is None:
        return None

    await ensure_user_balances(user_id)
    result = await databaseExecutor.run(db.update_model, 'user_tariff_connections', {
        'user_id': user_id,
        'payment_currency_code': currency_code
    }, key_fields=['user_id'])
    if result is not None:
        return result

    return await databaseExecutor.run(db.insert_model, 'user_tariff_connections', {
        'user_id': user_id,
        'tariff_id': 0,
        'payment_currency_code': currency_code,
        'end_date': None,
        'trial_was_activated': False
    })


# Tariff info based on user currency
async def tariff_info(tariff_id: int, user_id: int) -> TariffInfoInterface | None:
    currency_code = await currency_code_for_user(user_id)
    return await tariff_info_by_currency(tariff_id, currency_code)


async def tariff_info_by_currency(tariff_id: int, currency_code: str) -> TariffInfoInterface | None:
    return await databaseExecutor.run(db.fetchone, f"""
        SELECT t.id, t.channels_count, tp.currency_code, c.title AS currency_title,
            c.minor_units, c.payment_provider, tp.price
        FROM tariffs AS t
        INNER JOIN tariff_prices AS tp ON (
            t.id = tp.tariff_id
            AND {_tariff_prices_for_currency_selection('%s')}
        )
        INNER JOIN currencies AS c ON (c.code = tp.currency_code AND c.enabled IS TRUE)
        WHERE t.id = %s
    """, (currency_code, tariff_id,))


# User tariff and connection
async def user_tariff_info(user_id: int) -> UserTariffInfoInterface | None:
    await ensure_user_balances(user_id)
    tariff_info_row = await databaseExecutor.run(db.fetchone, f"""
        SELECT t.channels_count,
            utc.payment_currency_code AS currency_code,
            c.title AS currency_title,
            c.minor_units,
            c.payment_provider,
            tp.price,
            COALESCE(ub.balance, 0) AS balance,
            utc.end_date, utc.user_id, utc.tariff_id, utc.trial_was_activated
        FROM user_tariff_connections AS utc
        INNER JOIN tariffs AS t ON (t.id = utc.tariff_id)
        LEFT JOIN user_balances AS ub ON (
            ub.user_id = utc.user_id AND ub.currency_code = utc.payment_currency_code
        )
        INNER JOIN tariff_prices AS tp ON (
            tp.tariff_id = t.id
            AND {_tariff_prices_for_currency_selection('utc.payment_currency_code')}
        )
        INNER JOIN currencies AS c ON (c.code = utc.payment_currency_code AND c.enabled IS TRUE)
        WHERE utc.user_id = %s
    """, (user_id,))
    if tariff_info_row is None:
        return None

    return {
        **dict(tariff_info_row),
        'balances': await user_balances(user_id)
    }


# Get all tariffs with user-based currencies
async def tariffs_info(user_id: int) -> list[TariffInfoInterface | None]:
    currency_code = await currency_code_for_user(user_id)
    return await tariffs_info_by_currency(currency_code)


async def tariffs_info_by_currency(currency_code: str) -> list[TariffInfoInterface | None]:
    return await databaseExecutor.run(db.fetchall, f"""
        SELECT t.id, t.channels_count, tp.currency_code, c.title AS currency_title,
            c.minor_units, c.payment_provider, tp.price
        FROM tariffs AS t
        INNER JOIN tariff_prices AS tp ON (
            t.id = tp.tariff_id
            AND {_tariff_prices_for_currency_selection('%s')}
        )
        INNER JOIN currencies AS c ON (c.code = tp.currency_code AND c.enabled IS TRUE)
        ORDER BY t.id ASC
    """, (currency_code,))


async def tariffs_model_hash() -> dict[int, TariffInfoInterface]:
    return database_helpers.hashed_by_id(await databaseExecutor.run(db.fetchall, f"""
        SELECT t.*
        FROM tariffs AS t
        ORDER BY t.id ASC
    """))


async def user_subscription(user_id: int) -> UserTariffConnectionInterface | None:
    return await databaseExecutor.run(db.find_model, 'user_tariff_connections', {'user_id': user_id})


async def update_subscription(subscription: UserTariffConnectionInterface, create: bool = False) \
        -> UserTariffConnectionInterface:
    if create:
        result = await databaseExecutor.run(db.insert_model, 'user_tariff_connections', subscription)
        await ensure_user_balances(subscription['user_id'])
    else:
        result = await databaseExecutor.run(
            db.update_model, 'user_tariff_connections', subscription, key_fields=['user_id'])

    tariff = await databaseExecutor.run(db.find_model, 'tariffs', {'id': result['tariff_id']})

    if tariff is not None:
        await update_user_moderated_chats(subscription['user_id'], tariff['channels_count'])

    return result


async def update_subscription_with_balance_delta(
        subscription: UserTariffConnectionInterface, balance_delta: int, currency_code: str,
        charge_event_key: str | None = None,
) -> UserTariffConnectionInterface:
    async with db.get_connection() as connection:
        async with connection.transaction():
            if charge_event_key is not None:
                await connection.execute("SELECT pg_advisory_xact_lock(hashtext($1))", charge_event_key)
                duplicate = await connection.fetchval(
                    "SELECT EXISTS (SELECT 1 FROM attribution_events WHERE event_key = $1)", charge_event_key)
                if duplicate:
                    result = await connection.fetchrow(
                        "SELECT * FROM user_tariff_connections WHERE user_id = $1", subscription['user_id'])
                    return result

            if balance_delta != 0:
                await databaseExecutor.run(db.execute_single_model, """
                    UPDATE user_balances
                    SET balance = balance + %s,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE user_id = %s AND currency_code = %s
                """, (balance_delta, subscription['user_id'], currency_code,), connection=connection)

            result = await databaseExecutor.run(
                db.update_model, 'user_tariff_connections', subscription, key_fields=['user_id'],
                connection=connection)

            if charge_event_key is not None and balance_delta < 0 and subscription['tariff_id'] != 0:
                await connection.execute("""
                    INSERT INTO attribution_events
                        (event_key, event_type, user_id, amount_minor, currency_code)
                    VALUES ($1, 'owner_subscription_charged', $2, $3, $4)
                    ON CONFLICT (event_key) DO NOTHING
                """, charge_event_key, subscription['user_id'], -balance_delta, currency_code)

    tariff = await databaseExecutor.run(db.find_model, 'tariffs', {'id': result['tariff_id']})
    if tariff is not None:
        await update_user_moderated_chats(subscription['user_id'], tariff['channels_count'])

    return result


async def get_currency_code_for_user(user_id: int) -> str:
    currency_code_row = await databaseExecutor.run(db.fetchone, """
            SELECT utc.payment_currency_code AS currency_code
            FROM user_tariff_connections AS utc
            WHERE utc.user_id = %s
        """, (user_id,))
    if currency_code_row is None:
        return default_currency

    return currency_code_row.get('currency_code', default_currency)


# If the user has fewer chats than in his subscription (5 < 6 -> true, 6 < 6 -> false)
async def chats_number_satisfactory(chat_id: str, strong: bool = True) -> bool:
    return (await databaseExecutor.run(db.fetchone, f"""
        SELECT
            CASE WHEN t.channels_count IS NULL
            THEN TRUE
            ELSE (
                    CASE WHEN user_chats_stat.chats_count IS NULL THEN 0 ELSE user_chats_stat.chats_count END
                ) {('<' if strong else '<=')} t.channels_count
                -- the free group waits for those who took the bonus for subscribing and then unsubscribed
                AND NOT (utc.tariff_id = 0 AND EXISTS (
                    SELECT 1 FROM channel_bonus_claims AS cbc WHERE cbc.user_id = u.id AND cbc.lost_at IS NOT NULL))
            END AS satisfies

            -- , CASE WHEN user_chats_stat.chats_count IS NULL THEN 0 ELSE user_chats_stat.chats_count END
            -- , t.channels_count

            FROM users AS u
        LEFT JOIN (
            SELECT COUNT(*) AS chats_count, umcc.user_id AS user_id
            FROM user_moderated_chat_connections AS umcc
            WHERE umcc.owner IS TRUE
            GROUP BY umcc.user_id
        ) AS user_chats_stat ON (user_chats_stat.user_id = u.id)
        INNER JOIN user_tariff_connections AS utc ON (utc.user_id = u.id)
        INNER JOIN tariffs AS t ON (t.id = utc.tariff_id)
        WHERE u.service_id = %s
    """, (chat_id,)))['satisfies']


async def process_subscriptions(update_batch: int = 1000) -> Generator[ProcessSubscriptionInterface, None, None]:
    users_set: List[ProlongableUserWithTariffIdInterface | None]
    tariffs = await tariffs_model_hash()

    queries = [
        """
            UPDATE user_tariff_connections AS utc
            SET tariff_id = 0, end_date = NULL
            FROM users AS u
            INNER JOIN (
                SELECT utc.user_id, ub.balance >= tp.price * 2 AS prolongable
                FROM user_tariff_connections AS utc
                    INNER JOIN tariffs AS t ON (t.id = utc.tariff_id)
                    INNER JOIN tariff_prices AS tp ON (
                        tp.tariff_id = t.id AND tp.currency_code = utc.payment_currency_code)
                    INNER JOIN user_balances AS ub ON (
                        ub.user_id = utc.user_id AND ub.currency_code = utc.payment_currency_code)
                WHERE utc.tariff_id != 0
                    AND ub.balance < tp.price
                    AND utc.end_date < CURRENT_TIMESTAMP
                LIMIT {update_batch}
            ) AS subscription_filter ON (u.id = subscription_filter.user_id)
            WHERE utc.user_id = u.id
            RETURNING u.id, u.service_id, u.language_code, subscription_filter.prolongable, utc.tariff_id
        """,
        """
            WITH subscription_filter AS (
                SELECT utc.user_id, ub.balance >= tp.price * 2 AS prolongable, tp.price AS tariff_price,
                    utc.payment_currency_code AS currency_code, utc.end_date AS previous_end_date
                FROM user_tariff_connections AS utc
                    INNER JOIN tariffs AS t ON (t.id = utc.tariff_id)
                    INNER JOIN tariff_prices AS tp ON (
                        tp.tariff_id = t.id AND tp.currency_code = utc.payment_currency_code)
                    INNER JOIN user_balances AS ub ON (
                        ub.user_id = utc.user_id AND ub.currency_code = utc.payment_currency_code)
                WHERE utc.tariff_id != 0
                    AND ub.balance >= tp.price
                    AND utc.end_date < CURRENT_TIMESTAMP
                LIMIT {update_batch}
            ),
            updated_balance AS (
                UPDATE user_balances AS ub
                SET balance = ub.balance - subscription_filter.tariff_price,
                    updated_at = CURRENT_TIMESTAMP
                FROM subscription_filter
                INNER JOIN user_tariff_connections AS utc ON (utc.user_id = subscription_filter.user_id)
                WHERE ub.user_id = subscription_filter.user_id
                    AND ub.currency_code = utc.payment_currency_code
                RETURNING ub.user_id
            ),
            updated_subscription AS (
                UPDATE user_tariff_connections AS utc
            SET end_date = CURRENT_TIMESTAMP + interval '{tariff_duration_days} day'
            FROM users AS u
            INNER JOIN subscription_filter ON (u.id = subscription_filter.user_id)
            INNER JOIN updated_balance ON (updated_balance.user_id = subscription_filter.user_id)
            WHERE utc.user_id = u.id
            RETURNING u.id, u.service_id, u.language_code, subscription_filter.prolongable, utc.tariff_id
                , subscription_filter.tariff_price, subscription_filter.currency_code,
                    subscription_filter.previous_end_date
            ), recorded_charges AS (
                INSERT INTO attribution_events
                    (event_key, event_type, user_id, amount_minor, currency_code, details)
                SELECT 'renewal:' || id::text || ':' || previous_end_date::text,
                    'owner_subscription_charged', id, tariff_price, currency_code,
                    jsonb_build_object('kind', 'renewal')
                FROM updated_subscription
                ON CONFLICT (event_key) DO NOTHING
                RETURNING id
            )
            SELECT id, service_id, language_code, prolongable, tariff_id FROM updated_subscription
        """
    ]

    for i in range(2):
        users_set = [None]
        while len(users_set) > 0:
            users_set = await databaseExecutor.run(db.update_many, queries[i].format(
                update_batch=update_batch,
                tariff_duration_days=constants.tariff_duration_days
            ), 100)
            for user in users_set:
                await update_user_moderated_chats(
                    user['id'], tariffs[user['tariff_id']]['channels_count'])

                yield {
                    'user': {
                        'id': user['id'],
                        'service_id': user['service_id'],
                        'language_code': user['language_code']
                    },
                    'action': 'disabled' if i == 0 else 'prolonged',
                    'prolongable': user['prolongable']
                }


async def update_user_moderated_chats(user_id: int, offset: int | None):
    # Took the bonus for subscribing, then unsubscribed: on the free tariff no group until they subscribe again
    if offset is not None and offset > 0:
        from pkg.repository.channel_bonus_repository import free_group_withheld
        if await free_group_withheld(user_id):
            offset = 0

    # All enabled
    if offset is None:
        await databaseExecutor.run(db.execute_single_model, """
            UPDATE moderated_chats AS mc
            SET disabled = FALSE
            FROM user_moderated_chat_connections AS umcc
            WHERE
                umcc.moderated_chat_id = mc.id
                AND umcc.user_id = %s
                AND umcc.owner IS TRUE
        """, (user_id,))
        return

    # Some or all disabled
    async with db.get_connection() as connection:
        async with connection.transaction():
            await databaseExecutor.run(db.execute_single_model, """
                UPDATE moderated_chats AS mc
                SET disabled = TRUE
                WHERE mc.id IN (
                    SELECT ummc.moderated_chat_id
                    FROM user_moderated_chat_connections AS ummc
                    WHERE
                        ummc.user_id = %s
                        AND ummc.owner = TRUE
                    ORDER BY id ASC
                    OFFSET %s
                )
            """, (user_id, offset,), connection=connection)

            # Enable before offset
            await databaseExecutor.run(db.execute_single_model, """
                UPDATE moderated_chats AS mc
                SET disabled = FALSE
                WHERE mc.id IN (
                    SELECT ummc.moderated_chat_id
                    FROM user_moderated_chat_connections AS ummc
                    WHERE
                        ummc.user_id = %s
                        AND ummc.owner = TRUE
                    ORDER BY id ASC
                    LIMIT %s
                )
            """, (user_id, offset,), connection=connection)

            # Too big for the free tariff, the days given are over (pkg/service/group_size.py)
            await databaseExecutor.run(db.execute_single_model, """
                UPDATE moderated_chats AS mc
                SET disabled = TRUE
                FROM user_moderated_chat_connections AS umcc
                INNER JOIN user_tariff_connections AS utc ON (utc.user_id = umcc.user_id)
                WHERE umcc.moderated_chat_id = mc.id AND umcc.user_id = %s AND umcc.owner IS TRUE
                    AND utc.tariff_id = 0 AND mc.over_free_until <= LOCALTIMESTAMP
            """, (user_id,), connection=connection)


async def users_with_remaining_days(days_left: int) -> Generator[UserInterface, None, None]:
    async for users_set in databaseExecutor.run_generator(db.fetchmany, """
        SELECT u.*
        FROM users AS u
            INNER JOIN user_tariff_connections AS utc ON (utc.user_id = u.id)
            INNER JOIN tariffs AS t ON (t.id = utc.tariff_id)
            INNER JOIN tariff_prices AS tp ON (
                tp.tariff_id = t.id AND tp.currency_code = utc.payment_currency_code)
            INNER JOIN user_balances AS ub ON (
                ub.user_id = utc.user_id AND ub.currency_code = utc.payment_currency_code)
        WHERE utc.tariff_id != 0
            AND ub.balance < tp.price
            AND utc.end_date > CURRENT_TIMESTAMP + interval '{days_left} day' - interval '1 hour'
            AND utc.end_date < CURRENT_TIMESTAMP + interval '{days_left} day'
    """.format(days_left=days_left), 100):
        for user in users_set:
            yield user


async def increase_amount(user_id: int, amount: int, currency_code: str) -> int:
    await ensure_user_balances(user_id)
    return (await databaseExecutor.run(db.execute_single_model, """
        UPDATE user_balances
        SET balance = balance + %s,
            updated_at = CURRENT_TIMESTAMP
        WHERE user_id = %s AND currency_code = %s
    """, (amount, user_id, currency_code,), returning='balance'))['balance']


async def move_end_date(user_id: int, days: int) -> datetime:
    # From today when there is no end date (the free tariff) or it has passed, so the days given are not lost.
    # The days go in as a parameter: interval '%s day' became a literal '$1 day' with asyncpg and failed
    return (await databaseExecutor.run(db.execute_single_model, """
        UPDATE user_tariff_connections
        SET end_date = GREATEST(COALESCE(end_date, LOCALTIMESTAMP), LOCALTIMESTAMP) + make_interval(days => %s)
        WHERE user_id = %s
    """, (days, user_id,), returning='end_date'))['end_date']


async def has_paid(user_id: int) -> bool:
    return bool(await databaseExecutor.run(db.fetchval, """
        SELECT EXISTS (SELECT 1 FROM payments_history WHERE user_id = %s AND amount > 0)
    """, (user_id,)))


async def stars_subscriptions(user_id: int) -> list[str]:
    """The user's subscriptions in Stars charged within their month, the charge id of each (the latest charge).
    Telegram does not tell the bot when the user cancels one: it just is not charged any more."""
    return [row['external_payment_id'] for row in await databaseExecutor.run(db.fetchall, """
        SELECT DISTINCT ON (invoice_payload) external_payment_id FROM payments_history
        WHERE user_id = %s AND payment_service = 'telegram_stars' AND invoice_payload LIKE 'sub%'
            AND amount > 0 AND created_at > LOCALTIMESTAMP - interval '31 days'
        ORDER BY invoice_payload, created_at DESC
    """, (user_id,)) or []]


async def bought_with(user_id: int, payment_service: str, external_payment_id: str) -> bool:
    """This payment turned a tariff on (Tariff.buy with the key payment:<id>), it did not stay on the balance."""
    return bool(await databaseExecutor.run(db.fetchval, """
        SELECT EXISTS (
            SELECT 1 FROM payments_history AS ph
            INNER JOIN attribution_events AS ae ON ae.event_key = 'payment:' || ph.id::text
            WHERE ph.user_id = %s AND ph.payment_service = %s AND ph.external_payment_id = %s)
    """, (user_id, payment_service, external_payment_id)))


async def add_payment_history(payment_history_data: PaymentHistoryInterface) -> PaymentHistoryInterface:
    return await databaseExecutor.run(db.insert_model, 'payments_history', payment_history_data)


async def increase_amount_with_payment_history(
        user_id: int, amount: int, currency_code: str, payment_history_data: PaymentHistoryInterface
) -> dict | None:
    await ensure_user_balances(user_id)

    async with db.get_connection() as connection:
        async with connection.transaction():
            payment_history_data = db.inject_timestamps(payment_history_data)
            columns = list(payment_history_data.keys())
            placeholders = ', '.join(['%s' for _ in columns])

            payment_history = await databaseExecutor.run(db.execute_single_model, f"""
                INSERT INTO payments_history ({', '.join(columns)})
                VALUES ({placeholders})
                ON CONFLICT (payment_service, external_payment_id) DO NOTHING
            """, tuple(payment_history_data.values()), returning='*', connection=connection)

            if payment_history is None:
                return None

            new_balance = await databaseExecutor.run(db.execute_single_model, """
                UPDATE user_balances
                SET balance = balance + %s,
                    updated_at = CURRENT_TIMESTAMP
                WHERE user_id = %s AND currency_code = %s
            """, (amount, user_id, currency_code,), returning='balance', connection=connection)

            if amount < 0:
                await connection.execute("""
                    INSERT INTO attribution_events
                        (event_key, event_type, user_id, amount_minor, currency_code)
                    VALUES ($1, 'owner_balance_refunded', $2, $3, $4)
                    ON CONFLICT (event_key) DO NOTHING
                """, f"balance-refund:{payment_history['id']}", user_id, -amount, currency_code)

            return {
                'balance': new_balance['balance'],
                'payment_history': payment_history
            }


async def take_days(user_id: int, days: int) -> datetime.datetime | None:
    """Days off a running term, never below now; None when no term runs (the free tariff): nothing to take."""
    row = await databaseExecutor.run(db.fetchone, """
        UPDATE user_tariff_connections
        SET end_date = GREATEST(end_date - make_interval(days => %s), LOCALTIMESTAMP)
        WHERE user_id = %s AND tariff_id <> 0 AND end_date > LOCALTIMESTAMP
        RETURNING end_date
    """, (days, int(user_id)))
    return row['end_date'] if row is not None else None
