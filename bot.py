"""
Бот «рефералы + задания + звёзды» на aiogram 3. Это главный файл (запуск), остальной код разложен по файлам рядом — список в README.md.

Что умеет:
  • обязательная подписка на основной канал и каналы спонсоров (ОП)
  • реферальная ссылка, награда в звёздах за друга, топ рефоводов
  • задания: подписаться на канал / запустить бота — за награду
  • ежедневный бонус за реф-ссылку в описании профиля (бот реально проверяет описание)
  • баланс, пополнение через Telegram Stars, свои задания (заказ подписчиков), модерация
  • вывод звёзд заявками — админ проверяет и подтверждает вручную
  • игры на баланс: слоты, кости, баскетбол, боулинг (кубики бросает сам Telegram)
  • раздел «Информация»: дата старта, сколько пользователей, сколько выплачено
  • админ-панель: статистика, рассылка, выгрузка, баны, модерация, выводы, каналы ОП

Переменные окружения (Railway → Variables, локально — файл .env):
  Обязательные:
    BOT_TOKEN             токен от @BotFather
    ADMIN_IDS             твой Telegram ID (несколько — через запятую)
    CHANNEL_ID            основной канал: @username или -100...
    DATABASE_URL          база данных; на Railway: ${{Postgres.DATABASE_URL}}
                          (без неё — файл bot.db; на Railway он стирается при каждом деплое,
                          если к сервису не подключён Volume)
  Необязательные (в скобках — значение по умолчанию):
    CHANNEL_URL           ссылка на основной канал (нужна только для приватного)
    REF_REWARD            награда за приглашённого друга, ⭐ (1)
    BONUS_REWARD          ежедневный бонус за ссылку в профиле, ⭐ (0.5)
    SUB_TASK_PRICE        сколько платит заказчик за 1 подписчика, ⭐ (1)
    SUB_TASK_REWARD       сколько получает исполнитель за подписку, ⭐ (0.5)
    BOT_TASK_PRICE        сколько платит заказчик за 1 запуск бота, ⭐ (0.5)
    BOT_TASK_REWARD       сколько получает исполнитель за запуск бота, ⭐ (0.25)
    TASK_MIN_QTY          минимум выполнений в одном задании (10)
    MIN_TOPUP             минимальное пополнение, ⭐ (50)
    TOPUP_BONUS           бонус к пополнению «от скольки ⭐ : сколько %», бонусные звёзды — только на задания
                          (100:5,250:10,500:15,1000:20; off — без бонуса)
    FRAUD_SCORE           с какого «риска накрутки» (0–100) друг не засчитывается и бонус не даётся (60, 0 = выкл)
    TASK_MIN_SECONDS      быстрее скольких секунд после показа задание не засчитывается (3)
    TASKS_PER_10_MIN      сколько заданий можно выполнить за 10 минут (30, 0 = без лимита)
    WITHDRAW_OPTIONS      суммы вывода через запятую, ⭐ (15,25,50,100)
    WITHDRAW_FEE_PERCENT  комиссия за вывод, % — списывается сверх суммы вывода (0 — без комиссии)
    HOLD_HOURS            сколько часов нельзя отписываться, иначе награда спишется (168 = 7 дней)
    MAX_REFS_PER_HOUR     лимит засчитанных друзей в час у одного человека (20, 0 = без лимита)
    ONLY_NEW_SUBSCRIBERS  не засчитывать друзей, которые уже были подписаны (true)
    REQUIRE_USERNAME      засчитывать друзей только с username (false)
    SUPPORT_CONTACT       контакт для вопросов по оплате (по умолчанию @ewiqc)
    WITHDRAW_MIN_REFS     сколько засчитанных друзей нужно, чтобы выводить звёзды (3, 0 = без условия)
    PAYOUTS_URL           ссылка на канал выплат (https://t.me/Gromix10Stars, пусто — не показывать)
    PAYOUTS_CHANNEL       куда бот постит подтверждённые выплаты: @канал или -100... (@Gromix10Stars, off — не постить).
                          Бот должен быть админом этого канала с правом «Публикация сообщений»
    CHAT_URL              ссылка на чат бота (https://t.me/ChatGromix10Stars, пусто — не показывать)
    REF_TASKS_REQUIRED    сколько заданий должен выполнить друг, чтобы засчитаться (5, 0 = не нужно)
    GAMES_ENABLED         игры на баланс включены (true)
    GAME_MIN_BET          минимальная ставка в играх, ⭐ (0.5)
    GAME_MAX_BET          максимальная ставка в играх, ⭐ (25)
    BOT_START_DATE        дата старта для раздела «Информация», например 17.11.2026
                          (по умолчанию — дата регистрации первого пользователя)
    CUSTOM_EMOJI          премиум-эмодзи вместо обычных смайлов: ⭐=5368324170671202286,🎯=5370869711888194012
                          (удобнее настроить прямо в боте: /emoji)
"""

