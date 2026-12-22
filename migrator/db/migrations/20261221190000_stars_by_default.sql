-- migrate:up

-- Telegram Stars for everyone but Russian speakers: dollars go through Robokassa, a Russian payment page.
-- Those who have dollars on the balance or a tariff paid in them keep them.
update lang_country_curr_codes set currency_code = 'xtr', updated_at = now() where currency_code = 'usd';

update user_tariff_connections as utc set payment_currency_code = 'xtr'
where utc.payment_currency_code = 'usd' and utc.tariff_id = 0
    and not exists (select 1 from user_balances as ub
        where ub.user_id = utc.user_id and ub.currency_code = 'usd' and ub.balance <> 0);


-- migrate:down

update lang_country_curr_codes set currency_code = 'usd', updated_at = now() where currency_code = 'xtr';
