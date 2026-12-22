bot_name = "Ascenditbot"
bot_nickname = "ascenditbot"
# Where payment providers reach the bot (nginx on the server proxies /hook/ to the payment server)
hooks_url = "https://ascendit.wrkt.ru/hook"

tariff_duration_days = 30
tariff_free_trail_days = 15
tariff_free_trail_id = 1
# Those whose language has no currency of its own (lang_country_curr_codes) pay in Telegram Stars
default_currency = 'xtr'
# Every tariff has a price in it: the worth of one tariff's days in another's
base_currency = 'rub'
referred_days_part = 0.5