import asyncio
import logging
from html import escape

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, Message

import premium_emoji
from config import (
    ADMIN_IDS,
    BOT_TOKEN,
    GAMES_ENABLED,
    PAYOUTS_CHANNEL,
    PAYOUTS_CHAT,
    REF_REWARD,
    THROTTLE_SECONDS,
    fmt,
    log,
)
from utils import _run_in_background, notify_admins
from db_models import engine, init_db
from db_games import ref_margin
from subscription import check_channel_access
from premium_emoji import load_emoji_map, setup_bot
from keyboards import main_menu
from middlewares import BanMiddleware, SpeedMiddleware, ThrottleMiddleware
from background import DB_FAR_TEXT, DB_LOST_TEXT, db_is_far, db_will_be_lost, health_watcher, hold_checker
from user_start import user_router
from admin_main import admin_router
from admin_withdraw import PAYOUTS_ADMIN_HINT, can_post_payouts
# Файлы с обработчиками подключаются в этом порядке — от него зависит, какой обработчик сработает первым
import user_menu  # noqa: F401
import user_balance  # noqa: F401
import user_tasks  # noqa: F401
import user_task_create  # noqa: F401
import user_games  # noqa: F401
import admin_money  # noqa: F401
import admin_users  # noqa: F401
import admin_emoji  # noqa: F401


# =====================================================================
# Всё остальное (должно быть последним)
# =====================================================================

@user_router.message()
async def fallback(message: Message) -> None:
    await message.answer("Не понял 🤔 Пользуйся кнопками меню 👇", reply_markup=main_menu())


def build_dispatcher() -> Dispatcher:
    dp = Dispatcher(storage=MemoryStorage())
    dp.message.outer_middleware(SpeedMiddleware())
    dp.callback_query.outer_middleware(SpeedMiddleware())
    dp.message.outer_middleware(BanMiddleware())
    dp.callback_query.outer_middleware(BanMiddleware())
    dp.callback_query.outer_middleware(ThrottleMiddleware(THROTTLE_SECONDS))
    dp.include_router(admin_router)  # порядок важен: сначала админка
    dp.include_router(user_router)
    return dp


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")

    await init_db()
    await load_emoji_map()
    bot = Bot(token=BOT_TOKEN,
              default=DefaultBotProperties(parse_mode=ParseMode.HTML, link_preview_is_disabled=True))
    setup_bot(bot)
    dp = build_dispatcher()

    await bot.set_my_commands([
        BotCommand(command="start", description="Главное меню"),
        BotCommand(command="link", description="Моя реферальная ссылка"),
        BotCommand(command="tasks", description="Задания"),
        BotCommand(command="balance", description="Мой баланс"),
        BotCommand(command="bonus", description="Ежедневный бонус"),
        BotCommand(command="stats", description="Моя статистика"),
        BotCommand(command="top", description="Топ рефоводов"),
        *([BotCommand(command="games", description="Игры")] if GAMES_ENABLED else []),
        BotCommand(command="info", description="Информация о боте"),
        BotCommand(command="paysupport", description="Помощь с оплатой"),
        BotCommand(command="terms", description="Правила"),
    ])
    await check_channel_access(bot)
    if not ADMIN_IDS:
        log.warning("ADMIN_IDS пустой — админ-панель никому не доступна.")
    if REF_REWARD > ref_margin():
        log.warning("Награда за друга (%s⭐) больше, чем бот зарабатывает на его заданиях (%s⭐) — рефералы в минус. "
                    "Подними REF_TASKS_REQUIRED или уменьши REF_REWARD.", fmt(REF_REWARD), fmt(ref_margin()))
    if db_will_be_lost():
        log.warning("База SQLite лежит внутри контейнера Railway и стирается при каждом деплое! Подключи PostgreSQL.")
        await notify_admins(bot, DB_LOST_TEXT)
    if db_is_far():
        log.warning("PostgreSQL подключён по внешнему адресу — запросы к базе медленные. "
                    "Поставь DATABASE_URL=${{Postgres.DATABASE_URL}}")
        await notify_admins(bot, DB_FAR_TEXT)
    if PAYOUTS_CHAT is not None and await can_post_payouts(bot) is False:
        log.warning("Бот не может постить в канал выплат %s — сделай его админом с правом публикации.", PAYOUTS_CHAT)
        await notify_admins(bot, "⚠️ <b>Бот не может постить в канал выплат.</b>\n\n"
                                 + PAYOUTS_ADMIN_HINT.format(channel=escape(PAYOUTS_CHANNEL)))

    if premium_emoji.EMOJI_MAP:
        log.info("Премиум-эмодзи включены: %s", " ".join(premium_emoji.EMOJI_MAP))
    _run_in_background(hold_checker(bot))
    _run_in_background(health_watcher(bot))
    await bot.delete_webhook(drop_pending_updates=False)
    log.info("Бот запущен")
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
