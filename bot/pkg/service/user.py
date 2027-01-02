from typing import TypedDict

from pkg.repository import user_repository
from pkg.service.attribution import TAG, Attribution
from pkg.service.service import Service
from pkg.service.tariff import Tariff
from pkg.service.user_storage import UserStorage
from pkg.system.logger import logger
from project import constants
from project.types import UserInterface, UserTariffConnectionInterface


class RegistrationResultInterface(TypedDict, total=False):
    user: UserInterface | None
    refer: UserInterface | None
    subscription: UserTariffConnectionInterface | None
    is_new: bool


class BeginParamsInterface(TypedDict, total=False):
    referral: str | None
    src: str | None


class User(Service):
    @staticmethod
    async def register(
            chat_id: int, language_code: str, initial_data: BeginParamsInterface,
            start_event_key: str | None = None,
    ) -> RegistrationResultInterface:
        user: UserInterface = {"service_id": str(chat_id), "language_code": language_code}

        registration_result = await user_repository.register_or_update_by_service_id(
            user, referral_service_id=initial_data['referral'],
            source=await Attribution.source_of(initial_data.get('src')), start_event_key=start_event_key)

        result: RegistrationResultInterface = {
            'user': registration_result['user'], 'is_new': registration_result['is_new']}

        if registration_result['is_new'] and registration_result['user']['ref_id'] is not None:
            result = {**result, 'refer': await User.get_by_id(registration_result['user']['ref_id'])}

        tariff_initiation_result = await Tariff.initiate(registration_result['user']['id'])
        result = {**result, 'subscription': tariff_initiation_result}

        return result

    @classmethod
    async def bot_is_blocked(cls, chat_id: int):
        """The bot cannot write to them: remembered, the menu's state dropped. The tariff they paid for stays and
        ends on its own day: their groups are still moderated."""
        from pkg.service import departures
        await departures.blocked(chat_id, found_by='refusal')
        UserStorage.clear_storage(chat_id)
        logger.info("User blocked, tg:", chat_id)

    # TODO: Analytics on every income message
    # def in_message(chat_id: int):
    #     pass

    @staticmethod
    async def get_by_id(user_id: int) -> UserInterface | None:
        return await user_repository.find_by({'id': user_id})

    @staticmethod
    async def get_id_by_service_id(user_chat_id: int) -> int | None:
        return await user_repository.get_id_by_service_id(str(user_chat_id))

    @staticmethod
    async def find_by_service_id(user_chat_id: int) -> UserInterface | None:
        return await user_repository.find_by({'service_id': str(user_chat_id)})

    @staticmethod
    async def update_email_by_service_id(user_chat_id: int, email: str) -> UserInterface:
        return await user_repository.update_by_service_id(str(user_chat_id), {'email': email})

    @staticmethod
    def generate_referral_link(user_chat_id: int) -> str:
        return f"t.me/{constants.bot_nickname}?start=referral_{user_chat_id}"

    @staticmethod
    def analyze_initial_data(initial_text: str) -> BeginParamsInterface:
        params_string = initial_text[7:]
        params: BeginParamsInterface = {
            'referral': None
        }
        if params_string.startswith(Attribution.AFFILIATE_PREFIX):
            return {**params, 'src': Attribution.AFFILIATE}
        try:
            string_params = params_string.split('/')
            for param_pair in string_params:
                if '_' not in param_pair:
                    continue

                param_name, param_value = param_pair.split('_', 1)
                if param_name in ('referral', 'chat', 'j') and param_value.isdigit():
                    params = {**params, param_name: param_value}
                elif param_name == 'src' and TAG.fullmatch(param_value):
                    params = {**params, 'src': param_value}

        except Exception as e:
            logger.error(e)

        return params
