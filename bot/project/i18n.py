from project import constants
from project.i18n_owner_tools import merge, owner_tools_messages

emoji_codes = {
    'new': '🆕',  # \U0001F195
    'chat': '👥',
    'sos': '🆘',
    'credit_card': '💳',
    'money_with_wings': '💸',
    'down_arrow': '⬇️',
    'heavy_check_mark': '✅',
    'cross_mark': '❌',
    'warning_sign': '⚠️',
    'wastebasket': '🗑️',
    'bar_chart': '📊',
    'gold_medal': '🥇',
    'silver_medal': '🥈',
    'bronze_medal': '🥉',
    'crown': '👑',
    'gear': '⚙️',
    'email': '📧',
    'CL': '🆑',
    'magic_wand': '🪄',
    'hourglass': '⌛️'
}

local_lang_based_links = {
    'add_chat': {
        'anon_admin_example': {
            'template': "./public/anonim_admin_example_{language_code}.jpg",
            'default': "./public/anonim_admin_example_ru.jpg"
        }
    },
}
links = {
    'instructions': {
        'add_chat': {
            'en': "https://light-balloon-833.notion.site/Instruction-06077358bb4a40ba95903b6b317c11a4",
            'ru': "https://light-balloon-833.notion.site/3c8c1d5c03644a14975c4aaa26d06a1b"
        }
    }
}

