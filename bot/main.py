import asyncio

from lib.language import localization
from lib.payment.payment import PaymentServer
from lib.telegram.aiogram.navigation_builder import NavigationBuilder
from pkg.background.async_tasks.main_handler import on_bot_startup, before_bot_startup
from pkg.config.config import environment
from framework.system.bot_setup import bot, dispatcher

from pkg.controller.router import init_routes

from pkg.repository.database_connection import Database
from framework.repository.storage_connection import Storage
from pkg.service.payment import payment_processors

# from db.adapter import database
# from utils import get_username_from_command

storage_configuration: dict[str, str | int] = {
    "host": "storage",
    "port": 6379,
    "password": environment["REDIS_PASSWORD"]
}
storage_connection = Storage().connect(storage_configuration)

database_configuration = {
    "host": "db",
    "database": environment["POSTGRES_DB"],
    "user": environment["POSTGRES_USER"],
    "password": environment["POSTGRES_PASSWORD"]
}

NavigationBuilder(localization.get_message, ["navigation_builder"])

dp = dispatcher
init_routes(dp)


async def run():
    max_connections, min_alive_connections = (10, 5) if environment["ENVIRONMENT"] == "production" else (1, 1)
    await Database(max_connections=max_connections, min_alive_connections=min_alive_connections)\
        .connect(database_configuration)

    from pkg.service.access_hooks import routes as access_hook_routes
    server = PaymentServer(3000, list(payment_processors.values()), access_hook_routes())
    await before_bot_startup()

    await bot.delete_webhook(drop_pending_updates=False)
    # Runs once polling has started (called after start_polling, it ran at shutdown, on a closed session)
    dp.startup.register(on_bot_startup)
    await dp.start_polling(bot, tasks_concurrency_limit=20)


if __name__ == "__main__":
    asyncio.run(run())