routed_messages = {
    'buttons': {
        'back': {
            'en': "Back",
            'ru': "Назад"
        },
        'cancel': {
            'en': "Cancel",
            'ru': "Отмена"
        },
        'go_to_settings': {
            'en': "Go to settings",
            'ru': "Перейти к настройкам"
        },
        'menu': {
            'en': "Menu",
            'ru': "Меню",
        },
        'my_chats': {
            'en': f"{emoji_codes.get('chat', '')} My groups",
            'ru': f"{emoji_codes.get('chat', '')} Мои группы"
        },
        'add_chat': {
            'en': f"{emoji_codes.get('new', '')} Add a group",
            'ru': f"{emoji_codes.get('new', '')} Добавить группу"
        },
        'help': {
            'en': f"{emoji_codes.get('sos', '')} Help",
            'ru': f"{emoji_codes.get('sos', '')} Помощь"
        },
        'subscription': {
            'en': f"{emoji_codes.get('credit_card', '')} Subscription",
            'ru': f"{emoji_codes.get('credit_card', '')} Подписка"
        },
        'settings': {
            'en': f"{emoji_codes.get('gear', '')} Settings",
            'ru': f"{emoji_codes.get('gear', '')} Настройки"
        },
        'clear_search': {
            'en': f"{emoji_codes.get('CL', '')} Clear search",
            'ru': f"{emoji_codes.get('CL', '')} Очистить поиск"
        }
    },
    'errors': {
        'state_data_none': {
            'en': "Your state has been reset, please start over with /menu",
            'ru': "Ваше состояние сброшено, пожалуйста, начните сначала с помощью команды /menu"
        },
        'unexpected': {
            'en':
                "Unhandled error, please contact the bot administration and tell us about the error "
                "and the time it occurred.",
            'ru':
                "Необрабатываемая ошибка, пожалуйста, свяжитесь с администрацией бота и расскажите об ошибке "
                "и времени, когда она возникла."
        },
        'user_none': {
            'en':
                "There is no entry about you in the database.\nIf you are using the bot in a chat, "
                "then go to a private dialogue with the bot: the chat cannot be an administrator, "
                "management functionality from chats is under development.\nIf you are already in a private dialogue, "
                "enter the command /start and try again!",
            'ru':
                "Запись о вас отсутствует в базе данных.\nЕсли вы используете бота в чате или группе, "
                "то перейдите в личный диалог с ботом: группа не может быть администратором, функционал управления "
                "из групп в разработке.\nЕсли вы уже в личном диалоге, введите команду /start и попробуйте ещё раз!"
        },
    },
    'welcome': {
        'lets_begin': {
            'en': "☰ Menu",
            'ru': "☰ Меню"
        }
    },
    'menu': {
        'text': {
            'en': "<b>Main menu</b>",
            'ru': "<b>Главное меню</b>"
        },
        'start_hint': {
            'en': "👇 Start with <b>🆕 Add a group</b>: it takes a minute. How it all works, with pictures: "
                  "<b>📖 How it works</b>.",
            'ru': "👇 Начните с <b>🆕 Добавить группу</b>: это минута. Как всё устроено, с картинками: "
                  "<b>📖 Как пользоваться</b>."
        },
        'no_rights': {
            'one': {
                'en': "⚠️ In {chats} the bot cannot delete messages, so nothing is moderated there. Open the group "
                      "in <b>👥 My groups</b> and tap <b>🔧 Give the bot its rights</b>.",
                'ru': "⚠️ В группе {chats} бот не может удалять сообщения, модерации там нет. Откройте её в "
                      "<b>👥 Мои группы</b> и нажмите <b>🔧 Дать боту права</b>."
            },
            'many': {
                'en': "⚠️ In {chats} the bot cannot delete messages, so nothing is moderated there. Open each group "
                      "in <b>👥 My groups</b> and tap <b>🔧 Give the bot its rights</b>.",
                'ru': "⚠️ В группах {chats} бот не может удалять сообщения, модерации там нет. Откройте каждую в "
                      "<b>👥 Мои группы</b> и нажмите <b>🔧 Дать боту права</b>."
            }
        }
    },
    'help': {
        'privacy': {
            "ru": "Мы храним некоторые ваши данные для предоставления сервиса: telegram id, ваше имя, никнейм, "
                  "язык, а также все указанные в боте данные, например, список ваших чатов и белый список, "
                  "идентификаторы чатов и так далее.\n\n"
                  "Мы ни с кем не делимся этими данными кроме случаев, когда это используется в интерфейсе бота.",
            "en": "We store some of your data to provide the service: telegram id, your name, nickname, language, "
                  "as well as all the data specified in the bot, for example, a list of your chats, "
                  "chats identifiers, and so on.\n\n"
                  "We do not share this data with anyone except when it is used in the bot interface."
        }
    },

    'access': {
        'chat': {
            'errors': {
                'unknown': {
                    'en': "An unknown error occurred while checking access, contact the bot administration!",
                    'ru': "Возникла неизвестная ошибка при проверке доступа, свяжитесь с администрацией бота!"
                },
                'not_member': {
                    'en':
                        "The bot is not a member of the chat. "
                        "Add him as an administrator with the ability to delete messages and try again!",
                    'ru':
                        "Бот не является членом группы. "
                        "Добавьте его в качестве администратора с возможностью удаления сообщений и попробуйте ещё раз!"
                },
                'not_found': {
                    'en':
                        "The chat not found."
                        "Add the bot as an administrator to it and check if the id is correct.",
                    'ru':
                        "Группа не найдена. "
                        "Добавьте в неё бота в качестве администратора и проверьте правильность идентификатора."
                },
                'not_admin': {
                    'en':
                        "Bot is not a chat admin."
                        "Make him an administrator with the ability to delete messages and try again!",
                    'ru':
                        "Бот не является администратором группы. "
                        "Сделайте его администратором с возможностью удаления сообщений и попробуйте ещё раз!"
                },
                'cant_edit_messages': {
                    'en':
                        "Bot is admin, but can't delete posts. "
                        "Give him the ability to delete messages and try again!",
                    'ru':
                        "Бот администратор, но не может удалять сообщения. "
                        "Добавьте ему возможность удаления сообщений и попробуйте ещё раз!"
                },
                'user_not_admin': {
                    'en':
                        "We can't find you on the admin list. Please make sure you forward the message from the chat, "
                        "where you are an administrator with permission to delete messages.",
                    'ru':
                        "Мы не можем найти вас в списке администраторов. Убедитесь, что пересылаете сообщение из чата, "
                        "в котором вы администратор с правами удаления сообщений."
                },
                'user_cant_edit_messages': {
                    'en':
                        "You don't have permission to delete messages. Make sure you're forwarding a message from a"
                        " chat, in which you have such rights.",
                    'ru':
                        "У вас нет прав на удаление сообщений. Убедитесь, что пересылаете сообщение из чата, "
                        "в котором у вас есть такие права."
                },
                'creator_must_add': {
                    'en': "In order to administer a chat, the owner must first add it to the bot",
                    'ru': "Чтобы администрировать группу, сначала владелец должен добавить её в бот"
                },
                'owner_must_delete': {
                    'en': "Only the chat owner can delete it from the bot",
                    'ru': "Удалить группу из бота может только владелец группы"
                },
                'creator_dont_subscribed': {
                    'en':
                        "In order for other admins to manage the chat, the owner must have a subscription to the bot"
                        "and have a sufficient subscription level",
                    'ru':
                        "Чтобы другие администраторы могли управлять группой, владелец должен иметь подписку на бота"
                        " и иметь достаточный уровень подписки"
                },
                'subscription_limit_violation': {
                    'en':
                        "Sorry, your subscription level is not sufficient for this chat to work."
                        " More details on the page Subscription /subscription",
                    'ru':
                        "К сожалению, ваш уровень подписки недостаточен, чтобы это группа работала."
                        " Подробнее на странице Подписка /subscription"
                }
            }
        }
    },
    'add_chat': {
        'subscription_limit_violation': {
            'en': "Your subscription level does not allow you to add more chats, read more /subscription",
            'ru': "Ваш уровень подписки не позволяет добавить больше чатов, подробнее /subscription"
        },
    },
    'my_chats': {
        'list': {
            'main': {
                'en': f"{emoji_codes.get('chat', '')} My groups",
                'ru': f"{emoji_codes.get('chat', '')} Мои группы"
            },
            'chat_button': {
                'active': {
                    'en': emoji_codes.get('heavy_check_mark', '') + " {chat_name}",
                    'ru': emoji_codes.get('heavy_check_mark', '') + " {chat_name}"
                },
                'inactive': {
                    'en': "{chat_name}",
                    'ru': "{chat_name}"
                },
                'disabled': {
                    'en': emoji_codes.get('warning_sign', '') + " {chat_name}",
                    'ru': emoji_codes.get('warning_sign', '') + " {chat_name}"
                },
                'no_rights': {
                    'en': "❗️ {chat_name}: the bot has no rights",
                    'ru': "❗️ {chat_name}: у бота нет прав"
                },
                'not_found_tg': {
                    'en': emoji_codes.get('sos', '') + emoji_codes.get('warning_sign', '') + " Not found!",
                    'ru': emoji_codes.get('sos', '') + emoji_codes.get('warning_sign', '') + " Не найдена!"
                }
            }
        },
        'errors': {
            'empty': {
                'en': "You don't have any groups yet, add the first one with \"Add a group\" in the menu",
                'ru': "У вас нет групп, добавьте первую с помощью пункта меню 'Добавить группу'"
            },
            'empty_search': {
                'en': "Chats not found, narrow your search",
                'ru': "Групп не найдено, сузьте поиск"
            }
        }
    },
    'chat': {
        'show': {
            'text': {
                'en': emoji_codes.get('chat', '') + " {chat_name}",
                'ru': emoji_codes.get('chat', '') + " {chat_name}"
            },
            'delete_button': {
                'initial': {
                    'en': emoji_codes.get('wastebasket', '') + " Delete chat",
                    'ru': emoji_codes.get('wastebasket', '') + " Удалить группу"
                },
                'deleting': {
                    'en': emoji_codes.get('warning_sign', '') + " Confirm deletion?",
                    'ru': emoji_codes.get('warning_sign', '') + " Подтвердить удаление?"
                }
            }
        },
        'delete': {
            'confirm': {
                'en': "Click the button again to delete",
                'ru': "Для удаления нажмите на кнопку ещё раз"
            }
        },
        'restriction_duration': {
            'text': {
                'en':
                    "🔇 <b>Mute offenders</b>\n\n"
                    "Now: <b>{duration} min</b>\n\n"
                    "When the bot deletes a message of someone off the whitelist, it also mutes them for this long, "
                    "so that they do not keep trying. Send the minutes, from {min_duration} to {max_duration}.",
                'ru':
                    "🔇 <b>Мут нарушителю</b>\n\n"
                    "Сейчас: <b>{duration} мин</b>\n\n"
                    "Когда бот удаляет сообщение того, кого нет в белом списке, он ещё и запрещает ему писать на "
                    "это время, чтобы тот не пробовал снова и снова. Пришлите число минут, от {min_duration} до "
                    "{max_duration}."
            },
            'success': {
                'en': "Mute saved: {duration} min",
                'ru': "Мут сохранён: {duration} мин"
            },
            'success_with_warning': {
                'en': "Mute saved: {duration} min, but it needs attention.",
                'ru': "Мут сохранён: {duration} мин, но требует внимания."
            },
            'errors': {
                'invalid': {
                    'en': "Send a whole number from {min_duration} to {max_duration}",
                    'ru': "Пришлите целое число от {min_duration} до {max_duration}"
                }
            },
            'warnings': {
                'restriction_supergroup_required': {
                    'en':
                        "Temporary restriction works only in supergroups. "
                        "Messages outside the allowed list will still be deleted.",
                    'ru':
                        "Временное ограничение работает только в супергруппах. "
                        "Сообщения вне белого списка всё равно будут удаляться."
                },
                'cant_restrict_members': {
                    'en':
                        "The bot needs administrator permission to restrict members. "
                        "Messages outside the allowed list will still be deleted.",
                    'ru':
                        "Боту нужны права администратора на ограничение участников. "
                        "Сообщения вне белого списка всё равно будут удаляться."
                },
                'not_member': {
                    'en':
                        "The bot is not a chat member. "
                        "Messages can be moderated again after the bot is added as an administrator.",
                    'ru':
                        "Бота нет в группе. "
                        "Модерация продолжит работать после добавления бота администратором."
                },
                'not_found': {
                    'en':
                        "The chat was not found. "
                        "Check that the bot is still in the chat and has administrator permissions.",
                    'ru':
                        "Группа не найдена. "
                        "Проверьте, что бот всё ещё в группе и имеет права администратора."
                },
                'not_admin': {
                    'en':
                        "The bot must be a chat administrator. "
                        "Messages outside the allowed list will be deleted only when delete permission is available.",
                    'ru':
                        "Бот должен быть администратором группы. "
                        "Сообщения вне белого списка будут удаляться только при наличии права удаления."
                },
                'cant_edit_messages': {
                    'en':
                        "The bot needs permission to delete messages. "
                        "Temporary restriction is an addition to deletion, not a replacement.",
                    'ru':
                        "Боту нужны права на удаление сообщений. "
                        "Временное ограничение дополняет удаление, а не заменяет его."
                },
                'unknown': {
                    'en':
                        "Restriction permissions could not be checked. "
                        "Messages outside the allowed list will still be deleted when possible.",
                    'ru':
                        "Не удалось проверить права на ограничение. "
                        "Сообщения вне белого списка всё равно будут удаляться, если это возможно."
                }
            }
        },
        'errors': {
            'not_found': {
                'en': "Chat not found, try adding it to the bot again!",
                'ru': "Чат не найден, попробуйте добавить его в бота ещё раз!"
            },
            'not_found_tg': {
                'en':
                    "Looks like the chat has been deleted or the bot isn't in it."
                    "Check if the bot is a chat admin with the ability to delete messages",
                'ru':
                    "Похоже, чат удалён или бота в нём нет."
                    " Проверьте, является ли бот администратором чата с возможностью удаления сообщений"
            }
        }
    },
    'whitelist': {
        'list': {
            'text': {
                'en': "chat allowed List",
                'ru': "Белый список группы"
            },
            'button': {
                'active': {
                    'en': emoji_codes.get('heavy_check_mark', '') + " {nickname}",
                    'ru': emoji_codes.get('heavy_check_mark', '') + " {nickname}"
                },
                'inactive': {
                    'en': "{nickname}",
                    'ru': "{nickname}"
                }
            }
        },
        'errors': {
            'empty': {
                'en': "Now the list is empty. Please add a user first",
                'ru': "Сейчас список пуст. Сначала добавьте пользователя"
            },
            'empty_search': {
                'en': "No users found, narrow your search",
                'ru': "Пользователей не найдено, сузьте поиск"
            }
        }
    },
    'allowed_user': {
        'show': {
            'active_button': {
                'active': {
                    'en': emoji_codes.get('heavy_check_mark', '') + " Can write",
                    'ru': emoji_codes.get('heavy_check_mark', '') + " Может писать"
                },
                'inactive': {
                    'en': emoji_codes.get('cross_mark', '') + " Messages are deleted",
                    'ru': emoji_codes.get('cross_mark', '') + " Сообщения удаляются"
                }
            },
            'delete_button': {
                'initial': {
                    'en': emoji_codes.get('wastebasket') + " Remove from allowed",
                    'ru': emoji_codes.get('wastebasket') + " Удалить из белого списка"
                },
                'deleting': {
                    'en': emoji_codes.get('warning_sign', '') + " Confirm deletion?",
                    'ru': emoji_codes.get('warning_sign', '') + " Подтвердить удаление?"
                }
            }
        },
        'delete': {
            'confirm': {
                'en': "Click the button again to delete",
                'ru': "Для удаления нажмите на кнопку ещё раз"
            }
        }
    },
    'subscription': {
        'info_block': {
            'text': {
                'en': "{tariff_name}\n{balance} {currency_code}\n{max_channels}",
                'ru': "{tariff_name}\n{balance} {currency_code}\n{max_channels}"
            },
            'of_channels': {
                'en': {
                    1: 'chat',
                    2: 'chats',
                    5: 'chats'
                },
                'ru': {
                    1: 'чат',
                    2: 'чата',
                    5: 'чатов'
                }
            },
            'days_countable': {
                'en': {
                    1: 'day',
                    2: 'days',
                    5: 'days'
                },
                'ru': {
                    1: 'день',
                    2: 'дня',
                    5: 'дней'
                }
            },
            'days_left': {
                'en': {
                    1: '{days_left} day left',
                    2: '{days_left} days left',
                    5: '{days_left} days left'
                },
                'ru': {
                    1: 'Остался {days_left} день',
                    2: 'Осталось {days_left} дня',
                    5: 'Осталось {days_left} дней'
                }
            },
            'less_than_one_day': {
                'en': "Less than 1 day left",
                'ru': "Осталось менее 1 дня"
            },
            'balance': {
                'en': 'Balance',
                'ru': 'Баланс'
            },
            'payment_currency': {
                'en': 'Tariff payment currency',
                'ru': 'Валюта оплаты тарифа'
            },
            'not_enough_for_renewal': {
                'en': "Insufficient Funds to Renew",
                'ru': "Недостаточно средств для продления"
            },
            'unlimited': {
                'en': "Not limited",
                'ru': "Не ограничено"
            },
        },
        'show': {
            'text': {
                'en':
                    f"{emoji_codes.get('credit_card', '')} Subscription\n\n"
                    f"One group of up to {constants.free_members} members is free. A tariff is for a bigger group, more "
                    "groups, posting limits, access for a term and paid entry without a limit.\n\n"
                    "Tap \"Select tariff\" and pay: it turns on by itself.",
                'ru':
                    f"{emoji_codes.get('credit_card', '')} Подписка\n\n"
                    f"Одна группа до {constants.free_members} участников бесплатно. Тариф нужен для группы крупнее, "
                    "нескольких групп, лимита постов, доступа на срок и платного входа без ограничений.\n\n"
                    "Нажмите \"Выбрать тариф\" и оплатите: он включится сам."
            },
            'balance_warning': {
                'en':
                    emoji_codes.get('warning_sign', '') + "Warning!"
                                                          " Any currency on the balance in the bot system is virtual points,"
                                                          " which are not considered real currency and belong to the owner of the bot",
                'ru':
                    emoji_codes.get('warning_sign', '') + " Внимание!"
                                                          " Любая валюта на балансе в системе бота – это виртуальные очки, "
                                                          "которые не считаются настоящей валютой и принадлежат владельцу бота"
            }
        },
        'referral': {
            'en':
                "Invite friends and get bonuses! If your referral replenishes the balance, then the duration of your"
                f" tariff will be incremented by {int(constants.referred_days_part * 100)}% of the number of days"
                " for which the amount of replenishment would be enough, but no more than"
                f" {int(constants.tariff_duration_days * constants.referred_days_part)}."
                "\nSend them this link:\n{referral_link}",
            'ru':
                "Приглашайте друзей и получайте бонусы! Если ваш реферал пополнит баланс, то длительность вашего тарифа"
                f" будет увеличена на {int(constants.referred_days_part * 100)}% того количества дней,"
                " на которое бы хватило суммы пополнения, но не больше"
                f" {int(constants.tariff_duration_days * constants.referred_days_part)}."
                "\nОтправьте им эту ссылку:\n{referral_link}"
        },
        'buttons': {
            'choose_tariff': {
                'en': f"{emoji_codes.get('bar_chart', '')} Select tariff",
                'ru': f"{emoji_codes.get('bar_chart', '')} Выбрать тариф"
            },
            'fund': {
                'en': f"{emoji_codes.get('money_with_wings', '')} Top up",
                'ru': f"{emoji_codes.get('money_with_wings', '')} Пополнить"
            }
        },
        'free_trial': {
            'en': "🎁 <b>{days} days of everything, free</b>: paid entry, posting limits, access for a term, up "
                  f"to {{groups}} groups. After that one group of up to {constants.free_members} members stays free, "
                  "the rest needs a tariff: /subscription",
            'ru': "🎁 <b>{days} дней всё бесплатно</b>: платный вход, лимит постов, доступ на срок, до {groups} "
                  f"групп. Потом одна группа до {constants.free_members} участников остаётся бесплатной, остальное по "
                  "тарифу: /subscription"
        },
        'updated': {
            'en': "Subscription updated!",
            'ru': "Подписка обновлена!"
        },
        'errors': {
            'not_enough_balance': {
                'en': "There are not enough funds on the balance to switch to the best tariff",
                'ru': "Недостаточно средств на балансе для перехода на лучший тариф"
            },
            'already_chosen': {
                'en': "Tariff already selected",
                'ru': "Тариф уже выбран"
            }
        },
        'updates': {
            'prolonged': {
                'en': emoji_codes.get('heavy_check_mark', '') + " Your subscription has been renewed!",
                'ru': emoji_codes.get('heavy_check_mark', '') + " Ваша подписка продлена!"
            },
            'non-prolongable': {
                'en':
                    emoji_codes.get('warning_sign', '') + " Not enough on the balance to renew the tariff."
                                                          " When it ends, the bot keeps working for free in your"
                                                          f" first group of up to {constants.free_members} members;"
                                                          " the other groups, paid entry, posting limits"
                                                          " and access for a term stop. To keep them: /subscription",
                'ru':
                    emoji_codes.get('warning_sign', '') + " На балансе не хватает на продление тарифа."
                                                          " Когда он закончится, бот продолжит бесплатно работать"
                                                          f" в первой группе, если в ней до {constants.free_members}"
                                                          " участников, а остальные группы, платный вход, лимит"
                                                          " постов и доступ на срок выключатся. Чтобы оставить: /subscription"
            },
            'disabled': {
                'en':
                    emoji_codes.get('warning_sign', '') +
                    " Insufficient funds to renew!\n\n"
                    "The subscription has ended, you are on the free tariff: the bot keeps working in one chat"
                    f" (the first one you added, up to {constants.free_members} members), the others are switched off."
                    " To bring all chats back, pay for a tariff with the button below",
                'ru':
                    emoji_codes.get('warning_sign', '') +
                    " Недостаточно средств для продления!\n\n"
                    "Подписка закончилась, вы на бесплатном тарифе: бот продолжает работать в одной группе"
                    f" (первой добавленной, до {constants.free_members} участников), остальные выключены."
                    " Чтобы вернуть все группы, оплатите тариф по кнопке ниже"
            }
        },
        'fund': {
            'page': {
                'en':
                    "Select the balance currency. Then enter the amount or click on one of the buttons with the cost of the"
                    " bot's tariffs. After that, follow the payment instructions."
                    " If everything goes well, the bot will send you a notification",
                'ru':
                    "Выберите валюту баланса. Затем введите сумму или нажмите на одну из кнопок со стоимостями тарифов бота."
                    " После этого следуйте инструкциям оплаты."
                    " Если всё пройдёт успешно, бот пришлёт вам уведомление"
            },
            'currency_page': {
                'en': "Top up {currency} balance",
                'ru': "Пополнение баланса {currency}"
            },
            'fund_link_message': {
                'en': "To replenish your account, follow the link\n{link}",
                'ru': "Для пополнения счёта перейдите по ссылке\n{link}"
            },
            'telegram_stars': {
                'invoice_title': {
                    'en': "Telegram Stars balance",
                    'ru': "Баланс Telegram Stars"
                },
                'invoice_description': {
                    'en': "Top up your bot balance with {amount} Telegram Stars",
                    'ru': "Пополнение баланса бота на {amount} Telegram Stars"
                },
                'invoice_sent': {
                    'en': "Telegram Stars invoice sent",
                    'ru': "Счёт Telegram Stars отправлен"
                },
                'checkout_error': {
                    'en': "The payment cannot be processed. Please try again or contact the bot administrator.",
                    'ru': "Платёж не может быть обработан. Попробуйте ещё раз или свяжитесь с администратором бота."
                },
                'refunded': {
                    'en': "Telegram returned your payment of {amount} Stars, so what it bought is taken back. "
                          "Balance now: {balance} Stars.",
                    'ru': "Telegram вернул ваш платёж на {amount} Stars, поэтому оплаченное ими отменено. "
                          "Баланс теперь: {balance} Stars."
                }
            },
            'tariff_on': {
                'en': "✅ Paid, the tariff is on!",
                'ru': "✅ Оплачено, тариф включён!"
            },
            'success_payment': {
                'en': "Successful payment!",
                'ru': "Успешная оплата!"
            },
            'from_referral': {
                'initialed': {
                    'en': "User just signed up using your referral link!",
                    'ru': "Пользователь только что зарегистрировался по вашей реферальной ссылке!"
                },
                'prolonged': {
                    'en': "Your referral has replenished the balance, as a reward your tariff has been extended!",
                    'ru': "Ваш реферал пополнил баланс, в качестве награды ваш тариф продлен!"
                }
            },
            'errors': {
                'wrong_amount': {
                    'en': "The amount entered is incorrect, please try again",
                    'ru': "Сумма введена неверно, попробуйте ещё раз"
                },
                'wrong_currency': {
                    'en': "Wrong currency is set, please contact the bot administrator",
                    'ru': "Установлена неверная валюта, пожалуйста, свяжитесь с администратором бота"
                },
                'wrong_signature': {
                    'en':
                        "Payment notification received, but the security signature is invalid."
                        " Please contact the bot administrator",
                    'ru':
                        "Получено уведомление об оплате, но подпись безопасности неверная."
                        " Пожалуйста, свяжитесь с администратором бота"
                },
                'wrong_currency_income': {
                    'en':
                        "Payment notification received, but currencies are different."
                        " Please contact the bot administrator",
                    'ru':
                        "Получено уведомление об оплате, но валюты отличаются."
                        " Пожалуйста, свяжитесь с администратором бота"
                }
            }
        }
    },
    'work': {
        'removed_notice': {
            'text': {
                'en':
                    "Your message was removed: only whitelisted members can write in this group."
                    " If you need access, ask the group admin.",
                'ru':
                    "Ваше сообщение удалено: писать в этой группе могут только участники из белого списка."
                    " Если вам нужен доступ, обратитесь к администратору группы."
            },
            'ads': {
                'en':
                    "Your message was removed: links and reposts here need access. Everything else you can write"
                    " freely. If you need access, ask the group admin.",
                'ru':
                    "Ваше сообщение удалено: ссылки и репосты здесь только по доступу. Всё остальное можно писать"
                    " свободно. Если вам нужен доступ, обратитесь к администратору группы."
            },
            # A group with topics where some are free: said after the notice, in the topic the message was in
            'free_topics': {
                'en': "Some topics of this group are open to everyone: you can write there.",
                'ru': "Часть разделов этой группы открыта для всех: там писать можно."
            },
            'promo': {
                'en': f"Want the same for your group? One group of up to {constants.free_members} members is free: "
                      f"@{constants.bot_nickname}",
                'ru': f"Хотите так же в своей группе? Одна группа до {constants.free_members} участников бесплатно: "
                      f"@{constants.bot_nickname}"
            }
        }
    },
    'tariffs': {
        'index': {
            'en':
                f"{emoji_codes.get('bar_chart', '')} <b>Tariffs</b>, the price for {constants.tariff_duration_days} days\n\n"
                "Pick one and pay, it turns on by itself. The days you have left are not lost: they are added, "
                "recounted if the tariff is another.",
            'ru':
                f"{emoji_codes.get('bar_chart', '')} <b>Тарифы</b>, цена за {constants.tariff_duration_days} дней\n\n"
                "Выберите тариф и оплатите, он включится сам. Оставшиеся дни не пропадут: они прибавятся, а при "
                "смене тарифа пересчитаются."
        },
        'line': {'en': "{name}: {groups}, {price}", 'ru': "{name}: {groups}, {price}"},
        # The payment page, HTML
        'pay': {
            'page': {
                'en': f"{{name}}: {{groups}}, {constants.tariff_duration_days} days\n\nPick a way to pay. The tariff "
                      "turns on by itself right after the payment.\n\nThe monthly payment is cancelled any time: "
                      "Telegram → Settings → My Stars.",
                'ru': f"{{name}}: {{groups}}, {constants.tariff_duration_days} дней\n\nВыберите способ оплаты. Тариф "
                      "включится сам сразу после неё.\n\nЕжемесячную оплату можно отменить в любой момент: "
                      "Telegram → Настройки → Мои звёзды."
            },
            'stars_monthly': {'en': "⭐ {amount} Stars every month", 'ru': "⭐ {amount} Stars каждый месяц"},
            'stars_once': {'en': "⭐ {amount} Stars once", 'ru': "⭐ {amount} Stars один раз"},
            'card': {'en': "💳 {price} by a Russian card", 'ru': "💳 {price} картой"},
            'back': {'en': "⬅️ Tariffs", 'ru': "⬅️ Тарифы"},
            'description': {
                'en': f"{{groups}} for {constants.tariff_duration_days} days: posting limits, access for a term, paid entry",
                'ru': f"{{groups}} на {constants.tariff_duration_days} дней: лимит постов, доступ на срок, платный вход"
            },
        },
        'current': {
            'en': "<b>Your current conditions</b>",
            'ru': "<b>Ваши текущие условия</b>"
        },
        'list': {
            'wrapper': {
                'en': "{tariff_text} tariff",
                'ru': "{tariff_text} тариф"
            },
            0: {
                'en': "Free",
                'ru': "Бесплатный"
            },
            1: {
                'en': emoji_codes.get('bronze_medal', '') + " Initial",
                'ru': emoji_codes.get('bronze_medal', '') + " Начальный"
            },
            2: {
                'en': emoji_codes.get('silver_medal', '') + " Advanced",
                'ru': emoji_codes.get('silver_medal', '') + " Продвинутый"
            },
            3: {
                'en': emoji_codes.get('gold_medal', '') + " Professional",
                'ru': emoji_codes.get('gold_medal', '') + " Профессиональный"
            },
            4: {
                'en': emoji_codes.get('crown', '') + " Corporate",
                'ru': emoji_codes.get('crown', '') + " Корпоративный"
            }
        },
        'info': {
            'selected': {
                'en': "(selected)",
                'ru': "(выбран)"
            }
        }
    },
    'settings': {
        'page': {
            'en': f"{emoji_codes.get('gear', '')} Settings",
            'ru': f"{emoji_codes.get('gear', '')} Настройки"
        },
        'buttons': {
            'email': {
                'en': f"{emoji_codes.get('email', '')} E-Mail",
                'ru': f"{emoji_codes.get('email', '')} Почта"
            },
            'currency': {
                'en': f"{emoji_codes.get('credit_card', '')} Tariff payment currency",
                'ru': f"{emoji_codes.get('credit_card', '')} Валюта оплаты тарифа"
            }
        },
        'email': {
            'page': {
                'en':
                    f"{emoji_codes.get('email', '')} Email Setup\n"
                    "Current email: {email}\n\n"
                    "Send mail to update it",
                'ru':
                    f"{emoji_codes.get('email', '')} Настройка почты\n"
                    "Текущая почта: {email}\n\n"
                    "Отправьте почту, чтобы обновить её"
            },
            'empty': {
                'en': "empty",
                'ru': "не установлена"
            }
        },
        'currency': {
            'page': {
                'en':
                    f"{emoji_codes.get('credit_card', '')} Tariff payment currency\n"
                    "Current currency: {currency}\n\n"
                    "This affects tariff changes and future renewals. Existing balances are not converted.",
                'ru':
                    f"{emoji_codes.get('credit_card', '')} Валюта оплаты тарифа\n"
                    "Текущая валюта: {currency}\n\n"
                    "Это влияет на смену тарифа и будущие продления. Существующие балансы не конвертируются."
            }
        }
    },

    'navigation_builder': {
        'actions': {
            'page': {
                'en': "Page",
                'ru':
                    "Страница"
            },
            'of': {
                'en': "of",
                'ru': "из"
            },
            'back': {
                'en': "Go back",
                'ru': "Назад"
            }
        },
        'tips': {
            'tip_send_page_num_to_go': {
                'en': "Tip: send page number to go to it; send text to start searching",
                'ru': "Совет: отправьте номер страницы, чтобы перейти на неё; пришлите текст, чтобы начать поиск"
            }
        },
        'errors': {
            'empty': {
                'en': "No data",
                'ru':
                    "Данных нет"
            },
            'already_on_this_page': {
                'en': "Already on the page",
                'ru': "Эта страница уже открыта"
            },
            'page_does_not_exist': {
                'en': "The page does not exist, try to go to the first",
                'ru': "Страница не существует, попробуйте перейти на первую"
            }
        }
    }
}

# The texts of the owner tools replace and extend the ones above
merge(routed_messages, owner_tools_messages)
