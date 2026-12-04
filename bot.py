"""
Бот «рефералы + задания + звёзды» на aiogram 3. Это главный файл (запуск), весь код в одном этом файле.

Что умеет:
  • обязательная подписка на основной канал и каналы спонсоров (ОП) + авто-ОП от Flyer (FLYER_API_KEY)
  • задания спонсоров Flyer и Flowly в разделе «Задания» (FLOWLY_API_KEY)
  • реферальная ссылка, награда в звёздах за друга
  • задания: подписаться на канал / запустить бота — за награду
  • ежедневный бонус за реф-ссылку в описании профиля (бот реально проверяет описание)
  • баланс, пополнение через Telegram Stars, свои задания (заказ подписчиков), модерация
  • вывод звёзд заявками — админ проверяет и подтверждает вручную
  • игры на баланс: слоты, кости, баскетбол, боулинг (кубики бросает сам Telegram)
  • раздел «Информация»: дата старта, сколько пользователей, сколько выплачено
  • админ-панель: статистика, рассылка, выгрузка, баны, модерация, выводы,
    каналы ОП (можно с лимитом подписчиков — канал сам уберётся, когда наберёт), чеки на звёзды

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
    REF_REWARD            награда за приглашённого друга, ⭐ (3)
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
    REQUIRE_USERNAME      засчитывать друзей только с username (true)
    REF_FILTER_NEW        не засчитывать слишком новые аккаунты (true); NEW_ACCOUNT_DAYS — сколько дней (30),
                          NEW_IDS_PER_DAY — сколько ID Telegram выдаёт в день, для оценки возраста (2500000)
    REF_FILTER_LANG       не засчитывать друзей с языком «дешёвых» стран (true); список — BLOCKED_LANGS
                          (hi,bn,ur,id,vi,fa,ar,...). Всё это можно менять в админке: 🛡 Фильтры друзей
    SUPPORT_CONTACT       контакт для вопросов по оплате (по умолчанию @ewiqc)
    FLOWLY_API_KEY        ключ Flowly (flowly.guru / @FlowlyServiceBot → карточка бота → Интеграция);
                          пусто — Flowly выключен. Спонсоры Flowly показываются как задания в «Заданиях»
    FLOWLY_TASKS          задания Flowly в разделе «Задания» (true)
    FLOWLY_TASK_REWARD    награда человеку за 1 задание Flowly, ⭐ (0.25)
    FLOWLY_OP             ещё и обязательная подписка Flowly при входе в бот (false — только задания).
                          FLOWLY_OFFERS — сколько каналов показывать в ОП за раз (3)
    FLYER_API_KEY         ключ Flyer для автоматической ОП (@FlyerServiceBot → Интеграция; пусто — Flyer выключен)
    WITHDRAW_MIN_REFS     сколько друзей нужно пригласить, чтобы выводить звёзды (3, 0 = без условия).
                          Для вывода считаются все пришедшие по ссылке, даже без награды за них
    PAYOUTS_URL           ссылка на канал выплат (https://t.me/Gromix10Stars, пусто — не показывать)
    PAYOUTS_CHANNEL       куда бот постит подтверждённые выплаты: @канал или -100... (@Gromix10Stars, off — не постить).
                          Бот должен быть админом этого канала с правом «Публикация сообщений»
    CHAT_URL              ссылка на чат бота (https://t.me/ChatGromix10Stars, пусто — не показывать)
    REF_TASKS_REQUIRED    сколько заданий должен выполнить друг, чтобы засчитаться (0 = сразу, без заданий)
    GAMES_ENABLED         игры на баланс включены (true)
    GAME_MIN_BET          минимальная ставка в играх, ⭐ (0.5)
    GAME_MAX_BET          максимальная ставка в играх, ⭐ (25)
    BOT_START_DATE        дата старта для раздела «Информация», например 17.11.2026
                          (по умолчанию — дата регистрации первого пользователя)
    CUSTOM_EMOJI          премиум-эмодзи вместо обычных смайлов: ⭐=5368324170671202286,🎯=5370869711888194012
                          (удобнее настроить прямо в боте: /emoji)
"""


import logging
import os
import re
import asyncio
import time
import secrets
import aiohttp
import csv
import io
from datetime import datetime, timezone, timedelta
from aiogram import Bot, BaseMiddleware, F, Router, Dispatcher
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)
from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Integer,
    String,
    UniqueConstraint,
    event as sa_event,
    inspect,
    text,
    select,
    func,
    or_,
    union_all,
    update,
    delete,
)
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from html import escape
from typing import Any, Callable, Awaitable
from aiogram.client.default import Default, DefaultBotProperties
from aiogram.client.session.middlewares.base import BaseRequestMiddleware
from aiogram.enums import ParseMode, ChatMemberStatus
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    User as TgUser,
    CallbackQuery,
    CopyTextButton,
    Message,
    TelegramObject,
    PreCheckoutQuery,
    LabeledPrice,
    MessageOriginChannel,
    MessageOriginUser,
    BufferedInputFile,
    BotCommand,
)
from dataclasses import dataclass
from enum import Enum
from sqlalchemy.exc import IntegrityError
from urllib.parse import quote
from collections import deque
from aiogram.filters import Command, CommandObject, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage


# ============================================================================
# CONFIG: Настройки: читает переменные окружения (.env / Railway Variables) и общие мелкие функции.
# ============================================================================

try:  # .env нужен только для запуска на своём компьютере
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

log = logging.getLogger("refbot")

# =====================================================================
# НАСТРОЙКИ (из переменных окружения)
# =====================================================================

class ConfigError(Exception):
    pass


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def _env_bool(name: str, default: bool) -> bool:
    raw = _env(name)
    if not raw:
        return default
    return raw.lower() in ("1", "true", "yes", "y", "on", "да")


def _env_int(name: str, default: int) -> int:
    raw = _env(name)
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        raise ConfigError(f"{name} должен быть целым числом, а сейчас там «{raw}»")


def _env_money(name: str, default: float) -> int:
    """Сумма в звёздах -> в сотых долях звезды (0.5 -> 50). Так нет ошибок округления."""
    raw = _env(name)
    if not raw:
        return round(default * 100)
    try:
        value = float(raw.replace(",", "."))
    except ValueError:
        raise ConfigError(f"{name} должен быть числом (например 0.5), а сейчас там «{raw}»")
    if value < 0:
        raise ConfigError(f"{name} не может быть отрицательным")
    return round(value * 100)


def _is_number(value: str) -> bool:
    return value.isascii() and value.isdigit()


def _env_int_list(name: str, default: list[int]) -> list[int]:
    raw = _env(name)
    if not raw:
        return default
    result = set()
    for part in raw.replace(" ", "").split(","):
        if not part:
            continue
        if not _is_number(part) or int(part) <= 0:
            raise ConfigError(f"{name}: «{part}» — нужны целые числа через запятую")
        result.add(int(part))
    return sorted(result)


def _parse_admin_ids(raw: str) -> frozenset[int]:
    ids = set()
    for part in raw.replace(" ", "").split(","):
        if not part:
            continue
        if not _is_number(part):
            raise ConfigError(f"ADMIN_IDS: «{part}» не похоже на Telegram ID. Нужны числа через запятую")
        ids.add(int(part))
    return frozenset(ids)


def _parse_chat_ref(raw: str) -> int | str:
    """@name, https://t.me/name или -100123 -> то, что понимает Telegram API."""
    raw = raw.strip()
    for prefix in ("https://t.me/", "http://t.me/", "t.me/"):
        if raw.startswith(prefix):
            raw = raw[len(prefix):].strip("/")
            if raw.startswith("+") or raw.startswith("joinchat"):
                raise ConfigError(
                    "для приватного канала укажи числовой ID вида -100..., а ссылку-приглашение — отдельно"
                )
            break
    if _is_number(raw.lstrip("-")):
        return int(raw)
    return raw if raw.startswith("@") else "@" + raw


def _normalize_db_url(raw: str) -> str:
    # Railway выдаёт postgresql://..., а нам нужен асинхронный драйвер asyncpg
    if raw.startswith("postgres://"):
        raw = "postgresql://" + raw[len("postgres://"):]
    if raw.startswith("postgresql://"):
        raw = "postgresql+asyncpg://" + raw[len("postgresql://"):]
    return raw


def _default_db_url() -> str:
    """Без DATABASE_URL — файл SQLite. Если к сервису на Railway подключён Volume, кладём файл туда."""
    volume = os.getenv("RAILWAY_VOLUME_MOUNT_PATH", "").strip().rstrip("/")
    if volume:
        return f"sqlite+aiosqlite:///{volume}/bot.db"
    return "sqlite+aiosqlite:///bot.db"


EMOJI_OFF_WORDS = {"off", "-", "0", "выкл", "нет", "none"}


def emoji_key(value: str) -> str:
    """'⭐️' и '⭐' — один и тот же смайл: убираем невидимый символ U+FE0F."""
    return value.replace("\ufe0f", "").strip()


def is_emoji_key(value: str) -> bool:
    """Похоже на обычный смайл: без букв, цифр, пробелов и служебных символов."""
    return 0 < len(value) <= 16 and not re.search(r"[0-9A-Za-zА-Яа-яЁё_\s<>&\"'=:,;]", value)


def is_emoji_id(value: str) -> bool:
    return value.isascii() and value.isdigit() and 5 <= len(value) <= 25


def _parse_custom_emoji(raw: str) -> dict[str, str]:
    """'⭐=5368324170671202286, 🎯=5370869711888194012' -> {'⭐': '5368...', '🎯': '5370...'}"""
    result: dict[str, str] = {}
    for part in re.split(r"[,;\n]+", raw):
        part = part.strip()
        if not part:
            continue
        match = re.fullmatch(r"(.+?)\s*[=:]\s*(\d+)", part)
        if not match or not is_emoji_key(emoji_key(match[1])) or not is_emoji_id(match[2]):
            raise ConfigError(f"CUSTOM_EMOJI: не понял «{part}». Пример: ⭐=5368324170671202286,🎯=5370869711888194012")
        result[emoji_key(match[1])] = match[2]
    return result


def _parse_topup_bonus(raw: str) -> list[tuple[int, int]]:
    """'100:5,250:10' -> [(100, 5), (250, 10)]: от 100⭐ +5%, от 250⭐ +10%."""
    if raw.lower() in ("", "0", "off", "нет", "none"):
        return []
    result = []
    for part in raw.replace(" ", "").split(","):
        if not part:
            continue
        match = re.fullmatch(r"(\d{1,6}):(\d{1,2})", part)
        if not match or int(match[2]) > 50:
            raise ConfigError(f"TOPUP_BONUS: «{part}» — нужно «от_скольки_звёзд:процент», процент не больше 50. "
                              f"Пример: 100:5,250:10,500:15,1000:20")
        result.append((int(match[1]), int(match[2])))
    return sorted(result)


def _parse_date(raw: str) -> datetime | None:
    if not raw:
        return None
    for pattern in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw, pattern)
        except ValueError:
            pass
    raise ConfigError(f"BOT_START_DATE: «{raw}» — нужна дата вида 17.11.2026")


try:
    BOT_TOKEN = _env("BOT_TOKEN")
    if not BOT_TOKEN:
        raise ConfigError("не задан BOT_TOKEN (токен от @BotFather)")

    ADMIN_IDS = _parse_admin_ids(_env("ADMIN_IDS"))

    if not _env("CHANNEL_ID"):
        raise ConfigError("не задан CHANNEL_ID (например @my_channel или -1001234567890)")
    try:
        CHANNEL_ID = _parse_chat_ref(_env("CHANNEL_ID"))
    except ConfigError as e:
        raise ConfigError(f"CHANNEL_ID: {e} (ссылку положи в CHANNEL_URL)")

    CHANNEL_URL = _env("CHANNEL_URL")
    if not CHANNEL_URL:
        if isinstance(CHANNEL_ID, str):
            CHANNEL_URL = f"https://t.me/{CHANNEL_ID.lstrip('@')}"
        else:
            raise ConfigError("для приватного канала укажи CHANNEL_URL (ссылку-приглашение)")

    DATABASE_URL = _normalize_db_url(_env("DATABASE_URL") or _default_db_url())

    REF_REWARD = _env_money("REF_REWARD", 3)
    BONUS_REWARD = _env_money("BONUS_REWARD", 0.5)
    SUB_TASK_PRICE = _env_money("SUB_TASK_PRICE", 1)
    SUB_TASK_REWARD = _env_money("SUB_TASK_REWARD", 0.5)
    BOT_TASK_PRICE = _env_money("BOT_TASK_PRICE", 0.5)
    BOT_TASK_REWARD = _env_money("BOT_TASK_REWARD", 0.25)
    TASK_MIN_QTY = max(1, _env_int("TASK_MIN_QTY", 10))
    MIN_TOPUP = max(1, _env_int("MIN_TOPUP", 50))
    WITHDRAW_OPTIONS = _env_int_list("WITHDRAW_OPTIONS", [15, 25, 50, 100])
    WITHDRAW_FEE_PERCENT = _env_int("WITHDRAW_FEE_PERCENT", 0)
    if not 0 <= WITHDRAW_FEE_PERCENT <= 50:
        raise ConfigError("WITHDRAW_FEE_PERCENT — от 0 до 50")
    if SUB_TASK_REWARD >= SUB_TASK_PRICE or BOT_TASK_REWARD >= BOT_TASK_PRICE:
        raise ConfigError("награда исполнителю (SUB_TASK_REWARD / BOT_TASK_REWARD) должна быть меньше цены "
                          "для заказчика (SUB_TASK_PRICE / BOT_TASK_PRICE), иначе каждое задание в минус")
    HOLD_HOURS = max(0, _env_int("HOLD_HOURS", 168))
    MAX_REFS_PER_HOUR = _env_int("MAX_REFS_PER_HOUR", 20)
    ONLY_NEW_SUBSCRIBERS = _env_bool("ONLY_NEW_SUBSCRIBERS", True)
    # Фильтры друзей (их можно включать/выключать в админке: 🛡 Фильтры друзей)
    REQUIRE_USERNAME = _env_bool("REQUIRE_USERNAME", True)          # без username — не засчитываем
    REF_FILTER_NEW = _env_bool("REF_FILTER_NEW", True)              # слишком новые аккаунты — не засчитываем
    NEW_ACCOUNT_DAYS = max(1, _env_int("NEW_ACCOUNT_DAYS", 30))      # «новый» = моложе стольких дней (примерно)
    NEW_IDS_PER_DAY = max(1, _env_int("NEW_IDS_PER_DAY", 2_500_000))  # сколько ID Telegram выдаёт в день (примерно)
    REF_FILTER_LANG = _env_bool("REF_FILTER_LANG", True)            # языки «дешёвых» стран — не засчитываем
    BLOCKED_LANGS = _env("BLOCKED_LANGS", "hi,bn,ur,ne,si,ta,te,mr,gu,pa,ml,kn,id,ms,vi,tl,fil,my,km,lo,"
                                          "fa,ps,ar,am,so,sw,ha,yo,ig")
    SUPPORT_CONTACT = _env("SUPPORT_CONTACT", "@ewiqc") or "@ewiqc"
    FLYER_API_KEY = _env("FLYER_API_KEY")   # ключ Flyer (авто-ОП); пусто — Flyer выключен
    FLOWLY_API_KEY = _env("FLOWLY_API_KEY")                      # ключ Flowly; пусто — Flowly выключен
    FLOWLY_TASKS = _env_bool("FLOWLY_TASKS", True)               # задания Flowly в разделе «Задания»
    FLOWLY_TASK_REWARD = _env_money("FLOWLY_TASK_REWARD", 0.25)  # награда за 1 задание Flowly, ⭐
    FLOWLY_OP = _env_bool("FLOWLY_OP", False)                    # ОП Flowly при входе (false — только задания)
    FLOWLY_OFFERS = min(10, max(1, _env_int("FLOWLY_OFFERS", 3)))  # сколько каналов Flowly показывать в ОП
    FLYER_TASKS = _env_bool("FLYER_TASKS", True)                 # задания Flyer в разделе «Задания»
    FLYER_TASK_REWARD = _env_money("FLYER_TASK_REWARD", 0.25)    # награда за 1 задание Flyer, ⭐
    WITHDRAW_MIN_REFS = max(0, _env_int("WITHDRAW_MIN_REFS", 3))
    PAYOUTS_URL = _env("PAYOUTS_URL", "https://t.me/Gromix10Stars")
    CHAT_URL = _env("CHAT_URL", "https://t.me/ChatGromix10Stars")
    PAYOUTS_CHANNEL = _env("PAYOUTS_CHANNEL", "@Gromix10Stars")
    PAYOUTS_CHAT = (None if PAYOUTS_CHANNEL.lower() in ("", "0", "off", "нет", "none")
                    else _parse_chat_ref(PAYOUTS_CHANNEL))
    for _name, _url in (("PAYOUTS_URL", PAYOUTS_URL), ("CHAT_URL", CHAT_URL)):
        if _url and not re.fullmatch(r"https?://\S+", _url):
            raise ConfigError(f"{_name}: нужна ссылка вида https://t.me/..., а сейчас «{_url}»")
    CUSTOM_EMOJI = _parse_custom_emoji(_env("CUSTOM_EMOJI"))
    REF_TASKS_REQUIRED = max(0, _env_int("REF_TASKS_REQUIRED", 0))
    GAMES_ENABLED = _env_bool("GAMES_ENABLED", True)
    GAME_MIN_BET = _env_money("GAME_MIN_BET", 0.5)
    FREE_SPIN_BET = _env_money("FREE_SPIN_BET", 0.25)   # бесплатный спин в слотах раз в сутки (ставка за счёт бота; 0 — выкл)
    GAME_MAX_BET = _env_money("GAME_MAX_BET", 25)
    if GAME_MIN_BET < 1 or GAME_MAX_BET < GAME_MIN_BET:
        raise ConfigError("GAME_MIN_BET должна быть больше 0, а GAME_MAX_BET — не меньше GAME_MIN_BET")
    BOT_START_DATE = _parse_date(_env("BOT_START_DATE"))
    TOPUP_BONUS = _parse_topup_bonus(_env("TOPUP_BONUS", "100:5,250:10,500:15,1000:20"))
    FRAUD_SCORE = max(0, _env_int("FRAUD_SCORE", 60))
    TASK_MIN_SECONDS = max(0, _env_int("TASK_MIN_SECONDS", 3))
    TASKS_PER_10_MIN = max(0, _env_int("TASKS_PER_10_MIN", 30))
    if TOPUP_BONUS:
        # задания, оплаченные бонусными, бот оплачивает исполнителям из своей комиссии — она должна это покрывать
        top_pct = max(pct for _, pct in TOPUP_BONUS)
        for _price, _reward in ((SUB_TASK_PRICE, SUB_TASK_REWARD), (BOT_TASK_PRICE, BOT_TASK_REWARD)):
            if _reward * (100 + top_pct) >= _price * 100:
                raise ConfigError(f"TOPUP_BONUS до {top_pct}% слишком большой для цен заданий: бот будет платить "
                                  f"исполнителям больше, чем получил. Уменьши бонус или награду исполнителю.")
except ConfigError as e:
    raise SystemExit(f"❌ Ошибка настройки: {e}")

MAX_TOPUP = 10000                 # максимум одного счёта в Telegram Stars
MAX_TASK_QTY = 100000
HOLD_CHECK_INTERVAL = 3600        # как часто (сек) проверять, не отписались ли исполнители
THROTTLE_SECONDS = 0.5            # защита от спама кнопками
BOT_TASK_FRESH_MINUTES = 10       # пересланное сообщение от бота должно быть не старше


def fmt(cents: int) -> str:
    """50 -> '0.5', 100 -> '1', 125 -> '1.25'."""
    value = f"{cents / 100:.2f}".rstrip("0").rstrip(".")
    return "0" if value in ("", "-0") else value


def utcnow() -> datetime:
    """Текущее время в UTC (без часового пояса — одинаково для SQLite и PostgreSQL)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def plural(n: int, one: str, few: str, many: str) -> str:
    """plural(5, 'задание', 'задания', 'заданий') -> 'заданий'."""
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def hold_period() -> str:
    """168 -> '7 дней', 72 -> '3 дня', 36 -> '36 ч'."""
    if HOLD_HOURS and HOLD_HOURS % 24 == 0:
        days = HOLD_HOURS // 24
        return f"{days} {plural(days, 'день', 'дня', 'дней')}"
    return f"{HOLD_HOURS} ч"


def topup_bonus(stars: int) -> int:
    """Бонус в сотых ⭐ за пополнение на stars звёзд (по ступеням TOPUP_BONUS)."""
    percent = 0
    for min_stars, pct in TOPUP_BONUS:
        if stars >= min_stars:
            percent = pct
    return stars * percent  # stars * 100 * percent / 100


# ============================================================================
# UTILS: Общие помощники: отправка сообщений без падений, уведомления админам, фоновые задачи.
# ============================================================================

async def safe_send(bot: Bot, chat_id: int, text_: str, **kwargs) -> None:
    """Отправка, которая не падает, если человек заблокировал бота."""
    try:
        await bot.send_message(chat_id, text_, **kwargs)
    except TelegramAPIError:
        pass
async def notify_admins(bot: Bot, text_: str, **kwargs) -> None:
    for admin_id in ADMIN_IDS:
        await safe_send(bot, admin_id, text_, **kwargs)
_background_tasks: set[asyncio.Task] = set()
def _run_in_background(coro) -> None:
    task = asyncio.create_task(coro)
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)


# ============================================================================
# DB_MODELS: База данных: таблицы, подключение к базе, создание и обновление таблиц при запуске.
# ============================================================================

# =====================================================================
# БАЗА ДАННЫХ: таблицы
# =====================================================================

class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)  # Telegram ID
    username: Mapped[str | None] = mapped_column(String(64), nullable=True)
    first_name: Mapped[str | None] = mapped_column(String(128), nullable=True)

    referrer_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, index=True)  # кто пригласил
    was_member_before: Mapped[bool] = mapped_column(Boolean, default=False)  # был подписан до бота
    ref_counted: Mapped[bool] = mapped_column(Boolean, default=False)  # засчитан пригласившему
    counted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    ref_status: Mapped[str | None] = mapped_column(String(16), nullable=True)  # hold / ok / revoked
    ref_reward: Mapped[int] = mapped_column(Integer, default=0)  # сколько получил пригласивший

    points: Mapped[int] = mapped_column(Integer, default=0, index=True)  # засчитанные друзья (для топа)
    balance: Mapped[int] = mapped_column(Integer, default=0)  # баланс в сотых долях ⭐
    bonus_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # когда брал бонус
    free_spin_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # бесплатный спин в слотах
    game_bet: Mapped[int] = mapped_column(Integer, default=100)  # ставка в играх, сотые ⭐
    bonus_total: Mapped[int] = mapped_column(Integer, default=0)  # сколько всего получил бонусов дня
    bonus_balance: Mapped[int] = mapped_column(Integer, default=0)  # бонусные ⭐ от пополнений — только на задания
    risk: Mapped[int] = mapped_column(Integer, default=0)  # риск накрутки 0..100, -1 — админ проверил вручную
    risk_notes: Mapped[str | None] = mapped_column(String(255), nullable=True)
    risk_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    is_banned: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Sponsor(Base):
    """Дополнительные каналы обязательной подписки (основной задаётся в CHANNEL_ID)."""
    __tablename__ = "sponsors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    title: Mapped[str] = mapped_column(String(128))
    url: Mapped[str] = mapped_column(String(256))
    target: Mapped[int] = mapped_column(Integer, default=0)  # сколько подписчиков нужно набрать (0 — без лимита)
    joined: Mapped[int] = mapped_column(Integer, default=0)  # сколько уже подписалось через бота
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class SponsorJoin(Base):
    """Кто подписался на канал ОП через бота: seen — бот показал канал, joined — подписался и засчитан."""
    __tablename__ = "sponsor_joins"
    __table_args__ = (UniqueConstraint("sponsor_id", "user_id", name="uq_sponsor_joins_sponsor_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sponsor_id: Mapped[int] = mapped_column(Integer, index=True)
    user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    status: Mapped[str] = mapped_column(String(8))  # seen / joined


class Check(Base):
    """Чек от админа: ссылка, по которой каждый может один раз забрать звёзды, пока есть активации."""
    __tablename__ = "checks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    amount: Mapped[int] = mapped_column(Integer)          # сколько получает каждый, сотые ⭐
    activations: Mapped[int] = mapped_column(Integer)     # сколько всего активаций
    used: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class CheckUse(Base):
    """Кто уже активировал чек (один раз на человека)."""
    __tablename__ = "check_uses"
    __table_args__ = (UniqueConstraint("check_id", "user_id", name="uq_check_uses_check_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    check_id: Mapped[int] = mapped_column(Integer, index=True)
    user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Task(Base):
    """Задание: подписаться на канал или запустить бота."""
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(BigInteger, index=True)
    kind: Mapped[str] = mapped_column(String(16))  # channel / bot
    chat_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)  # для канала
    target: Mapped[str] = mapped_column(String(64), index=True)  # username бота маленькими буквами
    title: Mapped[str] = mapped_column(String(128))
    url: Mapped[str] = mapped_column(String(256))
    quantity: Mapped[int] = mapped_column(Integer)
    done_count: Mapped[int] = mapped_column(Integer, default=0)
    price: Mapped[int] = mapped_column(Integer)  # сколько заплатил заказчик за 1 выполнение (сотые ⭐)
    reward: Mapped[int] = mapped_column(Integer)  # сколько получает исполнитель (сотые ⭐)
    status: Mapped[str] = mapped_column(String(16), index=True)
    bonus_left: Mapped[int] = mapped_column(Integer, default=0)  # бонусные ⭐ внутри задания (вернутся бонусными)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class TaskAction(Base):
    """Что пользователь сделал с заданием: выполнил, пропустил, награду списали."""
    __tablename__ = "task_actions"
    __table_args__ = (UniqueConstraint("task_id", "user_id", name="uq_task_actions_task_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(Integer, index=True)
    user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    status: Mapped[str] = mapped_column(String(16), index=True)  # done / confirmed / revoked / skipped
    reward: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Payment(Base):
    """Пополнения через Telegram Stars."""
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    amount: Mapped[int] = mapped_column(Integer)  # в целых звёздах
    charge_id: Mapped[str] = mapped_column(String(128), unique=True)
    refunded: Mapped[bool] = mapped_column(Boolean, default=False)
    bonus: Mapped[int] = mapped_column(Integer, default=0)  # бонус к пополнению, сотые ⭐
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Withdrawal(Base):
    """Заявки на вывод звёзд."""
    __tablename__ = "withdrawals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    amount: Mapped[int] = mapped_column(Integer)  # сотые ⭐
    fee: Mapped[int] = mapped_column(Integer, default=0)  # комиссия за вывод, сотые ⭐
    status: Mapped[str] = mapped_column(String(16), index=True)  # pending / paid / rejected
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class GameRound(Base):
    """Сыгранные игры: ставка, что выпало, сколько выиграно."""
    __tablename__ = "game_rounds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    game: Mapped[str] = mapped_column(String(16))
    bet: Mapped[int] = mapped_column(Integer)      # сотые ⭐
    value: Mapped[int] = mapped_column(Integer)    # что выпало
    payout: Mapped[int] = mapped_column(Integer)   # сколько вернули игроку (0 — проигрыш)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class FlyerTaskDone(Base):
    """Выполненные задания спонсоров Flyer и Flowly (signature «flowly:ID»): одно задание — одна награда."""
    __tablename__ = "flyer_tasks_done"
    __table_args__ = (UniqueConstraint("user_id", "signature", name="uq_flyer_tasks_done_user_sig"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    signature: Mapped[str] = mapped_column(String(255))
    reward: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Setting(Base):
    """Настройки, которые админ меняет прямо в боте (например, фильтры друзей)."""
    __tablename__ = "bot_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(String(2000), default="")


class CustomEmoji(Base):
    """Премиум-эмодзи, заданные в админке (/emoji). Пустой emoji_id — смайл выключен."""
    __tablename__ = "custom_emoji"

    emoji: Mapped[str] = mapped_column(String(32), primary_key=True)  # обычный смайл, например ⭐
    emoji_id: Mapped[str] = mapped_column(String(32), default="")     # ID премиум-эмодзи


# Статусы
T_MODERATION, T_ACTIVE, T_PAUSED = "moderation", "active", "paused"
T_COMPLETED, T_CANCELLED, T_REJECTED = "completed", "cancelled", "rejected"
A_DONE, A_CONFIRMED, A_REVOKED, A_SKIPPED = "done", "confirmed", "revoked", "skipped"
W_PENDING, W_PAID, W_REJECTED = "pending", "paid", "rejected"
REF_HOLD, REF_OK, REF_REVOKED = "hold", "ok", "revoked"
REF_FRAUD = "fraud"  # друг похож на накрутку — не засчитывается (админ может снять: /trust)
REF_STATUS_NAMES = {REF_HOLD: "на проверке", REF_OK: "проверен", REF_REVOKED: "списан за отписку",
                    REF_FRAUD: "похож на накрутку — /trust, если это ошибка"}

TASK_EMOJI = {T_COMPLETED: "✅", T_ACTIVE: "🔥", T_CANCELLED: "⛔", T_PAUSED: "⏸", T_MODERATION: "⏳", T_REJECTED: "⚠️"}
TASK_STATUS_NAME = {
    T_COMPLETED: "завершено", T_ACTIVE: "выполняется", T_CANCELLED: "отменено",
    T_PAUSED: "на паузе", T_MODERATION: "на модерации", T_REJECTED: "отклонено модерацией",
}

_pool_options = {"pool_size": 10, "max_overflow": 20, "pool_recycle": 1800} if DATABASE_URL.startswith("postgresql") else {}
engine = create_async_engine(DATABASE_URL, echo=False, pool_pre_ping=True, **_pool_options)
Session = async_sessionmaker(engine, expire_on_commit=False)

if DATABASE_URL.startswith("sqlite"):
    @sa_event.listens_for(engine.sync_engine, "connect")
    def _sqlite_speedup(dbapi_connection, _record) -> None:
        """WAL — чтение не ждёт запись, synchronous=NORMAL — запись в разы быстрее и всё ещё надёжно."""
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()

# Колонки, добавленные после первой версии бота: при запуске они сами добавятся
# в уже существующую базу. Значение — DEFAULT для старых строк.
NEW_USER_COLUMNS = {
    "was_member_before": "FALSE",
    "ref_status": None,
    "ref_reward": "0",
    "balance": "0",
    "bonus_at": None,
    "free_spin_at": None,
    "game_bet": "100",
    "bonus_total": "0",
    "bonus_balance": "0",
    "risk": "0",
    "risk_notes": None,
    "risk_at": None,
}
NEW_COLUMNS = {
    "users": (User, NEW_USER_COLUMNS),
    "withdrawals": (Withdrawal, {"fee": "0"}),
    "tasks": (Task, {"bonus_left": "0"}),
    "payments": (Payment, {"bonus": "0"}),
    "sponsors": (Sponsor, {"target": "0", "joined": "0"}),
}


async def init_db() -> None:
    def _migrate(sync_conn) -> list[str]:
        Base.metadata.create_all(sync_conn)
        added = []
        for table, (model, columns) in NEW_COLUMNS.items():
            existing = {col["name"] for col in inspect(sync_conn).get_columns(table)}
            for name, default in columns.items():
                if name in existing:
                    continue
                col_type = model.__table__.c[name].type.compile(dialect=sync_conn.dialect)
                ddl = f"ALTER TABLE {table} ADD COLUMN {name} {col_type}"
                if default is not None:
                    ddl += f" NOT NULL DEFAULT {default}"
                sync_conn.execute(text(ddl))
                added.append(f"{table}.{name}")
        return added

    # Если базу одновременно создают два запуска бота (Railway при деплое держит старый и новый),
    # второй может упасть с «already exists». Пробуем ещё раз: таблицы уже будут на месте.
    for attempt in range(1, 4):
        try:
            async with engine.begin() as conn:
                added = await conn.run_sync(_migrate)
            break
        except Exception as e:
            if attempt == 3:
                raise
            log.warning("Не получилось подготовить базу (попытка %s): %s. Пробую ещё раз...", attempt, e)
            await asyncio.sleep(3 * attempt)
    for name in added:
        log.info("В базу добавлена колонка %s", name)


# ============================================================================
# PREMIUM_EMOJI: Премиум-эмодзи: замена обычных смайлов на премиум во всех сообщениях бота.
# ============================================================================

# =====================================================================
# ПРЕМИУМ-ЭМОДЗИ
# Бот сам меняет обычные смайлы на премиум-эмодзи перед отправкой:
#   в текстах — через <tg-emoji>, на кнопках — через icon_custom_emoji_id
#   (смайл из начала текста кнопки тогда убирается, вместо него — иконка).
# Что на что менять — CUSTOM_EMOJI или админка (/emoji). Пусто — обычные смайлы.
# =====================================================================

EMOJI_MAP: dict[str, str] = {}          # обычный смайл -> ID премиум-эмодзи
_emoji_re: re.Pattern | None = None
EMOJI_RETRY_PAUSE = 600                 # если Telegram не принял эмодзи — 10 минут шлём обычные
_emoji_state: dict[str, Any] = {"error": "", "paused_until": 0.0, "alerted": False}
# Куски HTML, внутри которых смайлы не трогаем: теги, код, ссылки и уже готовые <tg-emoji>
_HTML_SKIP_RE = re.compile(
    r"(<pre[\s>][\s\S]*?</pre>|<code[\s>][\s\S]*?</code>|<a\s[\s\S]*?</a>"
    r"|<tg-emoji[\s\S]*?</tg-emoji>|<[^>]*>)",
    re.IGNORECASE,
)


def _set_emoji_map(mapping: dict[str, str]) -> None:
    global EMOJI_MAP, _emoji_re
    EMOJI_MAP = dict(mapping)
    if not EMOJI_MAP:
        _emoji_re = None
        return
    # после любого символа смайла может стоять невидимый U+FE0F — учитываем оба варианта
    variants = ["".join(re.escape(ch) + "\ufe0f?" for ch in key)
                for key in sorted(EMOJI_MAP, key=len, reverse=True)]
    _emoji_re = re.compile("|".join(variants))


async def load_emoji_map() -> None:
    """Переменная CUSTOM_EMOJI + настройки из админки (админка главнее)."""
    mapping = dict(CUSTOM_EMOJI)
    async with Session() as session:
        for row in await session.scalars(select(CustomEmoji)):
            if row.emoji_id:
                mapping[row.emoji] = row.emoji_id
            else:
                mapping.pop(row.emoji, None)
    _set_emoji_map(mapping)


async def save_emoji(pairs: dict[str, str]) -> None:
    """pairs: смайл -> ID премиум-эмодзи ('' — вернуть обычный смайл)."""
    async with Session() as session:
        for key, emoji_id in pairs.items():
            await session.merge(CustomEmoji(emoji=key, emoji_id=emoji_id))
        await session.commit()
    _emoji_state.update(error="", paused_until=0.0, alerted=False)
    await load_emoji_map()


def _emoji_tag(match: re.Match) -> str:
    found = match.group(0)
    return f'<tg-emoji emoji-id="{EMOJI_MAP[emoji_key(found)]}">{found}</tg-emoji>'


def premium_text(text_: str) -> str:
    """'Баланс: 5⭐' -> 'Баланс: 5<tg-emoji emoji-id="...">⭐</tg-emoji>' (текст в режиме HTML)."""
    if _emoji_re is None or not text_:
        return text_
    parts = _HTML_SKIP_RE.split(text_)
    for i in range(0, len(parts), 2):  # чётные куски — обычный текст, нечётные — теги и код
        parts[i] = _emoji_re.sub(_emoji_tag, parts[i])
    return "".join(parts)


def _premium_button(button: Any) -> Any:
    if not isinstance(button, (InlineKeyboardButton, KeyboardButton)) or _emoji_re is None:
        return button
    if button.icon_custom_emoji_id or getattr(button, "pay", None):
        return button
    label = button.text.lstrip()
    match = _emoji_re.match(label)
    rest = label[match.end():].strip() if match else ""
    if not rest:  # в начале нет смайла из списка или кнопка из одного смайла
        return button
    return button.model_copy(update={"text": rest, "icon_custom_emoji_id": EMOJI_MAP[emoji_key(match.group(0))]})


def premium_markup(markup: Any) -> Any:
    if isinstance(markup, InlineKeyboardMarkup):
        field, rows = "inline_keyboard", markup.inline_keyboard
    elif isinstance(markup, ReplyKeyboardMarkup):
        field, rows = "keyboard", markup.keyboard
    else:
        return markup
    new_rows = [[_premium_button(b) for b in row] for row in rows]
    changed = any(new is not old for new_row, row in zip(new_rows, rows) for new, old in zip(new_row, row))
    return markup.model_copy(update={field: new_rows}) if changed else markup


def _html_mode(bot: Bot, method: Any) -> bool:
    mode = getattr(method, "parse_mode", None)
    if isinstance(mode, Default):
        mode = bot.default[mode.name]
    return mode == ParseMode.HTML


def premium_method(bot: Bot, method: Any) -> Any:
    """Копия запроса к Telegram с премиум-эмодзи (или тот же запрос, если менять нечего)."""
    changes: dict[str, Any] = {}
    if _html_mode(bot, method):
        for field, entities_field in (("text", "entities"), ("caption", "caption_entities")):
            value = getattr(method, field, None)
            if isinstance(value, str) and not getattr(method, entities_field, None):
                new_value = premium_text(value)
                if new_value != value:
                    changes[field] = new_value
    markup = getattr(method, "reply_markup", None)
    if markup is not None:
        new_markup = premium_markup(markup)
        if new_markup is not markup:
            changes["reply_markup"] = new_markup
    return method.model_copy(update=changes) if changes else method


def _emoji_problem(bot: Bot, error: str) -> None:
    _emoji_state["error"] = error
    _emoji_state["paused_until"] = time.monotonic() + EMOJI_RETRY_PAUSE
    log.warning("Telegram не принял премиум-эмодзи (%s) — %d мин шлю обычные смайлы", error, EMOJI_RETRY_PAUSE // 60)
    if not _emoji_state["alerted"]:
        _emoji_state["alerted"] = True
        _run_in_background(notify_admins(
            bot,
            f"⚠️ Telegram не принял премиум-эмодзи: <code>{escape(error)}</code>\n\n"
            f"Бот на {EMOJI_RETRY_PAUSE // 60} минут переключился на обычные смайлы. "
            "Проверь ID в /emoji. Если у аккаунта, который создал бота, нет Telegram Premium — "
            "премиум-эмодзи работать не будут, выключи их: /emoji off",
        ))


class PremiumEmojiMiddleware(BaseRequestMiddleware):
    """Перед отправкой в Telegram меняет обычные смайлы на премиум. Не вышло — шлёт как было."""

    async def __call__(self, make_request: Any, bot: Bot, method: Any) -> Any:
        if _emoji_re is None or time.monotonic() < _emoji_state["paused_until"]:
            return await make_request(bot, method)
        patched = premium_method(bot, method)
        if patched is method:
            return await make_request(bot, method)
        try:
            return await make_request(bot, patched)
        except TelegramBadRequest as first_error:
            if "not modified" in first_error.message:
                raise
            result = await make_request(bot, method)  # то же самое, но с обычными смайлами
            _emoji_problem(bot, first_error.message)  # раз так прошло — мешали именно эмодзи
            return result


def setup_bot(bot: Bot) -> None:
    bot.session.middleware(PremiumEmojiMiddleware())


# ============================================================================
# DB_USERS: База данных: пользователи, рефералы, топы, баны, бонус дня.
# ============================================================================

# =====================================================================
# БАЗА ДАННЫХ: пользователи и рефералы
# =====================================================================

class CreditResult(Enum):
    CREDITED = "credited"          # засчитан, награда начислена
    ALREADY = "already"            # уже был засчитан раньше
    NO_REFERRER = "no_referrer"    # пришёл без реф-ссылки
    OLD_MEMBER = "old_member"      # уже был подписан до перехода по ссылке
    REFERRER_BANNED = "banned"     # пригласивший забанен
    LIMIT = "limit"                # у пригласившего слишком много рефералов за час
    READY = "ready"                # (проверка без записи) всё готово, можно засчитывать
    FRAUD = "fraud"                # друг похож на накрутку
    NOT_YET = "not_yet"            # друг ещё не выполнил нужное число заданий


def _not_revoked():
    return or_(User.ref_status.is_(None), User.ref_status != REF_REVOKED)


async def get_user(user_id: int) -> User | None:
    async with Session() as session:
        return await session.get(User, user_id)


async def register_user(tg_user: TgUser, referrer_id: int | None, was_member: bool) -> tuple[User, bool]:
    """Регистрирует пользователя. Возвращает (пользователь, новый_ли).

    Пригласивший запоминается только для НОВЫХ пользователей и только если
    он есть в базе, не забанен и это не сам пользователь.
    """
    async with Session() as session:
        user = await session.get(User, tg_user.id)
        if user is not None:
            if user.username != tg_user.username or user.first_name != tg_user.first_name:
                user.username = tg_user.username
                user.first_name = tg_user.first_name
                await session.commit()
            return user, False

        if referrer_id is not None:
            referrer = await session.get(User, referrer_id)
            if referrer is None or referrer.is_banned or referrer_id == tg_user.id:
                referrer_id = None

        user = User(
            id=tg_user.id,
            username=tg_user.username,
            first_name=tg_user.first_name,
            referrer_id=referrer_id,
            was_member_before=was_member,
        )
        session.add(user)
        try:
            await session.commit()
        except IntegrityError:
            # Двойной быстрый /start: запись уже создана параллельным запросом
            await session.rollback()
            return await session.get(User, tg_user.id), False
        return user, True


async def _task_counts(session, user_id: int) -> tuple[int, int]:
    """(сколько заданий выполнено и не списано, сколько списано за отписку)."""
    rows = await session.execute(
        select(TaskAction.status, func.count()).where(
            TaskAction.user_id == user_id, TaskAction.status.in_((A_DONE, A_CONFIRMED, A_REVOKED))
        ).group_by(TaskAction.status)
    )
    counts = {status: int(n) for status, n in rows}
    flyer_done = await session.scalar(
        select(func.count()).select_from(FlyerTaskDone).where(FlyerTaskDone.user_id == user_id)) or 0
    return counts.get(A_DONE, 0) + counts.get(A_CONFIRMED, 0) + int(flyer_done), counts.get(A_REVOKED, 0)


async def task_counts(user_id: int) -> tuple[int, int]:
    async with Session() as session:
        return await _task_counts(session, user_id)


async def referral_list(user_id: int, limit: int = 10) -> list[tuple[User, int]]:
    """Последние пришедшие по ссылке и сколько заданий каждый выполнил."""
    async with Session() as session:
        users = list(await session.scalars(
            select(User).where(User.referrer_id == user_id).order_by(User.created_at.desc()).limit(limit)))
        if not users:
            return []
        rows = await session.execute(
            select(TaskAction.user_id, func.count()).where(
                TaskAction.user_id.in_([u.id for u in users]), TaskAction.status.in_((A_DONE, A_CONFIRMED))
            ).group_by(TaskAction.user_id)
        )
        counts = {uid: int(n) for uid, n in rows}
        flyer_rows = await session.execute(
            select(FlyerTaskDone.user_id, func.count()).where(
                FlyerTaskDone.user_id.in_([u.id for u in users])).group_by(FlyerTaskDone.user_id))
        for uid, n in flyer_rows:
            counts[uid] = counts.get(uid, 0) + int(n)
        return [(u, counts.get(u.id, 0)) for u in users]


async def flyer_tasks_total() -> int:
    """Сколько звёзд выдано за задания Flyer (сотые ⭐) — для экономики."""
    async with Session() as session:
        return int(await session.scalar(select(func.coalesce(func.sum(FlyerTaskDone.reward), 0))) or 0)


async def done_task_signatures(user_id: int, prefix: str) -> set[str]:
    """Какие задания спонсоров (Flowly — prefix «flowly:») человек уже выполнил."""
    async with Session() as session:
        rows = await session.scalars(select(FlyerTaskDone.signature).where(
            FlyerTaskDone.user_id == user_id, FlyerTaskDone.signature.like(prefix + "%")))
        return set(rows)


async def record_flyer_task(user_id: int, signature: str, reward: int) -> bool:
    """Записывает выполненное задание Flyer и начисляет награду. False — за это задание уже платили."""
    async with Session() as session:
        session.add(FlyerTaskDone(user_id=user_id, signature=signature[:255], reward=reward))
        await session.execute(update(User).where(User.id == user_id).values(balance=User.balance + reward))
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            return False
        return True


async def credit_referral(user_id: int, dry_run: bool = False) -> tuple[CreditResult, int | None]:
    """Засчитывает пользователя пригласившему (только один раз). Возвращает (результат, id пригласившего).
    dry_run=True — только проверить условия, ничего не записывая."""
    async with Session() as session:
        user = await session.get(User, user_id)
        if user is None or user.referrer_id is None:
            return CreditResult.NO_REFERRER, None
        referrer_id = user.referrer_id
        if user.ref_counted:
            return CreditResult.ALREADY, referrer_id
        if user.ref_status == REF_FRAUD:
            return CreditResult.FRAUD, referrer_id
        if ONLY_NEW_SUBSCRIBERS and user.was_member_before:
            return CreditResult.OLD_MEMBER, referrer_id
        if REF_TASKS_REQUIRED > 0:
            valid, _ = await _task_counts(session, user_id)
            if valid < REF_TASKS_REQUIRED:
                return CreditResult.NOT_YET, referrer_id

        referrer = await session.get(User, referrer_id)
        if referrer is None or referrer.is_banned:
            return CreditResult.REFERRER_BANNED, referrer_id

        if MAX_REFS_PER_HOUR > 0:
            recent = await session.scalar(
                select(func.count()).select_from(User).where(
                    User.referrer_id == referrer_id,
                    User.ref_counted.is_(True),
                    User.counted_at >= utcnow() - timedelta(hours=1),
                )
            )
            if recent >= MAX_REFS_PER_HOUR:
                return CreditResult.LIMIT, referrer_id
        if dry_run:
            return CreditResult.READY, referrer_id

        # Атомарная отметка: даже при двух одновременных нажатиях награда начислится один раз
        result = await session.execute(
            update(User)
            .where(User.id == user_id, User.ref_counted.is_(False))
            .values(
                ref_counted=True,
                counted_at=utcnow(),
                ref_status=REF_HOLD if HOLD_HOURS > 0 else REF_OK,
                ref_reward=REF_REWARD,
            )
        )
        if result.rowcount != 1:
            await session.rollback()
            return CreditResult.ALREADY, referrer_id

        await session.execute(
            update(User).where(User.id == referrer_id).values(
                points=User.points + 1, balance=User.balance + REF_REWARD
            )
        )
        await session.commit()
        return CreditResult.CREDITED, referrer_id


async def referrals_in_hold(limit: int = 2000) -> list[User]:
    async with Session() as session:
        rows = await session.scalars(
            select(User).where(User.ref_status == REF_HOLD).order_by(User.counted_at).limit(limit)
        )
        return list(rows)


async def confirm_referral(user_id: int) -> None:
    async with Session() as session:
        await session.execute(
            update(User).where(User.id == user_id, User.ref_status == REF_HOLD).values(ref_status=REF_OK)
        )
        await session.commit()


async def revoke_referral(user_id: int) -> User | None:
    """Друг отписался раньше срока: забираем награду у пригласившего."""
    async with Session() as session:
        result = await session.execute(
            update(User).where(User.id == user_id, User.ref_status == REF_HOLD).values(ref_status=REF_REVOKED)
        )
        if result.rowcount != 1:
            await session.rollback()
            return None
        user = await session.get(User, user_id)
        await session.execute(
            update(User).where(User.id == user.referrer_id).values(
                points=User.points - 1, balance=User.balance - user.ref_reward
            )
        )
        await session.commit()
        return user


@dataclass
class UserStats:
    points: int
    invited_total: int
    invited_counted: int
    tasks_done: int
    rank: int | None
    invited_waiting: int = 0   # пришли по ссылке, но ещё не выполнили условия
    invited_fraud: int = 0     # отсеяны как накрутка


async def get_user_stats(user_id: int) -> UserStats | None:
    async with Session() as session:
        user = await session.get(User, user_id)
        if user is None:
            return None
        invited_total = await session.scalar(
            select(func.count()).select_from(User).where(User.referrer_id == user_id)
        )
        invited_counted = await session.scalar(
            select(func.count()).select_from(User).where(
                User.referrer_id == user_id, User.ref_counted.is_(True), _not_revoked()
            )
        )
        tasks_done = await session.scalar(
            select(func.count()).select_from(TaskAction).where(
                TaskAction.user_id == user_id, TaskAction.status.in_((A_DONE, A_CONFIRMED))
            )
        )
        tasks_done = (tasks_done or 0) + (await session.scalar(
            select(func.count()).select_from(FlyerTaskDone).where(FlyerTaskDone.user_id == user_id)) or 0)
        waiting_where = [User.referrer_id == user_id, User.ref_counted.is_(False), User.is_banned.is_(False),
                         or_(User.ref_status.is_(None), User.ref_status != REF_FRAUD)]
        if ONLY_NEW_SUBSCRIBERS:
            waiting_where.append(User.was_member_before.is_(False))
        invited_waiting = await session.scalar(select(func.count()).select_from(User).where(*waiting_where))
        rank = None
        if user.points > 0 and not user.is_banned:
            higher = await session.scalar(
                select(func.count()).select_from(User).where(User.points > user.points, User.is_banned.is_(False))
            )
            rank = higher + 1
        invited_fraud = await session.scalar(select(func.count()).select_from(User).where(
            User.referrer_id == user_id, User.ref_status == REF_FRAUD))
        return UserStats(user.points, invited_total, invited_counted, tasks_done, rank, invited_waiting,
                         int(invited_fraud or 0))


def _not_admin():
    return User.id.not_in(list(ADMIN_IDS))


async def get_top(limit: int = 10) -> list[User]:
    """Топ по засчитанным друзьям."""
    async with Session() as session:
        rows = await session.scalars(
            select(User)
            .where(User.points > 0, User.is_banned.is_(False), _not_admin())
            .order_by(User.points.desc(), User.created_at.asc())
            .limit(limit)
        )
        return list(rows)


async def get_top_balance(limit: int = 10) -> list[User]:
    async with Session() as session:
        rows = await session.scalars(
            select(User)
            .where(User.balance > 0, User.is_banned.is_(False), _not_admin())
            .order_by(User.balance.desc(), User.created_at.asc())
            .limit(limit)
        )
        return list(rows)


def _earnings():
    """Заработок = награды за задания + награды за друзей + бонусы дня (игры не считаем)."""
    parts = union_all(
        select(TaskAction.user_id.label("uid"), TaskAction.reward.label("amount"))
        .where(TaskAction.status.in_((A_DONE, A_CONFIRMED))),
        select(User.referrer_id.label("uid"), User.ref_reward.label("amount"))
        .where(User.referrer_id.is_not(None), User.ref_counted.is_(True), _not_revoked()),
        select(User.id.label("uid"), User.bonus_total.label("amount")).where(User.bonus_total > 0),
        select(FlyerTaskDone.user_id.label("uid"), FlyerTaskDone.reward.label("amount")),
    ).subquery()
    return parts, func.sum(parts.c.amount).label("total")


async def get_top_earnings(limit: int = 10) -> list[tuple[User, int]]:
    parts, total = _earnings()
    async with Session() as session:
        rows = (await session.execute(
            select(parts.c.uid, total).group_by(parts.c.uid).having(total > 0).order_by(total.desc()).limit(limit * 3)
        )).all()
        if not rows:
            return []
        users = {u.id: u for u in await session.scalars(
            select(User).where(User.id.in_([uid for uid, _ in rows]), User.is_banned.is_(False), _not_admin()))}
    return [(users[uid], int(amount)) for uid, amount in rows if uid in users][:limit]


async def get_earned(user_id: int) -> int:
    parts, total = _earnings()
    async with Session() as session:
        return int(await session.scalar(select(total).where(parts.c.uid == user_id)) or 0)


async def top_place(kind: str, user_id: int) -> tuple[int, int]:
    """(место человека в топе, его значение). kind: bal — баланс, ref — друзья, earn — заработок."""
    async with Session() as session:
        if kind == "earn":
            parts, total = _earnings()
            totals = select(parts.c.uid.label("uid"), total).group_by(parts.c.uid).subquery()
            mine = int(await session.scalar(select(totals.c.total).where(totals.c.uid == user_id)) or 0)
            above = await session.scalar(
                select(func.count()).select_from(totals).join(User, User.id == totals.c.uid)
                .where(totals.c.total > mine, User.is_banned.is_(False), _not_admin()))
        else:
            column = User.balance if kind == "bal" else User.points
            mine = int(await session.scalar(select(column).where(User.id == user_id)) or 0)
            above = await session.scalar(select(func.count()).select_from(User).where(
                column > mine, User.is_banned.is_(False), _not_admin()))
        return int(above or 0) + 1, mine


async def counted_friends(user_id: int) -> int:
    async with Session() as session:
        return int(await session.scalar(select(func.count()).select_from(User).where(
            User.referrer_id == user_id, User.ref_counted.is_(True), _not_revoked())) or 0)


async def invited_friends(user_id: int) -> int:
    """Друзья для вывода: все пришедшие по ссылке, кроме забаненных и накрутки."""
    async with Session() as session:
        return int(await session.scalar(select(func.count()).select_from(User).where(
            User.referrer_id == user_id, User.is_banned.is_(False),
            or_(User.ref_status.is_(None), User.ref_status != REF_FRAUD))) or 0)


async def withdraw_refs_missing(user_id: int) -> tuple[int, int]:
    """(сколько друзей засчитано для вывода, сколько ещё нужно пригласить)."""
    if WITHDRAW_MIN_REFS <= 0:
        return 0, 0
    have = await invited_friends(user_id)
    return have, max(0, WITHDRAW_MIN_REFS - have)


async def get_active_user_ids() -> list[int]:
    async with Session() as session:
        return list(await session.scalars(select(User.id).where(User.is_banned.is_(False))))


async def get_all_users() -> list[User]:
    async with Session() as session:
        return list(await session.scalars(select(User).order_by(User.created_at.asc())))


_banned_ids: set[int] | None = None   # забаненные — в памяти, чтобы не ходить в базу на каждое нажатие


async def is_banned(user_id: int) -> bool:
    global _banned_ids
    if _banned_ids is None:
        async with Session() as session:
            _banned_ids = set(await session.scalars(select(User.id).where(User.is_banned.is_(True))))
    return user_id in _banned_ids


async def set_ban(user_id: int, banned: bool) -> bool:
    async with Session() as session:
        result = await session.execute(update(User).where(User.id == user_id).values(is_banned=banned))
        await session.commit()
    if _banned_ids is not None and result.rowcount == 1:
        if banned:
            _banned_ids.add(user_id)
        else:
            _banned_ids.discard(user_id)
    return result.rowcount == 1


async def add_balance(user_id: int, cents: int) -> bool:
    async with Session() as session:
        result = await session.execute(
            update(User).where(User.id == user_id).values(balance=User.balance + cents)
        )
        await session.commit()
        return result.rowcount == 1


async def claim_bonus(user_id: int) -> bool:
    """Атомарно начисляет бонус, если с прошлого прошло 24 часа."""
    async with Session() as session:
        now = utcnow()
        result = await session.execute(
            update(User)
            .where(User.id == user_id, or_(User.bonus_at.is_(None), User.bonus_at <= now - timedelta(hours=24)))
            .values(bonus_at=now, balance=User.balance + BONUS_REWARD, bonus_total=User.bonus_total + BONUS_REWARD)
        )
        await session.commit()
        return result.rowcount == 1


# ============================================================================
# DB_WALLET: База данных: кошелёк, пополнения через Stars, заявки на вывод.
# ============================================================================

# =====================================================================
# БАЗА ДАННЫХ: кошелёк, пополнения, выводы
# =====================================================================

@dataclass
class Wallet:
    balance: int          # всё, что на балансе
    hold: int             # награды, которые ещё могут списать (исполнитель/друг может отписаться)
    pending: int          # ждут выплаты
    withdrawn: int        # уже выплачено
    bonus: int = 0        # бонусные звёзды от пополнений — только на задания

    @property
    def available(self) -> int:
        return self.balance - self.hold


async def _hold_amount(session, user_id: int) -> int:
    tasks_hold = await session.scalar(
        select(func.coalesce(func.sum(TaskAction.reward), 0)).where(
            TaskAction.user_id == user_id, TaskAction.status == A_DONE
        )
    )
    refs_hold = await session.scalar(
        select(func.coalesce(func.sum(User.ref_reward), 0)).where(
            User.referrer_id == user_id, User.ref_status == REF_HOLD
        )
    )
    return int(tasks_hold or 0) + int(refs_hold or 0)


async def get_wallet(user_id: int) -> Wallet:
    async with Session() as session:
        user = await session.get(User, user_id)
        balance = user.balance if user else 0
        hold = min(max(balance, 0), await _hold_amount(session, user_id))

        async def wsum(status: str) -> int:
            value = await session.scalar(
                select(func.coalesce(func.sum(Withdrawal.amount), 0)).where(
                    Withdrawal.user_id == user_id, Withdrawal.status == status
                )
            )
            return int(value or 0)

        return Wallet(balance, hold, await wsum(W_PENDING), await wsum(W_PAID), user.bonus_balance if user else 0)


async def credit_payment(user_id: int, stars: int, charge_id: str) -> bool:
    """Зачисляет пополнение. Один и тот же платёж дважды не зачислится."""
    async with Session() as session:
        bonus = topup_bonus(stars)
        session.add(Payment(user_id=user_id, amount=stars, charge_id=charge_id, bonus=bonus))
        try:
            await session.flush()
        except IntegrityError:
            await session.rollback()
            return False
        await session.execute(update(User).where(User.id == user_id).values(
            balance=User.balance + stars * 100, bonus_balance=User.bonus_balance + bonus))
        await session.commit()
        return True


async def refund_payment_in_db(charge_id: str) -> Payment | None:
    async with Session() as session:
        result = await session.execute(
            update(Payment).where(Payment.charge_id == charge_id, Payment.refunded.is_(False)).values(refunded=True)
        )
        if result.rowcount != 1:
            await session.rollback()
            return None
        payment = await session.scalar(select(Payment).where(Payment.charge_id == charge_id))
        # забираем бонус этого платежа; если бонусные уже потрачены — недостающее списываем с баланса
        user = await session.get(User, payment.user_id)
        from_bonus = min(max(user.bonus_balance if user else 0, 0), payment.bonus)
        await session.execute(
            update(User).where(User.id == payment.user_id).values(
                balance=User.balance - payment.amount * 100 - (payment.bonus - from_bonus),
                bonus_balance=User.bonus_balance - from_bonus)
        )
        await session.commit()
        return payment


async def get_payment(charge_id: str) -> Payment | None:
    async with Session() as session:
        return await session.scalar(select(Payment).where(Payment.charge_id == charge_id))


def withdraw_fee(amount: int) -> int:
    """Комиссия за вывод в сотых ⭐ (округляем вверх до сотой)."""
    return (amount * WITHDRAW_FEE_PERCENT + 99) // 100


async def create_withdrawal(user_id: int, amount: int) -> tuple[Withdrawal | None, str]:
    """Создаёт заявку и сразу списывает сумму + комиссию с баланса. Возвращает (заявка, причина отказа)."""
    async with Session() as session:
        pending = await session.scalar(
            select(func.count()).select_from(Withdrawal).where(
                Withdrawal.user_id == user_id, Withdrawal.status == W_PENDING
            )
        )
        if pending:
            return None, "pending"
        fee = withdraw_fee(amount)
        need = amount + fee + await _hold_amount(session, user_id)
        result = await session.execute(
            update(User).where(User.id == user_id, User.balance >= need).values(balance=User.balance - amount - fee)
        )
        if result.rowcount != 1:
            await session.rollback()
            return None, "no_money"
        withdrawal = Withdrawal(user_id=user_id, amount=amount, fee=fee, status=W_PENDING)
        session.add(withdrawal)
        await session.commit()
        return withdrawal, ""


async def process_withdrawal(withdrawal_id: int, approve: bool) -> Withdrawal | None:
    """Админ подтвердил выплату или отклонил заявку (тогда звёзды возвращаются на баланс)."""
    async with Session() as session:
        result = await session.execute(
            update(Withdrawal)
            .where(Withdrawal.id == withdrawal_id, Withdrawal.status == W_PENDING)
            .values(status=W_PAID if approve else W_REJECTED, processed_at=utcnow())
        )
        if result.rowcount != 1:
            await session.rollback()
            return None
        withdrawal = await session.get(Withdrawal, withdrawal_id)
        if not approve:
            await session.execute(
                update(User).where(User.id == withdrawal.user_id)
                .values(balance=User.balance + withdrawal.amount + withdrawal.fee)
            )
        await session.commit()
        return withdrawal


async def pending_withdrawals(limit: int = 10) -> list[Withdrawal]:
    async with Session() as session:
        rows = await session.scalars(
            select(Withdrawal).where(Withdrawal.status == W_PENDING).order_by(Withdrawal.id).limit(limit)
        )
        return list(rows)


# ============================================================================
# DB_GAMES: База данных: ставки в играх, экономика бота и общая статистика.
# ============================================================================

# =====================================================================
# БАЗА ДАННЫХ: игры и общая информация
# =====================================================================

def clamp_bet(bet: int | None) -> int:
    return min(max(bet or 100, GAME_MIN_BET), GAME_MAX_BET)


async def set_game_bet(user_id: int, bet: int) -> None:
    async with Session() as session:
        await session.execute(update(User).where(User.id == user_id).values(game_bet=bet))
        await session.commit()


async def place_bet(user_id: int, bet: int) -> bool:
    """Списывает ставку, если хватает доступных звёзд (те, что на проверке, ставить нельзя)."""
    async with Session() as session:
        need = bet + await _hold_amount(session, user_id)
        result = await session.execute(
            update(User).where(User.id == user_id, User.balance >= need).values(balance=User.balance - bet)
        )
        if result.rowcount != 1:
            await session.rollback()
            return False
        await session.commit()
        return True


async def finish_round(user_id: int, game: str, bet: int, value: int, payout: int) -> None:
    """Записывает игру и сразу начисляет выигрыш."""
    async with Session() as session:
        session.add(GameRound(user_id=user_id, game=game, bet=bet, value=value, payout=payout))
        if payout:
            await session.execute(update(User).where(User.id == user_id).values(balance=User.balance + payout))
        await session.commit()


async def claim_free_spin(user_id: int) -> bool:
    """Атомарно отмечает бесплатный спин, если с прошлого прошло 24 часа."""
    async with Session() as session:
        now = utcnow()
        result = await session.execute(
            update(User).where(User.id == user_id, or_(User.free_spin_at.is_(None),
                                                         User.free_spin_at <= now - timedelta(hours=24)))
            .values(free_spin_at=now)
        )
        await session.commit()
        return result.rowcount == 1


async def free_spin_left(user_id: int) -> timedelta | None:
    """Сколько ждать до следующего бесплатного спина (None — можно крутить сейчас)."""
    async with Session() as session:
        last = await session.scalar(select(User.free_spin_at).where(User.id == user_id))
    if last is None or last <= utcnow() - timedelta(hours=24):
        return None
    return last + timedelta(hours=24) - utcnow()


async def get_bot_info() -> tuple[datetime | None, int, int]:
    """(дата старта, всего пользователей, всего выплачено в сотых ⭐)."""
    async with Session() as session:
        first = await session.scalar(select(func.min(User.created_at)))
        users = await session.scalar(select(func.count()).select_from(User))
        paid = await session.scalar(
            select(func.coalesce(func.sum(Withdrawal.amount), 0)).where(Withdrawal.status == W_PAID)
        )
    return BOT_START_DATE or first, int(users or 0), int(paid or 0)


@dataclass
class Economy:
    """Все суммы — в сотых ⭐."""
    topups: int          # пользователи купили звёзд (реальные Stars пришли боту)
    paid: int            # выплачено пользователям
    balances: int        # лежит на балансах (бот должен)
    pending: int         # заявки на вывод в обработке (бот должен)
    task_budgets: int    # оплачено заказчиками, но ещё не выполнено (бот должен исполнителям или вернёт)
    task_margin: int     # бот заработал на заданиях: цена − награда исполнителю
    games: int           # бот заработал на играх: ставки − выигрыши
    fees: int            # комиссия за вывод
    ref_rewards: int     # потрачено на награды за друзей
    bonuses: int         # потрачено на бонусы дня
    topup_bonus_spent: int = 0   # бонусные звёзды от пополнений, которые ушли в задания
    topup_bonus_given: int = 0   # всего выдано бонусных звёзд (справочно)

    @property
    def reserve(self) -> int:
        return self.topups - self.paid

    @property
    def debt(self) -> int:
        return self.balances + self.pending + self.task_budgets

    @property
    def profit(self) -> int:
        return self.reserve - self.debt

    @property
    def other(self) -> int:
        """Ручные начисления (/addbalance) и прочее — то, что не попало в строки выше."""
        return self.profit - (self.task_margin + self.games + self.fees - self.ref_rewards - self.bonuses
                              - self.topup_bonus_spent)


async def get_economy() -> Economy:
    async with Session() as session:
        async def total(column, *where) -> int:
            return int(await session.scalar(select(func.coalesce(func.sum(column), 0)).where(*where)) or 0)

        task_margin = int(await session.scalar(
            select(func.coalesce(func.sum(Task.price - TaskAction.reward), 0))
            .select_from(TaskAction).join(Task, Task.id == TaskAction.task_id)
            .where(TaskAction.status.in_((A_DONE, A_CONFIRMED)))
        ) or 0)
        return Economy(
            topups=await total(Payment.amount, Payment.refunded.is_(False)) * 100,
            paid=await total(Withdrawal.amount, Withdrawal.status == W_PAID),
            balances=await total(User.balance, User.balance > 0),
            pending=await total(Withdrawal.amount, Withdrawal.status == W_PENDING),
            task_budgets=await total((Task.quantity - Task.done_count) * Task.price,
                                     Task.status.in_((T_MODERATION, T_ACTIVE, T_PAUSED))),
            task_margin=task_margin,
            games=await total(GameRound.bet - GameRound.payout, GameRound.id.is_not(None)),
            fees=await total(Withdrawal.fee, Withdrawal.status.in_((W_PENDING, W_PAID))),
            ref_rewards=await total(User.ref_reward, User.ref_counted.is_(True), _not_revoked()),
            bonuses=await total(User.bonus_total, User.bonus_total > 0),
            topup_bonus_spent=await total(Task.bonus_left, Task.bonus_left > 0),
            topup_bonus_given=await total(Payment.bonus, Payment.refunded.is_(False)),
        )


def ref_margin() -> int:
    """Сколько бот минимум зарабатывает на заданиях одного друга (до награды за него)."""
    return REF_TASKS_REQUIRED * min(SUB_TASK_PRICE - SUB_TASK_REWARD, BOT_TASK_PRICE - BOT_TASK_REWARD)


@dataclass
class GlobalStats:
    users_total: int
    users_today: int
    referrals_counted: int
    referrals_pending: int
    banned: int
    balances: int
    pending_withdrawals: int
    paid_withdrawals: int
    topups: int
    active_tasks: int
    moderation_tasks: int
    games_rounds: int = 0
    games_bets: int = 0
    games_payouts: int = 0
    referrals_fraud: int = 0


async def get_global_stats() -> GlobalStats:
    async with Session() as session:
        async def count(model, *where) -> int:
            return int(await session.scalar(select(func.count()).select_from(model).where(*where)) or 0)

        async def total(column, *where) -> int:
            return int(await session.scalar(select(func.coalesce(func.sum(column), 0)).where(*where)) or 0)

        pending_where = [User.referrer_id.is_not(None), User.ref_counted.is_(False),
                         or_(User.ref_status.is_(None), User.ref_status != REF_FRAUD)]
        if ONLY_NEW_SUBSCRIBERS:
            pending_where.append(User.was_member_before.is_(False))

        return GlobalStats(
            users_total=await count(User, User.id.is_not(None)),
            users_today=await count(User, User.created_at >= utcnow() - timedelta(days=1)),
            referrals_counted=await count(User, User.ref_counted.is_(True), _not_revoked()),
            referrals_pending=await count(User, *pending_where),
            banned=await count(User, User.is_banned.is_(True)),
            balances=await total(User.balance, User.balance > 0),
            pending_withdrawals=await total(Withdrawal.amount, Withdrawal.status == W_PENDING),
            paid_withdrawals=await total(Withdrawal.amount, Withdrawal.status == W_PAID),
            topups=await total(Payment.amount, Payment.refunded.is_(False)),
            active_tasks=await count(Task, Task.status == T_ACTIVE),
            moderation_tasks=await count(Task, Task.status == T_MODERATION),
            games_rounds=await count(GameRound, GameRound.id.is_not(None)),
            games_bets=await total(GameRound.bet, GameRound.id.is_not(None)),
            games_payouts=await total(GameRound.payout, GameRound.id.is_not(None)),
            referrals_fraud=await count(User, User.ref_status == REF_FRAUD),
        )


# ============================================================================
# DB_TASKS: База данных: задания (подписка на канал / запуск бота) и каналы спонсоров.
# ============================================================================

# =====================================================================
# БАЗА ДАННЫХ: задания
# =====================================================================

class DoneResult(Enum):
    OK = "ok"
    ALREADY = "already"   # уже выполнял или пропустил
    CLOSED = "closed"     # задание закончилось или остановлено


async def create_task(owner_id: int, kind: str, chat_id: int | None, target: str, title: str, url: str,
                      quantity: int, price: int, reward: int, auto_approve: bool) -> Task | None:
    """Списывает стоимость с баланса заказчика и создаёт задание. None — не хватило звёзд."""
    async with Session() as session:
        cost = quantity * price
        owner = await session.get(User, owner_id)
        from_bonus = min(max(owner.bonus_balance if owner else 0, 0), cost)  # сначала тратим бонусные
        rest = cost - from_bonus
        need = rest + await _hold_amount(session, owner_id)
        where = [User.id == owner_id, User.balance >= need]
        if from_bonus:
            where.append(User.bonus_balance >= from_bonus)
        result = await session.execute(
            update(User).where(*where).values(balance=User.balance - rest, bonus_balance=User.bonus_balance - from_bonus)
        )
        if result.rowcount != 1:
            await session.rollback()
            return None
        task = Task(
            owner_id=owner_id, kind=kind, chat_id=chat_id, target=target, title=title[:128], url=url,
            quantity=quantity, done_count=0, price=price, reward=reward, bonus_left=from_bonus,
            status=T_ACTIVE if auto_approve else T_MODERATION,
        )
        session.add(task)
        await session.commit()
        return task


async def get_task(task_id: int) -> Task | None:
    async with Session() as session:
        return await session.get(Task, task_id)


async def list_user_tasks(owner_id: int, limit: int = 10) -> list[Task]:
    async with Session() as session:
        rows = await session.scalars(
            select(Task).where(Task.owner_id == owner_id).order_by(Task.id.desc()).limit(limit)
        )
        return list(rows)


async def tasks_on_moderation(limit: int = 10) -> list[Task]:
    async with Session() as session:
        rows = await session.scalars(select(Task).where(Task.status == T_MODERATION).order_by(Task.id).limit(limit))
        return list(rows)


async def change_task_status(task_id: int, new_status: str, allowed_from: tuple[str, ...],
                             owner_id: int | None = None) -> bool:
    async with Session() as session:
        query = update(Task).where(Task.id == task_id, Task.status.in_(allowed_from))
        if owner_id is not None:
            query = query.where(Task.owner_id == owner_id)
        result = await session.execute(query.values(status=new_status))
        await session.commit()
        return result.rowcount == 1


async def _refund_to_owner(session, task: Task, amount: int) -> None:
    """Возврат заказчику: что было оплачено бонусными звёздами, возвращается бонусными (их нельзя вывести)."""
    to_bonus = min(amount, max(task.bonus_left, 0))
    if to_bonus:
        await session.execute(update(Task).where(Task.id == task.id).values(bonus_left=Task.bonus_left - to_bonus))
    await session.execute(update(User).where(User.id == task.owner_id).values(
        balance=User.balance + amount - to_bonus, bonus_balance=User.bonus_balance + to_bonus))


async def stop_task_with_refund(task_id: int, reject: bool, owner_id: int | None = None) -> tuple[Task, int] | None:
    """Отмена заказчиком или отклонение модератором. Возвращает (задание, сколько вернули)."""
    async with Session() as session:
        new_status = T_REJECTED if reject else T_CANCELLED
        allowed = (T_MODERATION,) if reject else (T_MODERATION, T_ACTIVE, T_PAUSED)
        query = update(Task).where(Task.id == task_id, Task.status.in_(allowed))
        if owner_id is not None:
            query = query.where(Task.owner_id == owner_id)
        result = await session.execute(query.values(status=new_status))
        if result.rowcount != 1:
            await session.rollback()
            return None
        task = await session.get(Task, task_id)
        refund = max(0, task.quantity - task.done_count) * task.price
        await _refund_to_owner(session, task, refund)
        await session.commit()
        return task, refund


def _available_tasks_query(user_id: int):
    acted = select(TaskAction.task_id).where(TaskAction.user_id == user_id)
    return select(Task).where(
        Task.status == T_ACTIVE,
        Task.done_count < Task.quantity,
        Task.owner_id != user_id,
        Task.id.not_in(acted),
    )


async def next_task_for(user_id: int) -> Task | None:
    async with Session() as session:
        return await session.scalar(_available_tasks_query(user_id).order_by(Task.id).limit(1))


async def find_bot_task(bot_username: str, user_id: int) -> Task | None:
    async with Session() as session:
        return await session.scalar(
            _available_tasks_query(user_id)
            .where(Task.kind == "bot", Task.target == bot_username.lower())
            .order_by(Task.id)
            .limit(1)
        )


async def skip_task(task_id: int, user_id: int) -> None:
    async with Session() as session:
        session.add(TaskAction(task_id=task_id, user_id=user_id, status=A_SKIPPED, reward=0))
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()


async def complete_task(task_id: int, user_id: int) -> tuple[DoneResult, Task | None, bool]:
    """Засчитывает выполнение. Возвращает (результат, задание, задание_закончилось)."""
    async with Session() as session:
        task = await session.get(Task, task_id)
        if task is None or task.owner_id == user_id:
            return DoneResult.CLOSED, task, False
        in_hold = task.kind == "channel" and HOLD_HOURS > 0
        session.add(TaskAction(task_id=task_id, user_id=user_id,
                               status=A_DONE if in_hold else A_CONFIRMED, reward=task.reward))
        try:
            await session.flush()
        except IntegrityError:
            await session.rollback()
            return DoneResult.ALREADY, task, False

        result = await session.execute(
            update(Task)
            .where(Task.id == task_id, Task.status == T_ACTIVE, Task.done_count < Task.quantity)
            .values(done_count=Task.done_count + 1)
        )
        if result.rowcount != 1:
            await session.rollback()
            return DoneResult.CLOSED, task, False

        await session.execute(update(User).where(User.id == user_id).values(balance=User.balance + task.reward))
        finished = await session.execute(
            update(Task)
            .where(Task.id == task_id, Task.status == T_ACTIVE, Task.done_count >= Task.quantity)
            .values(status=T_COMPLETED)
        )
        await session.commit()
        return DoneResult.OK, task, finished.rowcount == 1


@dataclass
class HeldAction:
    id: int
    user_id: int
    reward: int
    created_at: datetime
    chat_id: int
    title: str


async def actions_in_hold(limit: int = 2000) -> list[HeldAction]:
    async with Session() as session:
        rows = await session.execute(
            select(TaskAction.id, TaskAction.user_id, TaskAction.reward, TaskAction.created_at, Task.chat_id, Task.title)
            .join(Task, Task.id == TaskAction.task_id)
            .where(TaskAction.status == A_DONE, Task.kind == "channel")
            .order_by(TaskAction.id)
            .limit(limit)
        )
        return [HeldAction(*row) for row in rows]


async def confirm_action(action_id: int) -> None:
    async with Session() as session:
        await session.execute(
            update(TaskAction).where(TaskAction.id == action_id, TaskAction.status == A_DONE).values(status=A_CONFIRMED)
        )
        await session.commit()


async def revoke_action(action_id: int) -> TaskAction | None:
    """Исполнитель отписался раньше срока: списываем награду, заказчику возвращаем место."""
    async with Session() as session:
        result = await session.execute(
            update(TaskAction).where(TaskAction.id == action_id, TaskAction.status == A_DONE).values(status=A_REVOKED)
        )
        if result.rowcount != 1:
            await session.rollback()
            return None
        action = await session.get(TaskAction, action_id)
        task = await session.get(Task, action.task_id)
        await session.execute(update(User).where(User.id == action.user_id).values(balance=User.balance - action.reward))
        if task.status in (T_CANCELLED, T_REJECTED):
            # задание уже отменено — возвращаем заказчику стоимость этого места
            await _refund_to_owner(session, task, task.price)
        else:
            await session.execute(update(Task).where(Task.id == task.id).values(done_count=Task.done_count - 1))
            await session.execute(
                update(Task).where(Task.id == task.id, Task.status == T_COMPLETED).values(status=T_ACTIVE)
            )
        await session.commit()
        return action


# =====================================================================
# БАЗА ДАННЫХ: каналы ОП и общая статистика
# =====================================================================

async def list_sponsors() -> list[Sponsor]:
    async with Session() as session:
        return list(await session.scalars(select(Sponsor).order_by(Sponsor.id)))


async def add_sponsor(chat_id: int, title: str, url: str, target: int = 0) -> bool:
    async with Session() as session:
        session.add(Sponsor(chat_id=chat_id, title=title[:128], url=url, target=max(0, target)))
        try:
            await session.commit()
            return True
        except IntegrityError:
            await session.rollback()
            return False


async def delete_sponsor(chat_id: int) -> bool:
    async with Session() as session:
        sponsor = await session.scalar(select(Sponsor).where(Sponsor.chat_id == chat_id))
        if sponsor is None:
            return False
        await session.execute(delete(SponsorJoin).where(SponsorJoin.sponsor_id == sponsor.id))
        result = await session.execute(delete(Sponsor).where(Sponsor.id == sponsor.id))
        await session.commit()
        return result.rowcount > 0


async def set_sponsor_target(chat_id: int, target: int) -> Sponsor | None:
    """Меняет лимит подписчиков у канала ОП (0 — без лимита). Счётчик не сбрасывается."""
    async with Session() as session:
        sponsor = await session.scalar(select(Sponsor).where(Sponsor.chat_id == chat_id))
        if sponsor is None:
            return None
        sponsor.target = max(0, target)
        await session.commit()
        return sponsor


async def track_sponsor_joins(user_id: int, results: list[tuple[int, bool]]) -> list[Sponsor]:
    """Считает подписчиков каналов ОП с лимитом. results — (id канала в базе, подписан ли сейчас).

    Подписчик засчитывается каналу один раз и только если бот сначала показал ему этот канал
    (то есть человек подписался через бота, а не был подписан раньше).
    Возвращает каналы, которые набрали лимит и были убраны из ОП.
    """
    finished: list[Sponsor] = []
    if not results:
        return finished
    for sponsor_id, subscribed in results:
        if subscribed:
            continue
        async with Session() as session:   # запоминаем: бот показал человеку этот канал
            exists = await session.scalar(select(SponsorJoin.id).where(
                SponsorJoin.sponsor_id == sponsor_id, SponsorJoin.user_id == user_id))
            if exists is None:
                session.add(SponsorJoin(sponsor_id=sponsor_id, user_id=user_id, status="seen"))
                try:
                    await session.commit()
                except IntegrityError:
                    await session.rollback()
    async with Session() as session:
        for sponsor_id, subscribed in results:
            if not subscribed:
                continue
            marked = await session.execute(
                update(SponsorJoin)
                .where(SponsorJoin.sponsor_id == sponsor_id, SponsorJoin.user_id == user_id,
                       SponsorJoin.status == "seen")
                .values(status="joined")
            )
            if marked.rowcount != 1:
                continue
            await session.execute(update(Sponsor).where(Sponsor.id == sponsor_id).values(joined=Sponsor.joined + 1))
            sponsor = await session.get(Sponsor, sponsor_id, populate_existing=True)
            if sponsor is not None and 0 < sponsor.target <= sponsor.joined:
                await session.execute(delete(SponsorJoin).where(SponsorJoin.sponsor_id == sponsor_id))
                removed = await session.execute(delete(Sponsor).where(Sponsor.id == sponsor_id))
                if removed.rowcount == 1:
                    finished.append(sponsor)
        await session.commit()
    return finished


# ============================================================================
# SUBSCRIPTION: Обязательная подписка: проверка подписки на основной канал и каналы спонсоров.
# ============================================================================

# =====================================================================
# ОБЯЗАТЕЛЬНАЯ ПОДПИСКА (основной канал + каналы спонсоров)
# =====================================================================

@dataclass
class Channel:
    chat_id: int | str
    title: str
    url: str
    sponsor_id: int | None = None   # id в таблице sponsors (у основного канала — None)
    target: int = 0                 # лимит подписчиков (0 — без лимита)


MAIN_CHANNEL = Channel(CHANNEL_ID, "Наш канал", CHANNEL_URL)
_main_chat_numeric_id: int | None = CHANNEL_ID if isinstance(CHANNEL_ID, int) else None
_channels_cache: tuple[float, list[Channel]] = (0.0, [])
_access_cache: dict[int, float] = {}       # user_id -> до какого времени подписка считается проверенной
_channel_alerts: dict[str, float] = {}     # чтобы не спамить админу о проблемном канале
SUBSCRIBED_STATUSES = {ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR}


async def required_channels() -> list[Channel]:
    global _channels_cache
    cached_at, channels = _channels_cache
    if time.monotonic() - cached_at < 60 and channels:
        return channels
    channels = [MAIN_CHANNEL]
    for sponsor in await list_sponsors():
        if sponsor.chat_id != _main_chat_numeric_id:
            channels.append(Channel(sponsor.chat_id, sponsor.title, sponsor.url, sponsor.id, sponsor.target or 0))
    _channels_cache = (time.monotonic(), channels)
    return channels


def invalidate_channels() -> None:
    global _channels_cache
    _channels_cache = (0.0, [])
    _access_cache.clear()


async def member_status(bot: Bot, chat_id: int | str, user_id: int) -> bool | None:
    """True — подписан, False — нет, None — проверить не удалось (бот не админ / канал не найден)."""
    try:
        member = await bot.get_chat_member(chat_id=chat_id, user_id=user_id)
    except TelegramAPIError as e:
        log.warning("Не удалось проверить подписку %s в %s: %s", user_id, chat_id, e)
        return None
    if member.status in SUBSCRIBED_STATUSES:
        return True
    if member.status == ChatMemberStatus.RESTRICTED:
        return bool(getattr(member, "is_member", False))
    return False


async def _alert_channel_problem(bot: Bot, channel: Channel) -> None:
    key = str(channel.chat_id)
    now = time.monotonic()
    if now - _channel_alerts.get(key, -3600.0) < 3600:
        return
    _channel_alerts[key] = now
    for admin_id in ADMIN_IDS:
        await safe_send(
            bot, admin_id,
            f"⚠️ Не могу проверить подписку на «{escape(channel.title)}» (<code>{channel.chat_id}</code>). "
            f"Скорее всего, бот не админ в этом канале. Пока проверка этого канала пропускается.",
        )


async def check_access(bot: Bot, user_id: int, use_cache: bool = True) -> tuple[list[Channel], bool]:
    """Возвращает (каналы, на которые не подписан; удалось ли проверить основной канал).

    Канал спонсора, который бот не может проверить (бот не админ), пропускается,
    чтобы из-за одной ошибки не заблокировать всех пользователей. Админу приходит предупреждение.
    """
    if use_cache and _access_cache.get(user_id, 0) > time.monotonic():
        return [], True
    missing: list[Channel] = []
    main_ok = True
    channels = await required_channels()
    # все каналы проверяем одновременно, а не по очереди
    statuses = await asyncio.gather(*(member_status(bot, ch.chat_id, user_id) for ch in channels))
    limited: list[tuple[int, bool]] = []   # каналы с лимитом подписчиков: (id, подписан ли)
    for channel, status in zip(channels, statuses):
        if status is None:
            if channel is MAIN_CHANNEL:
                main_ok = False
            await _alert_channel_problem(bot, channel)
            continue
        if channel.sponsor_id is not None and channel.target > 0:
            limited.append((channel.sponsor_id, status))
        if not status:
            missing.append(channel)
    if limited:
        await _count_joins(bot, user_id, limited)
    if not missing and main_ok:
        _access_cache[user_id] = time.monotonic() + 300
    return missing, main_ok


async def _count_joins(bot: Bot, user_id: int, limited: list[tuple[int, bool]]) -> None:
    """Считает подписчиков каналов с лимитом и убирает канал из ОП, когда лимит набран."""
    try:
        finished = await track_sponsor_joins(user_id, limited)
    except Exception as e:  # счётчик не должен ломать проверку подписки
        log.warning("Не удалось посчитать подписчиков ОП: %s", e)
        return
    if not finished:
        return
    invalidate_channels()
    for sponsor in finished:
        log.info("Канал ОП %s набрал %s подписчиков и убран из ОП", sponsor.chat_id, sponsor.joined)
        await notify_admins(
            bot,
            f"✅ Канал «{escape(sponsor.title)}» (<code>{sponsor.chat_id}</code>) набрал "
            f"<b>{sponsor.joined}/{sponsor.target}</b> подписчиков через бота и убран из обязательной подписки.",
        )


async def bot_is_admin(bot: Bot, chat_id: int | str) -> bool | None:
    """True/False — админ ли бот в канале; None — Telegram сейчас не ответил (сбой сети)."""
    try:
        me = await bot.me()
        member = await bot.get_chat_member(chat_id, me.id)
    except (TelegramBadRequest, TelegramForbiddenError):
        return False
    except TelegramAPIError:
        return None
    return member.status == ChatMemberStatus.ADMINISTRATOR


async def check_channel_access(bot: Bot) -> None:
    """При запуске пишет в лог, видит ли бот основной канал и админ ли он там."""
    global _main_chat_numeric_id
    try:
        me = await bot.me()
        chat = await bot.get_chat(CHANNEL_ID)
        MAIN_CHANNEL.title = chat.title or MAIN_CHANNEL.title
        _main_chat_numeric_id = chat.id
        member = await bot.get_chat_member(chat_id=CHANNEL_ID, user_id=me.id)
        if member.status == ChatMemberStatus.ADMINISTRATOR:
            log.info("Доступ к каналу %s есть, бот — админ.", CHANNEL_ID)
        else:
            log.warning("Бот НЕ админ канала %s — проверка подписки работать не будет! "
                        "Добавь бота в администраторы канала.", CHANNEL_ID)
    except TelegramAPIError as e:
        log.warning("Нет доступа к каналу %s: %s. Проверь CHANNEL_ID и добавь бота в админы канала.",
                    CHANNEL_ID, e)


# ============================================================================
# REF_FILTERS: Фильтры друзей: не засчитываем аккаунты без username, слишком новые и с языком «дешёвых» стран.
# ============================================================================

FRONTIER_DAYS = 7          # «самые свежие ID» ищем среди тех, кто пришёл в бота за последние 7 дней
CUTOFF_REFRESH = 3600      # пересчитываем границу раз в час


def parse_langs(raw: str) -> list[str]:
    langs = []
    for part in re.split(r"[\s,;]+", raw.lower()):
        part = part.strip()
        if re.fullmatch(r"[a-z]{2,3}", part) and part not in langs:
            langs.append(part)
    return langs


# Текущие настройки (в памяти, чтобы не ходить в базу на каждого друга)
FILTERS: dict = {
    "username": REQUIRE_USERNAME,
    "new": REF_FILTER_NEW,
    "lang": REF_FILTER_LANG,
    "langs": parse_langs(BLOCKED_LANGS),
    "manual_id": 0,            # если админ задал границу ID вручную (/setnewid); 0 — считаем сами
}
_cutoff = {"id": 0, "at": -CUTOFF_REFRESH * 2.0, "frontier": 0, "old_max": 0}


async def load_ref_filters() -> None:
    """При запуске: берём настройки из базы (если админ их менял) и считаем границу «нового» ID."""
    async with Session() as session:
        rows = {s.key: s.value for s in await session.scalars(select(Setting).where(Setting.key.like("rf_%")))}
    for key in ("username", "new", "lang"):
        if f"rf_{key}" in rows:
            FILTERS[key] = rows[f"rf_{key}"] == "1"
    if "rf_langs" in rows:
        FILTERS["langs"] = parse_langs(rows["rf_langs"])
    if rows.get("rf_manual_id", "").isdigit():
        FILTERS["manual_id"] = int(rows["rf_manual_id"])
    await refresh_new_id_cutoff(force=True)
    log.info("Фильтры друзей: username=%s, новые=%s (граница ID %s), языки=%s %s",
             FILTERS["username"], FILTERS["new"], _cutoff["id"] or "—", FILTERS["lang"], ",".join(FILTERS["langs"]))


async def save_filter(key: str, value) -> None:
    FILTERS[key] = value
    if isinstance(value, bool):
        raw = "1" if value else "0"
    elif isinstance(value, list):
        raw = ",".join(value)
    else:
        raw = str(value)
    async with Session() as session:
        setting = await session.get(Setting, f"rf_{key}")
        if setting is None:
            session.add(Setting(key=f"rf_{key}", value=raw))
        else:
            setting.value = raw
        await session.commit()
    if key == "manual_id":
        await refresh_new_id_cutoff(force=True)


async def refresh_new_id_cutoff(force: bool = False) -> int:
    """Граница ID: у кого ID больше — аккаунт моложе ~NEW_ACCOUNT_DAYS дней.

    Считаем так: самый большой ID среди пришедших в бота за последнюю неделю ≈ ID, которые Telegram
    выдаёт сейчас. Отнимаем «сколько ID выдают за NEW_ACCOUNT_DAYS дней». И ещё: кто был в боте уже
    NEW_ACCOUNT_DAYS дней назад, тот точно не новый — граница не ниже их ID.
    """
    now = time.monotonic()
    if not force and now - _cutoff["at"] < CUTOFF_REFRESH:
        return _cutoff["id"]
    _cutoff["at"] = now
    if FILTERS["manual_id"] > 0:
        _cutoff["id"] = FILTERS["manual_id"]
        return _cutoff["id"]
    try:
        async with Session() as session:
            frontier = await session.scalar(select(func.max(User.id)).where(
                User.created_at >= utcnow() - timedelta(days=FRONTIER_DAYS)))
            if not frontier:
                frontier = await session.scalar(select(func.max(User.id)))
            old_max = await session.scalar(select(func.max(User.id)).where(
                User.created_at <= utcnow() - timedelta(days=NEW_ACCOUNT_DAYS)))
    except Exception as e:   # база недоступна — оставляем прошлую границу
        log.warning("Не удалось посчитать границу новых аккаунтов: %s", e)
        return _cutoff["id"]
    frontier, old_max = int(frontier or 0), int(old_max or 0)
    _cutoff.update(frontier=frontier, old_max=old_max)
    _cutoff["id"] = max(frontier - NEW_ACCOUNT_DAYS * NEW_IDS_PER_DAY, old_max) if frontier else 0
    return _cutoff["id"]


def cutoff_info() -> dict:
    return dict(_cutoff)


def filter_reason(tg_user: TgUser) -> str | None:
    """Причина не засчитывать друга по фильтрам или None."""
    if FILTERS["username"] and not tg_user.username:
        return "нет username"
    if FILTERS["new"] and _cutoff["id"] and tg_user.id > _cutoff["id"]:
        return f"новый аккаунт (моложе ~{NEW_ACCOUNT_DAYS} дн.)"
    lang = (tg_user.language_code or "").lower().split("-")[0]
    if FILTERS["lang"] and lang and lang in FILTERS["langs"]:
        return f"язык {lang}"
    return None


# ============================================================================
# KEYBOARDS: Клавиатуры, кнопки меню и общие помощники для текстов и сообщений.
# ============================================================================

# =====================================================================
# КЛАВИАТУРЫ И ТЕКСТЫ
# =====================================================================

BTN_EARN = "⭐ Заработать"
BTN_TASKS = "🎯 Задания"
BTN_BONUS = "💎 Бонус дня"
BTN_WITHDRAW = "💸 Вывод звёзд"   # в меню больше нет (вывод — из «💰 Мой баланс»), но старые клавиатуры работают
BTN_CABINET = "📢 Заказать подписчиков"
BTN_BALANCE = "💰 Мой баланс"
BTN_GAMES = "🎮 Игры"
BTN_INFO = "ℹ️ Информация"
# Кнопки из прошлой версии бота — чтобы старые клавиатуры у пользователей продолжали работать
OLD_BTN_LINK, OLD_BTN_STATS, OLD_BTN_TOP = "🔗 Моя ссылка", "📊 Моя статистика", "🏆 Топ рефоводов"

MENU_BUTTONS = (BTN_EARN, BTN_TASKS, BTN_BONUS, BTN_WITHDRAW, BTN_BALANCE, BTN_CABINET, BTN_GAMES, BTN_INFO)


def menu_key(text_: str | None) -> str:
    """'⭐ Заработать' и 'Заработать' — одна кнопка (с премиум-иконкой смайл уходит из текста кнопки)."""
    return re.sub(r"^[^0-9A-Za-zА-Яа-яЁё]+", "", text_ or "").strip().casefold()


def menu_button(*labels: str) -> Callable[[Message], bool]:
    keys = {menu_key(label) for label in labels}
    return lambda message: message.text is not None and menu_key(message.text) in keys


def is_menu_text(text_: str | None) -> bool:
    return bool(text_) and menu_key(text_) in {menu_key(label) for label in MENU_BUTTONS}


TOPUP_PRESETS = [50, 100, 250, 500, 1000]

SUBSCRIBE_TEXT = (
    "🔒 <b>Доступ к боту открывается после подписки</b>\n\n"
    "Подпишись на каналы из списка, а потом нажми «✅ Проверить подписку»."
)


def btn(text_: str, data: str | None = None, url: str | None = None, style: str | None = None,
        copy: str | None = None, pay: bool = False) -> InlineKeyboardButton:
    """Короткая запись инлайн-кнопки. style: 'success' (зелёная), 'danger' (красная), 'primary' (синяя)."""
    return InlineKeyboardButton(
        text=text_, callback_data=data, url=url, style=style,
        copy_text=CopyTextButton(text=copy) if copy else None, pay=pay or None,
    )


def kb(*rows: list[InlineKeyboardButton]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[row for row in rows if row])


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_BALANCE, style="success")],
            [KeyboardButton(text=BTN_EARN, style="danger"), KeyboardButton(text=BTN_TASKS, style="danger")],
            [KeyboardButton(text=BTN_BONUS, style="primary")]
            + ([KeyboardButton(text=BTN_GAMES, style="primary")] if GAMES_ENABLED else []),
            [KeyboardButton(text=BTN_CABINET, style="success")],
            [KeyboardButton(text=BTN_INFO, style="primary")],
        ],
        resize_keyboard=True,
    )


def subscribe_kb(channels: list[Channel]) -> InlineKeyboardMarkup:
    buttons = [btn(f"📢 {ch.title[:24]}", url=ch.url) for ch in channels]
    rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    return kb(*rows, [btn("✅ Проверить подписку", "check_sub", style="success")])


def share_url(link: str) -> str:
    return f"https://t.me/share/url?url={quote(link)}&text={quote('Забирай звёзды в этом боте 👇')}"


def user_title(username: str | None, first_name: str | None, user_id: int) -> str:
    if username:
        return f"@{escape(username)}"
    if first_name:
        return escape(first_name)
    return f"ID {user_id}"


def user_link(user: User | None, user_id: int) -> str:
    name = escape((user.first_name if user else None) or f"ID {user_id}")
    extra = f" (@{escape(user.username)})" if user and user.username else ""
    return f'<a href="tg://user?id={user_id}">{name}</a>{extra} <code>{user_id}</code>'


def task_kind_name(kind: str) -> str:
    return "👥 Подписчики канала" if kind == "channel" else "🤖 Запуски бота"


async def ref_link(bot: Bot, user_id: int) -> str:
    me = await bot.me()
    return f"https://t.me/{me.username}?start=ref_{user_id}"


async def edit_or_send(call: CallbackQuery, bot: Bot, text_: str,
                       reply_markup: InlineKeyboardMarkup | None = None) -> None:
    """Меняет текст сообщения с кнопками, а если не выйдет — присылает новое."""
    if isinstance(call.message, Message) and call.message.text is not None:
        try:
            await call.message.edit_text(text_, reply_markup=reply_markup)
            return
        except TelegramBadRequest as e:
            if "not modified" in str(e):
                return
        except TelegramAPIError:
            pass
    await bot.send_message(call.from_user.id, text_, reply_markup=reply_markup)


def cb_int(data: str | None) -> int | None:
    """Достаёт число из callback_data вида 'name:123'."""
    try:
        return int((data or "").split(":", 1)[1])
    except (IndexError, ValueError):
        return None


def parse_referrer(args: str | None) -> int | None:
    """Достаёт ID из 'ref_123456'. Всё остальное игнорируется."""
    if not args or not args.startswith("ref_"):
        return None
    raw = args[len("ref_"):]
    if not _is_number(raw) or len(raw) > 18:
        return None
    return int(raw)


def fake_reason(tg_user: TgUser) -> str | None:
    """Причина, по которой друг не засчитывается, или None, если всё в порядке."""
    if tg_user.is_bot:
        return "аккаунт-бот"
    if not (tg_user.first_name or "").strip():
        return "пустое имя"
    return filter_reason(tg_user)   # без username / новый аккаунт / язык «дешёвой» страны


# ============================================================================
# MIDDLEWARES: Middleware: баны, замер скорости ответа и защита от спама кнопками.
# ============================================================================

# =====================================================================
# MIDDLEWARE: баны и защита от спама кнопками
# =====================================================================

class BanMiddleware(BaseMiddleware):
    async def __call__(self, handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
                       event: TelegramObject, data: dict[str, Any]) -> Any:
        tg_user = data.get("event_from_user")
        if isinstance(event, Message) and event.successful_payment:
            return await handler(event, data)  # оплату пропускаем всегда, чтобы звёзды не потерялись
        if tg_user is not None and tg_user.id not in ADMIN_IDS:
            if await is_banned(tg_user.id):
                chat = data.get("event_chat")
                if isinstance(event, CallbackQuery):
                    await event.answer("⛔ Доступ ограничен", show_alert=True)
                elif isinstance(event, Message) and chat is not None and chat.type == "private":
                    await event.answer("⛔ Ты заблокирован за нарушение правил.")
                return None
        return await handler(event, data)


_speed: deque[tuple[float, str]] = deque(maxlen=300)   # (сколько секунд отвечали, на что)


def _event_label(event: TelegramObject) -> str:
    if isinstance(event, CallbackQuery):
        return "кнопка " + (event.data or "").split(":")[0]
    if isinstance(event, Message):
        return (event.text or event.content_type or "сообщение")[:24]
    return type(event).__name__


class SpeedMiddleware(BaseMiddleware):
    """Запоминает, сколько бот думал над каждым нажатием — это видно в /ping."""

    async def __call__(self, handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
                       event: TelegramObject, data: dict[str, Any]) -> Any:
        started = time.perf_counter()
        try:
            return await handler(event, data)
        finally:
            spent = time.perf_counter() - started
            label = _event_label(event)
            if not label.startswith("кнопка gplay"):   # в играх бот специально ждёт анимацию кубика
                _speed.append((spent, label))
                if spent > 3:
                    log.warning("Медленный ответ: %.1f с на «%s»", spent, label)


class _ConflictCounter(logging.Handler):
    """Ловит ошибку Telegram «бот запущен в двух местах» (Conflict: terminated by other getUpdates)."""

    def __init__(self) -> None:
        super().__init__(logging.ERROR)
        self.count = 0

    def emit(self, record: logging.LogRecord) -> None:
        if "Conflict" in record.getMessage():
            self.count += 1


_conflicts = _ConflictCounter()
logging.getLogger("aiogram.dispatcher").addHandler(_conflicts)

CONFLICT_TEXT = (
    "⚠️ <b>Бот запущен в двух местах одновременно</b>\n\n"
    "Telegram отдаёт нажатия то одной копии, то другой — поэтому бот отвечает с задержкой или молчит.\n\n"
    "Останови лишнюю копию с тем же токеном: бот на компьютере, второй сервис или вторую реплику в Railway."
)


class ThrottleMiddleware(BaseMiddleware):
    def __init__(self, seconds: float) -> None:
        self.seconds = seconds
        self.last: dict[int, float] = {}

    async def __call__(self, handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
                       event: TelegramObject, data: dict[str, Any]) -> Any:
        tg_user = data.get("event_from_user")
        if tg_user is not None and self.seconds > 0:
            now = time.monotonic()
            if now - self.last.get(tg_user.id, 0.0) < self.seconds:
                if isinstance(event, CallbackQuery):
                    await event.answer("Не так быстро 🙂")
                return None
            self.last[tg_user.id] = now
        return await handler(event, data)


# ============================================================================
# BACKGROUND: Фоновые задачи: проверка отписок (холд), проверка базы и замер скорости.
# ============================================================================

# =====================================================================
# ФОНОВАЯ ПРОВЕРКА ОТПИСОК
# =====================================================================

async def run_hold_check(bot: Bot) -> None:
    """Кто отписался раньше HOLD_HOURS — у того списываем награду. Кто выдержал срок — награда окончательная."""
    if HOLD_HOURS <= 0:
        return
    deadline = utcnow() - timedelta(hours=HOLD_HOURS)
    checked: dict[tuple[int | str, int], bool | None] = {}

    async def status_of(chat_id: int | str, user_id: int) -> bool | None:
        key = (chat_id, user_id)
        if key not in checked:
            checked[key] = await member_status(bot, chat_id, user_id)
            await asyncio.sleep(0.05)  # не больше ~20 проверок в секунду — остальным пользователям бот отвечает сразу
        return checked[key]

    for action in await actions_in_hold():
        status = await status_of(action.chat_id, action.user_id)
        if status is False:
            if await revoke_action(action.id):
                await safe_send(bot, action.user_id,
                                f"⚠️ Ты отписался от канала «{escape(action.title)}» раньше срока — "
                                f"списано {fmt(action.reward)}⭐.")
        elif action.created_at <= deadline:
            await confirm_action(action.id)

    for friend in await referrals_in_hold():
        status = await status_of(CHANNEL_ID, friend.id)
        tasks_lost = False
        if REF_TASKS_REQUIRED > 0:
            valid, revoked_tasks = await task_counts(friend.id)
            # друг был засчитан за задания, но часть из них списали за отписку
            tasks_lost = valid < REF_TASKS_REQUIRED <= valid + revoked_tasks
        if status is False or tasks_lost:
            revoked = await revoke_referral(friend.id)
            if revoked and revoked.referrer_id:
                where = "от канала" if status is False else "от каналов из заданий"
                await safe_send(bot, revoked.referrer_id,
                                f"⚠️ {user_title(friend.username, friend.first_name, friend.id)} отписался "
                                f"{where} раньше срока — списано {fmt(friend.ref_reward)}⭐.")
        elif friend.counted_at is not None and friend.counted_at <= deadline:
            await confirm_referral(friend.id)


async def hold_checker(bot: Bot) -> None:
    await asyncio.sleep(30)
    while True:
        try:
            await run_hold_check(bot)
        except Exception:
            log.exception("Ошибка при проверке отписок")
        await asyncio.sleep(HOLD_CHECK_INTERVAL)


# =====================================================================
# ЗАПУСК
# =====================================================================

DB_LOST_TEXT = (
    "⚠️ <b>База бота стирается при каждом обновлении!</b>\n\n"
    "Сейчас данные лежат в файле внутри Railway, а этот файл удаляется при каждом деплое: "
    "пропадают пользователи, балансы, задания и статистика.\n\n"
    "<b>Как починить:</b> в проекте Railway нажми «+ Create» → Database → PostgreSQL. "
    "Потом открой сервис бота → Variables и добавь переменную\n"
    "<code>DATABASE_URL</code> = <code>${{Postgres.DATABASE_URL}}</code>"
)


def on_railway() -> bool:
    return any(os.getenv(k) for k in ("RAILWAY_PROJECT_ID", "RAILWAY_ENVIRONMENT_NAME", "RAILWAY_ENVIRONMENT"))


def db_is_far() -> bool:
    """Postgres на Railway подключён по внешнему адресу (через интернет) — каждый запрос в разы дольше."""
    if not (on_railway() and DATABASE_URL.startswith("postgresql")):
        return False
    host = engine.url.host or ""
    return not host.endswith(".railway.internal")


DB_FAR_TEXT = (
    "🐢 <b>База подключена по внешнему адресу — бот из-за этого медленнее.</b>\n\n"
    "Открой сервис бота → Variables и поставь\n"
    "<code>DATABASE_URL</code> = <code>${{Postgres.DATABASE_URL}}</code>\n"
    "(внутренняя сеть Railway, без захода в интернет)."
)


async def health_watcher(bot: Bot) -> None:
    """Раз в минуту смотрит, не запущен ли бот где-то ещё с тем же токеном."""
    seen, windows, alerted_at = 0, 0, -1e9
    while True:
        await asyncio.sleep(60)
        fresh = _conflicts.count - seen
        seen = _conflicts.count
        windows = windows + 1 if fresh >= 2 else 0
        # при обновлении в Railway старая и новая копии пару секунд работают вместе — это не считаем
        if windows >= 2 and time.monotonic() - alerted_at > 6 * 3600:
            alerted_at = time.monotonic()
            log.error("Бот запущен в двух местах с одним токеном!")
            await notify_admins(bot, CONFLICT_TEXT)


async def measure_speed(bot: Bot) -> str:
    def median_ms(samples: list[float]) -> float:
        return sorted(samples)[len(samples) // 2] * 1000

    tg = []
    for _ in range(3):
        started = time.perf_counter()
        await bot.get_me()
        tg.append(time.perf_counter() - started)
    db = []
    for _ in range(3):
        started = time.perf_counter()
        async with Session() as session:
            await session.execute(text("SELECT 1"))
        db.append(time.perf_counter() - started)
    tg_ms, db_ms = median_ms(tg), median_ms(db)

    def mark(ms: float, good: float, bad: float) -> str:
        return "🟢" if ms < good else ("🔴" if ms >= bad else "🟡")

    db_kind = "SQLite" if DATABASE_URL.startswith("sqlite") else "PostgreSQL"
    region = os.getenv("RAILWAY_REPLICA_REGION", "")
    lines = [
        "⚡ <b>Скорость бота</b>\n",
        f"{mark(tg_ms, 60, 150)} Telegram отвечает за <b>{tg_ms:.0f} мс</b>",
        f"{mark(db_ms, 10, 40)} База ({db_kind}) отвечает за <b>{db_ms:.0f} мс</b>",
    ]
    if region:
        lines.append(f"🌍 Регион сервера: <code>{escape(region)}</code>")
    samples = list(_speed)
    if samples:
        average = sum(s for s, _ in samples) / len(samples)
        slowest = sorted(samples, reverse=True)[:3]
        lines.append(f"⏱ Ответ на нажатие: в среднем <b>{average:.2f} с</b> (последние {len(samples)})")
        lines.append("Дольше всего: " + ", ".join(f"«{escape(label)}» {spent:.1f} с" for spent, label in slowest))
    tips = []
    if tg_ms >= 150:
        tips.append("🐢 Сервер бота далеко от Telegram (его серверы для ботов — в Амстердаме). В Railway: сервис бота → "
                    "Settings → Region → <b>EU West (Amsterdam)</b>. Postgres переноси туда же, иначе станет медленнее база.")
    if db_ms >= 40:
        tips.append(DB_FAR_TEXT if db_is_far() else
                    "🐢 База отвечает медленно. Бот и база должны быть в одном регионе Railway.")
    if _conflicts.count:
        tips.append(f"⚠️ Были конфликты «бот запущен в двух местах»: {_conflicts.count}. "
                    f"Если число растёт — останови лишнюю копию бота с тем же токеном.")
    if not tips:
        tips.append("✅ Telegram и база отвечают быстро.")
    return "\n".join(lines) + "\n\n" + "\n\n".join(tips)


def db_will_be_lost() -> bool:
    """SQLite на Railway не на Volume — файл базы стирается при каждом деплое."""
    if not on_railway() or not DATABASE_URL.startswith("sqlite"):
        return False
    volume = os.getenv("RAILWAY_VOLUME_MOUNT_PATH", "").strip().rstrip("/")
    path = DATABASE_URL.split(":///", 1)[-1]
    return not (volume and path.startswith(volume + "/"))


# ============================================================================
# DB_CHECKS: База данных: чеки на звёзды (админ создаёт ссылку на N⭐ с M активациями, каждый активирует один раз).
# ============================================================================

class CheckResult(Enum):
    OK = "ok"                    # звёзды начислены
    NOT_FOUND = "not_found"      # такого чека нет или админ его удалил
    USED_UP = "used_up"          # активации закончились
    ALREADY = "already"          # этот человек уже активировал чек
    OWN = "own"                  # создатель чека не может активировать свой чек
    NO_USER = "no_user"          # человека нет в базе (не нажал /start)


def new_code() -> str:
    return secrets.token_urlsafe(9).replace("-", "x").replace("_", "y")  # 12 символов, только буквы и цифры


async def create_check(admin_id: int, amount: int, activations: int) -> Check:
    async with Session() as session:
        while True:
            check = Check(code=new_code(), amount=amount, activations=activations, created_by=admin_id)
            session.add(check)
            try:
                await session.commit()
                return check
            except IntegrityError:   # такой код уже есть (почти невозможно) — пробуем другой
                await session.rollback()


async def get_check(check_id: int) -> Check | None:
    async with Session() as session:
        return await session.get(Check, check_id)


async def list_checks(active_only: bool = True, limit: int = 20) -> list[Check]:
    async with Session() as session:
        query = select(Check).order_by(Check.id.desc()).limit(limit)
        if active_only:
            query = query.where(Check.active.is_(True), Check.used < Check.activations)
        return list(await session.scalars(query))


async def disable_check(check_id: int) -> Check | None:
    async with Session() as session:
        check = await session.get(Check, check_id)
        if check is None or not check.active:
            return None
        check.active = False
        await session.commit()
        return check


async def activate_check(code: str, user_id: int) -> tuple[CheckResult, Check | None]:
    """Атомарно активирует чек: начисляет звёзды один раз на человека, пока есть активации."""
    async with Session() as session:
        check = await session.scalar(select(Check).where(Check.code == code))
        if check is None or not check.active:
            return CheckResult.NOT_FOUND, None
        if check.created_by == user_id:
            return CheckResult.OWN, check
        if await session.get(User, user_id) is None:
            return CheckResult.NO_USER, check
        used_before = await session.scalar(select(func.count()).select_from(CheckUse).where(
            CheckUse.check_id == check.id, CheckUse.user_id == user_id))
        if used_before:
            return CheckResult.ALREADY, check
        if check.used >= check.activations:
            return CheckResult.USED_UP, check

        session.add(CheckUse(check_id=check.id, user_id=user_id))
        try:
            await session.flush()
        except IntegrityError:   # два быстрых нажатия: второе не пройдёт
            await session.rollback()
            return CheckResult.ALREADY, check
        taken = await session.execute(
            update(Check)
            .where(Check.id == check.id, Check.active.is_(True), Check.used < Check.activations)
            .values(used=Check.used + 1)
        )
        if taken.rowcount != 1:
            await session.rollback()
            return CheckResult.USED_UP, check
        await session.execute(update(User).where(User.id == user_id).values(balance=User.balance + check.amount))
        await session.commit()
        check.used += 1
        return CheckResult.OK, check


async def checks_total() -> int:
    """Сколько звёзд всего выдано по чекам (сотые ⭐) — для экономики."""
    async with Session() as session:
        return int(await session.scalar(select(func.coalesce(func.sum(Check.amount * Check.used), 0))) or 0)


# ============================================================================
# ANTIFRAUD: Защита от накрутки: оценка риска фейка, фермы аккаунтов, слишком быстрые задания.
# ============================================================================

# =====================================================================
# ЗАЩИТА ОТ НАКРУТКИ
# Бот не платит явным фейкам: аккаунтам без аватарки/username со странными именами,
# «пачкам» аккаунтов от одного человека (созданы почти одновременно — у них близкие ID),
# и скриптам, которые выполняют задания быстрее человека.
# Живые люди, даже «мотивированные», проходят — их владельцы каналов принимают как есть.
# =====================================================================

FARM_ID_GAP = 2_000_000        # аккаунты, созданные почти одновременно, получают близкие ID
FARM_WINDOW_MINUTES = 30       # ...и приходят по одной ссылке почти одновременно
FARM_ALERT_COUNT = 5           # столько отсеянных друзей за сутки — сообщаем админу
_task_shown: dict[int, tuple[int, float]] = {}   # кому какое задание и когда показали
_farm_alerts: dict[int, float] = {}


@dataclass
class Risk:
    score: int
    notes: list[str]

    @property
    def text(self) -> str:
        return ", ".join(self.notes) or "признаков нет"


def looks_random_name(name: str | None) -> bool:
    """Имя похоже на сгенерированное: нет букв, много цифр, «ааааа», набор согласных."""
    name = (name or "").strip()
    letters = sum(ch.isalpha() for ch in name)
    digits = sum(ch.isdigit() for ch in name)
    if letters == 0 or digits >= 3 or re.search(r"(.)\1{3,}", name):
        return True
    word = re.sub(r"\s+", "", name.lower())
    if len(word) >= 6 and re.fullmatch(r"[a-zа-яё]+", word) and not re.search(r"[aeiouyаеёиоуыэюя]", word):
        return True
    return False


async def has_profile_photo(bot: Bot, user_id: int) -> bool | None:
    try:
        photos = await bot.get_user_profile_photos(user_id, limit=1)
        return photos.total_count > 0
    except TelegramAPIError:
        return None


async def referral_twins(user: User) -> tuple[int, int]:
    """(сколько других друзей того же человека пришли почти одновременно с близким ID,
        сколько других его друзей за сутки с точно таким же именем)."""
    window = timedelta(minutes=FARM_WINDOW_MINUTES)
    created = user.created_at or utcnow()
    async with Session() as session:
        twins = await session.scalar(select(func.count()).select_from(User).where(
            User.referrer_id == user.referrer_id, User.id != user.id,
            User.created_at.between(created - window, created + window),
            User.id.between(user.id - FARM_ID_GAP, user.id + FARM_ID_GAP),
        ))
        namesakes = 0
        if user.first_name:
            namesakes = await session.scalar(select(func.count()).select_from(User).where(
                User.referrer_id == user.referrer_id, User.id != user.id, User.first_name == user.first_name,
                User.created_at >= created - timedelta(days=1),
            ))
    return int(twins or 0), int(namesakes or 0)


async def assess_user(bot: Bot, user_id: int, tg_user: TgUser | None = None) -> Risk:
    """Считает риск накрутки 0..100 и запоминает его в базе."""
    user = await get_user(user_id)
    if user is None:
        return Risk(0, [])
    if user.risk < 0:
        return Risk(0, ["проверен админом"])
    score, notes = 0, []
    if tg_user is not None and tg_user.is_premium:
        score -= 40
        notes.append("есть Telegram Premium")
    if tg_user is not None and not tg_user.language_code:
        score += 10
        notes.append("не указан язык")
    if not user.username:
        score += 15
        notes.append("нет username")
    if looks_random_name(user.first_name):
        score += 20
        notes.append("странное имя")
    if await has_profile_photo(bot, user_id) is False:
        score += 30
        notes.append("нет аватарки")
    if user.referrer_id:
        twins, namesakes = await referral_twins(user)
        if twins >= 2:
            score += 35
            notes.append(f"пришёл пачкой: ещё {twins} аккаунтов, созданных в то же время, от того же человека")
        if namesakes >= 2:
            score += 20
            notes.append(f"у пригласившего ещё {namesakes} друзей с таким же именем")
    score = max(0, min(100, score))
    async with Session() as session:
        await session.execute(update(User).where(User.id == user_id, User.risk >= 0).values(
            risk=score, risk_notes=", ".join(notes)[:255], risk_at=utcnow()))
        await session.commit()
    return Risk(score, notes)


async def current_risk(bot: Bot, tg_user: TgUser) -> int:
    """Риск из базы, если считали меньше суток назад, иначе считаем заново."""
    user = await get_user(tg_user.id)
    if user is None:
        return 0
    if user.risk < 0:
        return 0
    if user.risk_at and user.risk_at > utcnow() - timedelta(days=1):
        return user.risk
    return (await assess_user(bot, tg_user.id, tg_user)).score


async def mark_referral_fraud(user_id: int) -> None:
    async with Session() as session:
        await session.execute(update(User).where(User.id == user_id, User.ref_counted.is_(False))
                              .values(ref_status=REF_FRAUD))
        await session.commit()


async def trust_user(user_id: int) -> bool:
    """Админ проверил вручную: снимаем подозрения и больше не проверяем."""
    async with Session() as session:
        result = await session.execute(update(User).where(User.id == user_id).values(
            risk=-1, risk_notes="проверен админом", risk_at=utcnow()))
        await session.execute(update(User).where(User.id == user_id, User.ref_status == REF_FRAUD)
                              .values(ref_status=None))
        await session.commit()
        return result.rowcount == 1


async def fraud_referrals(referrer_id: int, hours: int | None = None) -> int:
    where = [User.referrer_id == referrer_id, User.ref_status == REF_FRAUD]
    if hours:
        where.append(User.created_at >= utcnow() - timedelta(hours=hours))
    async with Session() as session:
        return int(await session.scalar(select(func.count()).select_from(User).where(*where)) or 0)


async def task_speed_problem(user_id: int, task_id: int | None) -> str | None:
    """Скрипты выполняют задания быстрее человека — такие выполнения не засчитываем."""
    if task_id is not None and TASK_MIN_SECONDS:
        shown = _task_shown.get(user_id)
        if not shown or shown[0] != task_id:
            # бот не показывал это задание (перезапуск бота или скрипт жмёт кнопку напрямую) — засекаем время сейчас
            _task_shown[user_id] = (task_id, time.monotonic())
            return "Нажми «Проверить» ещё раз через пару секунд ⏳"
        if time.monotonic() - shown[1] < TASK_MIN_SECONDS:
            return "Слишком быстро 🙂 Открой канал, подпишись и только потом жми «Проверить»."
    if TASKS_PER_10_MIN:
        async with Session() as session:
            recent = await session.scalar(select(func.count()).select_from(TaskAction).where(
                TaskAction.user_id == user_id, TaskAction.status.in_((A_DONE, A_CONFIRMED, A_REVOKED)),
                TaskAction.created_at >= utcnow() - timedelta(minutes=10),
            ))
        if (recent or 0) >= TASKS_PER_10_MIN:
            return "Ты выполняешь задания слишком быстро. Сделай перерыв минут на 10 ⏳"
    return None


# ============================================================================
# FLYER: Flyer — автоматическая обязательная подписка (ОП) от сервиса Flyer (@FlyerServiceBot).
# ============================================================================

API_URL = "https://api.flyerhubs.com"
TIMEOUT_SECONDS = 4
CACHE_SECONDS = 300       # кто прошёл проверку — не спрашиваем Flyer снова 5 минут (бот быстрее отвечает)
PAUSE_ON_ERROR = 30       # Flyer не отвечает — 30 секунд пропускаем всех без проверки

# Текст сообщения, которое Flyer пришлёт человеку вместе с кнопками каналов
FLYER_MESSAGE = {
    "rows": 1,
    "text": "🔒 <b>Последний шаг</b>\n\n"
            "Подпишись на каналы спонсоров ниже, а потом нажми /start 👇",
    "button_channel": "Подписаться",
    "button_bot": "Запустить",
    "button_url": "Перейти",
    "button_boost": "Голосовать",
    "button_fp": "Выполнить",
}

_passed: dict[int, float] = {}    # user_id -> до какого времени считаем, что Flyer пройден
_paused_until = 0.0
_last_alert = -3600.0
_session: aiohttp.ClientSession | None = None


def flyer_enabled() -> bool:
    return bool(FLYER_API_KEY)


async def _request(method: str, params: dict) -> dict:
    global _session
    if _session is None or _session.closed:
        _session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=TIMEOUT_SECONDS))
    async with _session.post(f"{API_URL}/{method}", json={"key": FLYER_API_KEY, **params}) as response:
        return await response.json(content_type=None)


async def _alert_admins(bot: Bot, text_: str) -> None:
    """Предупреждение админам о проблеме с Flyer — не чаще раза в час."""
    global _last_alert
    now = time.monotonic()
    if now - _last_alert < 3600:
        return
    _last_alert = now
    await notify_admins(bot, text_)


async def flyer_check(bot: Bot, tg_user: TgUser, use_cache: bool = True) -> bool:
    """True — можно пускать дальше. False — человек не прошёл ОП Flyer (Flyer уже прислал ему каналы)."""
    global _paused_until
    if not FLYER_API_KEY or tg_user.is_bot:
        return True
    now = time.monotonic()
    if use_cache and _passed.get(tg_user.id, 0) > now:
        return True
    if _paused_until > now:
        return True

    params: dict = {"user_id": tg_user.id, "message": FLYER_MESSAGE}
    if tg_user.language_code:
        params["language_code"] = tg_user.language_code
    try:
        result = await _request("check", params)
    except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as e:
        log.warning("Flyer не ответил (%s) — %s сек пропускаем без проверки", e, PAUSE_ON_ERROR)
        _paused_until = now + PAUSE_ON_ERROR
        return True
    if not isinstance(result, dict):
        return True

    if result.get("error"):
        log.warning("Flyer: ошибка для %s: %s", tg_user.id, result["error"])
        await _alert_admins(bot, f"⚠️ <b>Flyer вернул ошибку:</b> {escape(str(result['error']))}\n\n"
                                 "Пока ошибка не исправлена, ОП Flyer может не работать. "
                                 "Проверь ключ FLYER_API_KEY и настройки бота в @FlyerServiceBot.")
    elif result.get("warning"):
        log.warning("Flyer: %s", result["warning"])

    skip = result.get("skip")
    if skip is None:          # ответ без skip — значит ошибка, человека не держим
        return True
    if skip:
        if len(_passed) > 50_000:   # чистим старые записи, чтобы память не росла
            for user_id, until in list(_passed.items()):
                if until <= now:
                    del _passed[user_id]
        _passed[tg_user.id] = now + CACHE_SECONDS
        return True
    _passed.pop(tg_user.id, None)
    return False


# ---------- Задания Flyer (показываются в разделе «Задания», когда своих заданий нет) ----------

TASKS_CACHE_SECONDS = 60
OPEN_STATUSES = ("incomplete", "abort")       # задание ещё не выполнено (или человек отписался)
DONE_STATUSES = ("complete", "waiting")       # выполнено (waiting — Flyer ещё держит проверку)
_tasks_cache: dict[int, tuple[float, list[dict]]] = {}


def flyer_tasks_enabled() -> bool:
    return bool(FLYER_API_KEY) and FLYER_TASKS


async def flyer_get_tasks(bot: Bot, user_id: int, language_code: str | None = None) -> list[dict]:
    """Невыполненные задания Flyer для человека. Любая ошибка — пустой список (бот работает дальше)."""
    if not flyer_tasks_enabled():
        return []
    now = time.monotonic()
    cached = _tasks_cache.get(user_id)
    if cached and cached[0] > now:
        return cached[1]
    if _paused_until > now:
        return []
    params: dict = {"user_id": user_id, "limit": 10}
    if language_code:
        params["language_code"] = language_code
    try:
        result = await _request("get_tasks", params)
    except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as e:
        log.warning("Flyer get_tasks не ответил: %s", e)
        return []
    if not isinstance(result, dict) or not isinstance(result.get("result"), list):
        error = result.get("error") if isinstance(result, dict) else result
        log.warning("Flyer get_tasks: %s", error)
        await _alert_admins(bot, f"⚠️ <b>Flyer не отдаёт задания:</b> {escape(str(error))}\n\n"
                                 "Возможно, для ключа не включены задания. Проверь в @FlyerServiceBot. "
                                 "Выключить задания Flyer: переменная FLYER_TASKS=false.")
        return []
    tasks = [t for t in result["result"]
             if isinstance(t, dict) and t.get("signature") and t.get("status", "incomplete") in OPEN_STATUSES]
    if len(_tasks_cache) > 20_000:
        _tasks_cache.clear()
    _tasks_cache[user_id] = (now + TASKS_CACHE_SECONDS, tasks)
    return tasks


def flyer_forget_tasks(user_id: int) -> None:
    _tasks_cache.pop(user_id, None)


async def flyer_check_task(user_id: int, signature: str) -> str | None:
    """Статус задания у Flyer: incomplete / waiting / complete / abort ... None — Flyer не ответил."""
    if not FLYER_API_KEY:
        return None
    try:
        result = await _request("check_task", {"signature": signature, "user_id": user_id})
    except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as e:
        log.warning("Flyer check_task не ответил: %s", e)
        return None
    if not isinstance(result, dict) or "result" not in result:
        log.warning("Flyer check_task: %s", result.get("error") if isinstance(result, dict) else result)
        return None
    status = result["result"]
    if isinstance(status, dict):
        status = status.get("status")
    return str(status) if status else None


async def flyer_startup(bot: Bot) -> None:
    """При запуске проверяет ключ Flyer и пишет результат в лог (и админам, если ключ не работает)."""
    if not FLYER_API_KEY:
        log.info("Flyer выключен (нет FLYER_API_KEY)")
        return
    try:
        info = await _request("get_me", {})
    except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as e:
        log.warning("Не удалось связаться с Flyer при запуске: %s", e)
        return
    if not isinstance(info, dict) or info.get("error"):
        error = info.get("error") if isinstance(info, dict) else info
        log.warning("Flyer: ключ не работает: %s", error)
        await _alert_admins(bot, f"⚠️ <b>Flyer: ключ не работает</b> — {escape(str(error))}\n\n"
                                 "Проверь FLYER_API_KEY в Railway → Variables (ключ из @FlyerServiceBot → Интеграция).")
        return
    log.info("Flyer подключён: тип %s, статус %s", info.get("type"), info.get("status"))
    if info.get("type") not in (None, "sub"):
        await _alert_admins(bot, f"⚠️ Ключ Flyer типа «{escape(str(info.get('type')))}», а для обязательной подписки "
                                 "нужен ключ типа «sub» (ОП). Проверь настройки в @FlyerServiceBot.")


async def flyer_close() -> None:
    if _session is not None and not _session.closed:
        await _session.close()


# ============================================================================
# FLOWLY: Flowly (flowly.guru) — спонсоры как задания в «Заданиях» (и, если FLOWLY_OP=true, ещё и как ОП).
# ============================================================================

FLOWLY_URL = "https://flowly.guru/api/v1"
FLOWLY_TIMEOUT = 5
FLOWLY_CACHE = 300       # кто прошёл — 5 минут не спрашиваем снова
FLOWLY_PAUSE = 30       # Flowly не отвечает — 30 секунд пропускаем всех

FLOWLY_TEXT = ("🔒 <b>Последний шаг</b>\n\n"
               "Подпишись на каналы спонсоров ниже, а потом нажми «✅ Проверить» 👇")

_flowly_passed: dict[int, float] = {}
_flowly_paused_until = 0.0
_flowly_last_alert = -3600.0
_flowly_session: aiohttp.ClientSession | None = None


def flowly_enabled() -> bool:
    return bool(FLOWLY_API_KEY)


async def _flowly_post(method: str, body: dict) -> tuple[int, dict]:
    global _flowly_session
    if _flowly_session is None or _flowly_session.closed:
        _flowly_session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=FLOWLY_TIMEOUT))
    async with _flowly_session.post(f"{FLOWLY_URL}/{method}", json=body, headers={"Auth": FLOWLY_API_KEY}) as response:
        try:
            data = await response.json(content_type=None)
        except ValueError:
            data = {}
        return response.status, data if isinstance(data, dict) else {}


async def _flowly_alert(bot: Bot, text_: str) -> None:
    """Предупреждение админам о проблеме с Flowly — не чаще раза в час."""
    global _flowly_last_alert
    now = time.monotonic()
    if now - _flowly_last_alert < 3600:
        return
    _flowly_last_alert = now
    await notify_admins(bot, text_)


def flowly_offers_kb(offers: list[dict]) -> InlineKeyboardMarkup:
    rows = []
    for offer in offers[:10]:
        icon = "🤖" if offer.get("type") == "bot" else "📢"
        name = str(offer.get("name") or "Спонсор")[:30]
        rows.append([btn(f"{icon} {name}", url=offer["link"], style="primary")])
    rows.append([btn("✅ Проверить", "flowly_check", style="success")])
    return kb(*rows)


async def flowly_offers(bot: Bot, tg_user: TgUser) -> list[dict] | None:
    """Каналы Flowly, на которые человек ещё не подписан. [] — всё пройдено, None — Flowly недоступен."""
    global _flowly_paused_until
    body = {
        "tg_user_id": tg_user.id,
        "lang": (tg_user.language_code or "ru").split("-")[0],
        "is_premium": bool(tg_user.is_premium),
        "offers_limit": FLOWLY_OFFERS,
    }
    try:
        status, result = await _flowly_post("offers", body)
    except (aiohttp.ClientError, asyncio.TimeoutError) as e:
        log.warning("Flowly не ответил (%s) — %s сек пропускаем без проверки", e, FLOWLY_PAUSE)
        _flowly_paused_until = time.monotonic() + FLOWLY_PAUSE
        return None
    if status >= 400:
        log.warning("Flowly /offers: HTTP %s %s", status, result)
        if status == 401:
            await _flowly_alert(bot, "⚠️ <b>Flowly: ключ не принят (401).</b>\n\nПроверь FLOWLY_API_KEY в Railway → "
                                     "Variables и что бот прошёл модерацию на flowly.guru. Пока ОП Flowly не работает.")
        return None
    if result.get("status") != "not_ok":       # ok — всё выполнено, no_offers — показывать нечего
        return []
    return [o for o in result.get("offers") or []
            if isinstance(o, dict) and not o.get("subscribed") and str(o.get("link", "")).startswith("http")]


async def flowly_check(bot: Bot, tg_user: TgUser, use_cache: bool = True, send: bool = True) -> bool:
    """True — можно пускать дальше. False — есть каналы Flowly (бот уже прислал их человеку)."""
    if not FLOWLY_API_KEY or not FLOWLY_OP or tg_user.is_bot:   # по умолчанию ОП Flowly выключена
        return True
    now = time.monotonic()
    if use_cache and _flowly_passed.get(tg_user.id, 0) > now:
        return True
    if _flowly_paused_until > now:
        return True
    offers = await flowly_offers(bot, tg_user)
    if offers is None:
        return True
    if not offers:
        if len(_flowly_passed) > 50_000:
            for user_id, until in list(_flowly_passed.items()):
                if until <= now:
                    del _flowly_passed[user_id]
        _flowly_passed[tg_user.id] = now + FLOWLY_CACHE
        return True
    _flowly_passed.pop(tg_user.id, None)
    if send:
        await safe_send(bot, tg_user.id, FLOWLY_TEXT, reply_markup=flowly_offers_kb(offers))
    return False


async def flowly_startup(bot: Bot) -> None:
    """При запуске проверяет ключ Flowly (GET /balance) и пишет результат в лог."""
    if not FLOWLY_API_KEY:
        log.info("Flowly выключен (нет FLOWLY_API_KEY)")
        return
    global _flowly_session
    if _flowly_session is None or _flowly_session.closed:
        _flowly_session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=FLOWLY_TIMEOUT))
    try:
        async with _flowly_session.get(f"{FLOWLY_URL}/balance", headers={"Auth": FLOWLY_API_KEY}) as response:
            data = await response.json(content_type=None)
            status = response.status
    except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as e:
        log.warning("Не удалось связаться с Flowly при запуске: %s", e)
        return
    if status >= 400:
        log.warning("Flowly: ключ не работает (HTTP %s): %s", status, data)
        await _flowly_alert(bot, f"⚠️ <b>Flowly: ключ не работает</b> (HTTP {status}).\n\n"
                                 f"{escape(str(data))[:300]}\n\nПроверь FLOWLY_API_KEY в Railway → Variables.")
        return
    if isinstance(data, dict):
        log.info("Flowly подключён (%s): заработано ботом %s %s",
                 ("задания" if FLOWLY_TASKS else "") + (" + ОП" if FLOWLY_OP else ""),
                 data.get("earned_by_bot"), data.get("currency", ""))


async def flowly_close() -> None:
    if _flowly_session is not None and not _flowly_session.closed:
        await _flowly_session.close()


# ---------- Задания Flowly (раздел «Задания», когда своих заданий нет) ----------

FLOWLY_TASKS_CACHE = 60                        # список заданий человека держим минуту
_flowly_tasks_cache: dict[int, tuple[float, list[dict]]] = {}


def flowly_tasks_enabled() -> bool:
    return bool(FLOWLY_API_KEY) and FLOWLY_TASKS


async def flowly_get_tasks(bot: Bot, user_id: int, lang: str | None = None, is_premium: bool = False) -> list[dict]:
    """Невыполненные задания Flowly для человека. Любая ошибка — пустой список (бот работает дальше)."""
    global _flowly_paused_until
    if not flowly_tasks_enabled():
        return []
    now = time.monotonic()
    cached = _flowly_tasks_cache.get(user_id)
    if cached and cached[0] > now:
        return cached[1]
    if _flowly_paused_until > now:
        return []
    body = {"tg_user_id": user_id, "lang": (lang or "ru").split("-")[0],
            "is_premium": bool(is_premium), "offers_limit": 10}
    try:
        status, result = await _flowly_post("offers", body)
    except (aiohttp.ClientError, asyncio.TimeoutError) as e:
        log.warning("Flowly /offers (задания) не ответил: %s", e)
        _flowly_paused_until = now + FLOWLY_PAUSE
        return []
    if status >= 400:
        log.warning("Flowly /offers (задания): HTTP %s %s", status, result)
        if status == 401:
            await _flowly_alert(bot, "⚠️ <b>Flowly: ключ не принят (401).</b>\n\nПроверь FLOWLY_API_KEY в Railway → "
                                     "Variables и что площадка в Flowly активна (не приостановлена). "
                                     "Пока задания Flowly не показываются.")
        return []
    tasks = []
    if result.get("status") == "not_ok":
        tasks = [o for o in result.get("offers") or []
                 if isinstance(o, dict) and o.get("offer_id") is not None and not o.get("subscribed")
                 and str(o.get("link", "")).startswith("http")]
    if len(_flowly_tasks_cache) > 20_000:
        _flowly_tasks_cache.clear()
    _flowly_tasks_cache[user_id] = (now + FLOWLY_TASKS_CACHE, tasks)
    return tasks


def flowly_forget_tasks(user_id: int) -> None:
    _flowly_tasks_cache.pop(user_id, None)


async def flowly_check_offer(user_id: int, offer_id) -> str | None:
    """Выполнено ли задание Flowly: subscribed / not_subscribed / offer_unavailable. None — Flowly не ответил."""
    if not FLOWLY_API_KEY:
        return None
    try:
        status, result = await _flowly_post("check", {"tg_user_id": user_id, "offer_id": offer_id})
    except (aiohttp.ClientError, asyncio.TimeoutError) as e:
        log.warning("Flowly /check не ответил: %s", e)
        return None
    if status in (404, 409):
        return "offer_unavailable"
    if status >= 400:
        log.warning("Flowly /check: HTTP %s %s", status, result)
        return None
    return str(result.get("status") or "") or None


# ============================================================================
# USER_START: Пользователь: роутер, состояния форм, /start, засчитывание друга, оплата Stars.
# ============================================================================

# =====================================================================
# ПОЛЬЗОВАТЕЛЬСКАЯ ЧАСТЬ
# =====================================================================

user_router = Router()
user_router.message.filter(F.chat.type == "private")


class TopupForm(StatesGroup):
    amount = State()


class TaskForm(StatesGroup):
    channel = State()
    bot = State()
    quantity = State()
    confirm = State()


_limit_alerts: dict[int, float] = {}  # чтобы не спамить админу о лимите чаще раза в час


async def gate_message(message: Message, bot: Bot, fresh: bool = False) -> bool:
    """True — доступ есть. Иначе показывает каналы для подписки.
    fresh=True — спросить Flyer заново, без кэша (перед бонусом и выводом: новый шанс показать ОП Flyer)."""
    missing, _ = await check_access(bot, message.from_user.id)
    if missing:
        await message.answer(SUBSCRIBE_TEXT, reply_markup=subscribe_kb(missing))
        return False
    # ОП Flyer (если не пройдена, Flyer сам пришлёт каналы), потом ОП Flowly (каналы пришлёт бот)
    return (await flyer_check(bot, message.from_user, use_cache=not fresh)
            and await flowly_check(bot, message.from_user, use_cache=not fresh))


async def gate_callback(call: CallbackQuery, bot: Bot, fresh: bool = False) -> bool:
    missing, _ = await check_access(bot, call.from_user.id)
    if missing:
        await call.answer("Сначала подпишись на каналы 👇")
        await bot.send_message(call.from_user.id, SUBSCRIBE_TEXT, reply_markup=subscribe_kb(missing))
        return False
    if not (await flyer_check(bot, call.from_user, use_cache=not fresh)
            and await flowly_check(bot, call.from_user, use_cache=not fresh)):
        await call.answer("Сначала подпишись на каналы спонсоров 👇")
        return False
    return True


async def check_farm(bot: Bot, referrer_id: int) -> None:
    """Если у человека за сутки много отсеянных друзей — похоже на ферму, сообщаем админу (раз в сутки)."""
    count = await fraud_referrals(referrer_id, hours=24)
    now = time.monotonic()
    if count < FARM_ALERT_COUNT or now - _farm_alerts.get(referrer_id, -86400.0) < 86400:
        return
    _farm_alerts[referrer_id] = now
    await notify_admins(
        bot,
        f"🚨 Похоже на ферму аккаунтов: у {user_link(await get_user(referrer_id), referrer_id)} за сутки "
        f"{count} друзей с признаками накрутки — им ничего не начислено.\n"
        f"Проверить: /user {referrer_id}\nЗабанить: /ban {referrer_id}",
    )


async def try_credit(bot: Bot, tg_user: TgUser) -> None:
    """Пробует засчитать друга пригласившему. Вызывать только после успешной проверки подписки."""
    await refresh_new_id_cutoff()
    reason = fake_reason(tg_user)
    if reason:
        log.info("Реферал %s не засчитан: %s", tg_user.id, reason)
        return

    result, referrer_id = await credit_referral(tg_user.id, dry_run=True)
    if result == CreditResult.READY and FRAUD_SCORE > 0:
        risk = await assess_user(bot, tg_user.id, tg_user)
        if risk.score >= FRAUD_SCORE:
            await mark_referral_fraud(tg_user.id)
            log.info("Реферал %s отсеян как накрутка (%s): %s", tg_user.id, risk.score, risk.text)
            await safe_send(bot, referrer_id,
                            f"🚫 {user_title(tg_user.username, tg_user.first_name, tg_user.id)} не засчитан: "
                            f"аккаунт похож на накрутку. Если это ошибка — напиши администратору.")
            await check_farm(bot, referrer_id)
            return
    if result == CreditResult.READY:
        result, referrer_id = await credit_referral(tg_user.id)

    if result == CreditResult.CREDITED and referrer_id:
        hold_note = f"\n⏳ Награда станет доступна к выводу через {hold_period()}, если друг не отпишется." \
            if HOLD_HOURS > 0 else ""
        name = user_title(tg_user.username, tg_user.first_name, tg_user.id)
        if REF_TASKS_REQUIRED > 0:
            head = (f"🎉 Твой друг {name} выполнил {REF_TASKS_REQUIRED} "
                    f"{plural(REF_TASKS_REQUIRED, 'задание', 'задания', 'заданий')} и засчитан!")
        else:
            head = f"🎉 По твоей ссылке пришёл новый участник: {name}"
        await safe_send(bot, referrer_id, f"{head}\nНачислено: <b>+{fmt(REF_REWARD)}⭐</b>{hold_note}")
    elif result == CreditResult.LIMIT and referrer_id:
        log.warning("Лимит рефералов в час у %s — возможна накрутка", referrer_id)
        now = time.monotonic()
        if now - _limit_alerts.get(referrer_id, -3600.0) >= 3600:
            _limit_alerts[referrer_id] = now
            await notify_admins(
                bot,
                f"⚠️ Подозрение на накрутку: у <code>{referrer_id}</code> уже "
                f"{MAX_REFS_PER_HOUR} засчитанных рефералов за последний час (это лимит). "
                f"Новые временно не засчитываются.\n"
                f"Проверить: /user {referrer_id}\nЗабанить: /ban {referrer_id}",
            )


# ---------- Чеки на звёзды ----------

_pending_checks: dict[int, str] = {}   # кто открыл чек, но ещё не подписался на каналы: user_id -> код чека


def parse_check_code(args: str | None) -> str | None:
    """Достаёт код из 'chk_ABC123'."""
    if not args or not args.startswith("chk_"):
        return None
    code = args[len("chk_"):]
    return code if code.isalnum() and len(code) <= 32 else None


async def redeem_check(bot: Bot, tg_user: TgUser, code: str) -> None:
    """Активирует чек. Вызывать только после успешной проверки подписки."""
    _pending_checks.pop(tg_user.id, None)
    if tg_user.is_bot:
        return
    result, check = await activate_check(code, tg_user.id)
    if result == CheckResult.OK:
        text_ = f"🧾 <b>Чек активирован!</b>\n\n+{fmt(check.amount)}⭐ уже на твоём балансе 💰"
    elif result == CheckResult.ALREADY:
        text_ = "🧾 Ты уже активировал этот чек — один чек можно забрать только один раз."
    elif result == CheckResult.USED_UP:
        text_ = "😔 Чек закончился — все активации уже забрали."
    elif result == CheckResult.OWN:
        text_ = "🧾 Это твой чек — свой чек активировать нельзя."
    else:
        text_ = "🧾 Чек не найден или уже удалён."
    await safe_send(bot, tg_user.id, text_)


async def redeem_pending_check(bot: Bot, tg_user: TgUser) -> None:
    """После подписки на каналы активирует чек, который человек открыл до подписки."""
    code = _pending_checks.get(tg_user.id)
    if code:
        await redeem_check(bot, tg_user, code)


WELCOME_TEXT = (
    "Привет, {name}! 👋\n\n"
    "⭐ Друзья — <b>+{ref}⭐</b> за каждого\n"
    "🎯 Задания — звёзды за подписки\n"
    "💎 Бонус дня — раз в сутки\n"
    + ("🎮 Игры — играй на звёзды\n" if GAMES_ENABLED else "")
    + "\nНужны подписчики? → «📢 Заказать подписчиков»"
)


# ---------- Общие команды (до всех состояний, чтобы всегда работали) ----------

@user_router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Отменено.", reply_markup=main_menu())


@user_router.message(F.successful_payment)
async def on_successful_payment(message: Message, bot: Bot) -> None:
    payment = message.successful_payment
    if payment.currency != "XTR":
        return
    await register_user(message.from_user, None, was_member=True)
    credited = await credit_payment(message.from_user.id, payment.total_amount, payment.telegram_payment_charge_id)
    if not credited:
        return
    payment_row = await get_payment(payment.telegram_payment_charge_id)
    bonus = payment_row.bonus if payment_row else 0
    bonus_line = f"\n🎁 Бонус: <b>+{fmt(bonus)}⭐</b> на задания" if bonus else ""
    await message.answer(f"✅ Баланс пополнен на <b>{payment.total_amount}⭐</b>{bonus_line}", reply_markup=main_menu())
    await notify_admins(
        bot,
        f"💳 Пополнение +{payment.total_amount}⭐ от "
        f"{user_title(message.from_user.username, message.from_user.first_name, message.from_user.id)} "
        f"(<code>{message.from_user.id}</code>)\n"
        f"Для возврата: <code>/refund {payment.telegram_payment_charge_id}</code>",
    )


@user_router.pre_checkout_query()
async def on_pre_checkout(query: PreCheckoutQuery) -> None:
    ok = query.currency == "XTR" and query.invoice_payload == f"topup:{query.total_amount}"
    user = await get_user(query.from_user.id)
    if user is None or user.is_banned:
        ok = False
    if ok:
        await query.answer(ok=True)
    else:
        await query.answer(ok=False, error_message="Не получилось принять платёж. Открой пополнение в меню ещё раз.")


@user_router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    tg_user = message.from_user
    referrer_id = parse_referrer(command.args)
    check_code = parse_check_code(command.args)
    if referrer_id == tg_user.id:
        referrer_id = None  # себя пригласить нельзя

    missing, verified = await check_access(bot, tg_user.id, use_cache=False)
    already_member = not missing and verified
    user, is_new = await register_user(tg_user, referrer_id, was_member=already_member)

    if is_new and user.referrer_id and REF_TASKS_REQUIRED > 0 and not (already_member and ONLY_NEW_SUBSCRIBERS) \
            and not fake_reason(tg_user):
        await safe_send(
            bot, user.referrer_id,
            f"👋 По твоей ссылке пришёл {user_title(tg_user.username, tg_user.first_name, tg_user.id)}. "
            f"Награда <b>+{fmt(REF_REWARD)}⭐</b> придёт, когда он подпишется на каналы и выполнит "
            f"{REF_TASKS_REQUIRED} {plural(REF_TASKS_REQUIRED, 'задание', 'задания', 'заданий')}.",
        )

    if missing:
        check_note = ""
        if check_code:
            _pending_checks[tg_user.id] = check_code
            check_note = "\n\n🧾 Звёзды по чеку начислятся сразу после проверки подписки."
        await message.answer(SUBSCRIBE_TEXT + check_note, reply_markup=subscribe_kb(missing))
        return
    if not (await flyer_check(bot, tg_user) and await flowly_check(bot, tg_user)):   # ОП спонсоров (Flyer, Flowly)
        if check_code:
            _pending_checks[tg_user.id] = check_code
        return
    if verified:
        await try_credit(bot, tg_user)
    await message.answer(
        WELCOME_TEXT.format(name=escape(tg_user.first_name or "друг"), ref=fmt(REF_REWARD)),
        reply_markup=main_menu(),
    )
    if check_code:
        await redeem_check(bot, tg_user, check_code)
    else:
        await redeem_pending_check(bot, tg_user)


@user_router.message(Command("paysupport"))
async def cmd_paysupport(message: Message) -> None:
    if SUPPORT_CONTACT:
        contact = escape(SUPPORT_CONTACT)
    elif ADMIN_IDS:
        contact = f'<a href="tg://user?id={min(ADMIN_IDS)}">администратору</a>'
    else:
        contact = "администратору бота"
    await message.answer(
        "💬 <b>Поддержка по оплате</b>\n\n"
        f"По вопросам пополнений и возвратов напиши {contact}.\n"
        "Укажи дату платежа и сумму — поможем."
    )


@user_router.message(Command("terms"))
async def cmd_terms(message: Message) -> None:
    rules = ["Звёзды на балансе — внутренняя валюта бота. Их можно потратить на задания"
             + (", игры" if GAMES_ENABLED else "") + " или вывести."]
    if REF_TASKS_REQUIRED:
        rules.append(f"Друг засчитывается, когда подпишется на каналы и выполнит {REF_TASKS_REQUIRED} "
                     f"{plural(REF_TASKS_REQUIRED, 'задание', 'задания', 'заданий')}.")
    if HOLD_HOURS:
        rules.append(f"Если отписаться от канала раньше чем через {hold_period()}, награда спишется.")
    if GAMES_ENABLED:
        rules.append("Игры — на удачу, ставь только то, что не жалко.")
    if WITHDRAW_MIN_REFS:
        rules.append(f"Вывод откроется, когда пригласишь {WITHDRAW_MIN_REFS} "
                     f"{plural(WITHDRAW_MIN_REFS, 'друга', 'друзей', 'друзей')}. Для вывода засчитываются все друзья, "
                     f"пришедшие по твоей ссылке, — даже если они уже были в каналах или не выполнили "
                     f"задания (звёзд за таких не начисляется).")
    rules += ["За ботов, фермы и мультиаккаунты ничего не начисляется, за накрутку — бан без выплаты.",
              "Вывод — по заявке, после проверки администратором"
              + (f", комиссия {WITHDRAW_FEE_PERCENT}%." if WITHDRAW_FEE_PERCENT else "."),
              "🌍 Выводим только пользователям из стран СНГ. Вне СНГ вывод не делаем.",
              "Вопросы по оплате — /paysupport."]
    await message.answer("📜 <b>Правила</b>\n\n" + "\n".join(f"{i}. {r}" for i, r in enumerate(rules, 1)))


# ============================================================================
# GAMES_RULES: Игры: таблицы выигрышей и правила (какие игры есть и сколько платят).
# ============================================================================

# =====================================================================
# ИГРЫ: таблицы выигрышей
# Кубик бросает сам Telegram (sendDice) — ни игрок, ни бот не могут подкрутить результат.
# Множитель ×1.5 = игроку возвращается ставка × 1.5 (ставка уже внутри).
# =====================================================================

SLOT_SYMBOLS = ("BAR", "🍇", "🍋", "7️⃣")
SLOT_SEVEN = 3


def slot_reels(value: int) -> tuple[int, int, int]:
    """Значение слота 1..64 -> три барабана слева направо (номера в SLOT_SYMBOLS)."""
    v = value - 1
    return v & 3, (v >> 2) & 3, (v >> 4) & 3


def slot_multiplier(value: int) -> int:
    reels = slot_reels(value)
    if reels.count(SLOT_SEVEN) == 3:
        return 2000                    # 7️⃣7️⃣7️⃣
    if reels[0] == reels[1] == reels[2]:
        return 600                     # три одинаковых
    if reels.count(SLOT_SEVEN) == 2:
        return 200                     # два 7️⃣
    return 0


@dataclass(frozen=True)
class Game:
    key: str
    emoji: str                 # какой кубик бросает Telegram
    title: str
    action: str                # текст кнопки: «Крутить» / «Бросить»
    intro: str
    rules: str
    values: int                # Telegram выдаёт число от 1 до values
    payouts: dict[int, int]    # выпавшее число -> множитель в сотых (150 = ×1.5)
    delay: float               # сколько секунд идёт анимация


GAMES: dict[str, Game] = {
    "slots": Game(
        "slots", "🎰", "Слоты", "Крутить", "🎰 Крути барабаны и собирай выигрышную комбинацию",
        "7️⃣7️⃣7️⃣ — ×20\nТри одинаковых — ×6\nДва 7️⃣ — ×2",
        64, {v: slot_multiplier(v) for v in range(1, 65) if slot_multiplier(v)}, 2.2,
    ),
    "dice": Game(
        "dice", "🎲", "Кости", "Бросить", "🎲 Бросай кубик: выигрывают 4, 5 и 6",
        "6 — ×2.5\n5 — ×1.7\n4 — ×1.1", 6, {6: 250, 5: 170, 4: 110}, 3.5,
    ),
    "basket": Game(
        "basket", "🏀", "Баскетбол", "Бросить", "🏀 Попади мячом в кольцо",
        "Попадание в кольцо — ×2.2", 5, {4: 220, 5: 220}, 4.0,
    ),
    "bowling": Game(
        "bowling", "🎳", "Боулинг", "Бросить", "🎳 Сбей все кегли одним броском",
        "Страйк — ×5", 6, {6: 500}, 3.5,
    ),
}
GAME_WAIT_FACTOR = 1.0   # 0 — не ждать анимацию (для тестов)


def game_rtp(game: Game) -> float:
    """Сколько процентов ставок в среднем возвращается игрокам."""
    return sum(game.payouts.values()) / game.values


GAME_MAX_RTP = 90   # игра не может возвращать игрокам больше 90% ставок — запас, чтобы бот был в плюсе

for _game in GAMES.values():
    if game_rtp(_game) > GAME_MAX_RTP:
        raise SystemExit(f"❌ Игра «{_game.title}» возвращает игрокам {game_rtp(_game):.1f}% ставок, "
                         f"а можно не больше {GAME_MAX_RTP}%. Уменьши множители.")


# ============================================================================
# ADMIN_CARDS: Карточки для админов: задание на модерации и заявка на вывод.
# ============================================================================

def moderation_card(task: Task, owner: User | None) -> tuple[str, InlineKeyboardMarkup]:
    text_ = (
        f"🛂 <b>Задание #{task.id} на модерации</b>\n\n"
        f"Тип: {task_kind_name(task.kind)}\n"
        f"Цель: <a href=\"{escape(task.url)}\">{escape(task.title)}</a>\n"
        f"Количество: {task.quantity}\n"
        f"Оплачено: {fmt(task.quantity * task.price)}⭐\n"
        f"Заказчик: {user_link(owner, task.owner_id)}"
    )
    return text_, kb([btn("✅ Одобрить", f"mod_ok:{task.id}", style="success"),
                      btn("❌ Отклонить", f"mod_no:{task.id}", style="danger")])
async def send_moderation_card(bot: Bot, task: Task) -> None:
    text_, markup = moderation_card(task, await get_user(task.owner_id))
    await notify_admins(bot, text_, reply_markup=markup)
async def withdrawal_card(withdrawal: Withdrawal, bot: Bot) -> tuple[str, InlineKeyboardMarkup]:
    risk = await assess_user(bot, withdrawal.user_id)
    user = await get_user(withdrawal.user_id)
    stats = await get_user_stats(withdrawal.user_id)
    wallet = await get_wallet(withdrawal.user_id)
    async with Session() as session:
        topups = int(await session.scalar(select(func.coalesce(func.sum(Payment.amount), 0)).where(
            Payment.user_id == withdrawal.user_id, Payment.refunded.is_(False))) or 0)
    registered = f"{user.created_at:%Y-%m-%d}" if user else "?"
    text_ = (
        f"💸 <b>Заявка на вывод #{withdrawal.id}</b>\n\n"
        f"Пользователь: {user_link(user, withdrawal.user_id)}\n"
        f"Сумма: <b>{fmt(withdrawal.amount)}⭐</b> (комиссия бота {fmt(withdrawal.fee)}⭐)\n\n"
        f"Зарегистрирован: {registered}\n"
        f"Засчитано друзей: {stats.invited_counted if stats else 0}"
        f" (отсеяно как накрутка: {stats.invited_fraud if stats else 0})\n"
        f"🛡 Риск накрутки: {risk.score}/100 — {escape(risk.text)}\n"
        f"Выполнено заданий: {stats.tasks_done if stats else 0}\n"
        f"Пополнял: {topups}⭐\n"
        f"Остаток на балансе: {fmt(wallet.balance)}⭐ (на проверке {fmt(wallet.hold)}⭐)\n\n"
        "Проверь, нет ли накрутки, отправь звёзды или подарок вручную и нажми «Выплачено»."
    )
    return text_, kb([btn("✅ Выплачено", f"wd_ok:{withdrawal.id}", style="success"),
                      btn("❌ Отклонить", f"wd_no:{withdrawal.id}", style="danger")])
async def send_withdrawal_card(bot: Bot, withdrawal: Withdrawal) -> None:
    text_, markup = await withdrawal_card(withdrawal, bot)
    await notify_admins(bot, text_, reply_markup=markup)


# ============================================================================
# ADMIN_MAIN: Админка: роутер, меню админки, статистика, экономика, модерация заданий.
# ============================================================================

# =====================================================================
# АДМИН-ПАНЕЛЬ
# =====================================================================

admin_router = Router()
admin_router.message.filter(F.chat.type == "private", F.from_user.id.in_(ADMIN_IDS))
admin_router.callback_query.filter(F.from_user.id.in_(ADMIN_IDS))


class Broadcast(StatesGroup):
    waiting_message = State()
    confirm = State()


async def admin_menu_kb() -> InlineKeyboardMarkup:
    stats = await get_global_stats()
    wd_count = len(await pending_withdrawals(100))
    return kb(
        [btn("📈 Статистика", "adm_stats"), btn("📣 Рассылка", "adm_broadcast")],
        [btn(f"🛂 Модерация ({stats.moderation_tasks})", "adm_mod"), btn(f"💸 Выводы ({wd_count})", "adm_wd")],
        [btn("📢 Каналы ОП", "adm_channels"), btn("💰 Балансы", "adm_money")],
        [btn("📄 Выгрузка CSV", "adm_export"), btn("🚫 Бан / разбан", "adm_ban")],
        [btn("📊 Экономика", "adm_econ", style="success"), btn("✨ Премиум-эмодзи", "adm_emoji")],
        [btn("🧾 Чеки", "adm_checks"), btn("⚡ Скорость бота", "adm_ping")],
        [btn("🛡 Фильтры друзей", "adm_filters"), btn("🎮 Рассылка про игры", "adm_games_news")],
    )


@admin_router.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("🛠 <b>Админ-панель</b>", reply_markup=await admin_menu_kb())


@admin_router.message(Command("cancel"))
async def cmd_admin_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Отменено.", reply_markup=main_menu())


@admin_router.callback_query(F.data == "adm_stats")
async def adm_stats(call: CallbackQuery, bot: Bot) -> None:
    s = await get_global_stats()
    top = await get_top(5)
    top_lines = "\n".join(
        f"{i}. {user_title(u.username, u.first_name, u.id)} <code>{u.id}</code> — {u.points}"
        for i, u in enumerate(top, start=1)
    ) or "пусто"
    await call.answer()
    await bot.send_message(
        call.from_user.id,
        "📈 <b>Общая статистика</b>\n\n"
        f"Пользователей всего: <b>{s.users_total}</b>\n"
        f"Новых за 24 часа: <b>{s.users_today}</b>\n"
        f"Засчитанных рефералов: <b>{s.referrals_counted}</b>\n"
        f"Ждут условий (подписка, задания): <b>{s.referrals_pending}</b>\n"
        f"Отсеяно как накрутка: <b>{s.referrals_fraud}</b>\n"
        f"Забанено: <b>{s.banned}</b>\n\n"
        "💰 <b>Деньги</b>\n"
        f"Пополнено пользователями: <b>{s.topups}⭐</b>\n"
        f"На балансах у пользователей: <b>{fmt(s.balances)}⭐</b> (это твой долг, если всё выведут)\n"
        f"Ждут вывода: <b>{fmt(s.pending_withdrawals)}⭐</b>\n"
        f"Выплачено: <b>{fmt(s.paid_withdrawals)}⭐</b>\n"
        f"Итог: <b>{signed((await get_economy()).profit)}⭐</b> — подробно в «📊 Экономика»\n\n"
        f"🎯 Активных заданий: {s.active_tasks}, на модерации: {s.moderation_tasks}\n\n"
        f"🎮 <b>Игры</b>\n"
        f"Сыграно: <b>{s.games_rounds}</b>, ставок на <b>{fmt(s.games_bets)}⭐</b>\n"
        f"Выиграли игроки: <b>{fmt(s.games_payouts)}⭐</b>, доход бота: <b>{fmt(s.games_bets - s.games_payouts)}⭐</b>\n"
        f"Отдача: " + ", ".join(f"{g.title.lower()} {game_rtp(g):.0f}%" for g in GAMES.values()) + "\n\n"
        f"🏆 Топ-5 рефоводов:\n{top_lines}",
    )


# ---------- Экономика ----------

def signed(cents: int) -> str:
    return f"+{fmt(cents)}" if cents >= 0 else fmt(cents)


def economy_text(e: Economy, checks: int = 0, flyer: int = 0) -> str:
    verdict = (f"✅ <b>Бот в плюсе на {fmt(e.profit)}⭐</b>" if e.profit >= 0
               else f"⚠️ <b>Бот в минусе на {fmt(-e.profit)}⭐</b>")
    rtps = [game_rtp(g) for g in GAMES.values()]
    ref_note = ""
    if REF_REWARD > ref_margin():
        ref_note = (f"\n⚠️ Награда за друга ({fmt(REF_REWARD)}⭐) больше, чем бот зарабатывает на его заданиях "
                    f"({fmt(ref_margin())}⭐) — каждый друг в минус.")
    return (
        "📊 <b>Экономика бота</b>\n\n"
        "<b>Реальные звёзды</b>\n"
        f"Пополнили пользователи: {fmt(e.topups)}⭐\n"
        f"Выплачено пользователям: {fmt(e.paid)}⭐\n"
        f"Осталось у бота: <b>{fmt(e.reserve)}⭐</b>\n\n"
        "<b>Бот должен пользователям</b>\n"
        f"На балансах: {fmt(e.balances)}⭐\n"
        f"Ждут вывода: {fmt(e.pending)}⭐\n"
        f"Оплаченные, но не выполненные задания: {fmt(e.task_budgets)}⭐\n"
        f"Всего долг: <b>{fmt(e.debt)}⭐</b>\n\n"
        f"{verdict}\n<i>Это остаток у бота минус долг: столько останется, даже если все выведут всё.</i>\n\n"
        "<b>Откуда плюс и минус</b>\n"
        f"Комиссия с заданий: {signed(e.task_margin)}⭐\n"
        f"Игры: {signed(e.games)}⭐\n"
        f"Комиссия за вывод: {signed(e.fees)}⭐\n"
        f"Награды за друзей: {signed(-e.ref_rewards)}⭐\n"
        f"Бонусы дня: {signed(-e.bonuses)}⭐\n"
        + (f"Бонусы к пополнениям (ушли в задания): {signed(-e.topup_bonus_spent)}⭐ "
           f"(выдано всего {fmt(e.topup_bonus_given)}⭐)\n" if e.topup_bonus_given or e.topup_bonus_spent else "")
        + (f"Чеки: {signed(-checks)}⭐\n" if checks else "")
        + (f"Задания спонсоров Flyer/Flowly (сервисы платят тебе отдельно): {signed(-flyer)}⭐\n" if flyer else "")
        + f"Ручные начисления и прочее: {signed(e.other + checks + flyer)}⭐\n\n"
        "<b>Настройки</b>\n"
        f"Подписчик: заказчик платит {fmt(SUB_TASK_PRICE)}⭐, исполнитель получает {fmt(SUB_TASK_REWARD)}⭐\n"
        f"Запуск бота: {fmt(BOT_TASK_PRICE)}⭐ → {fmt(BOT_TASK_REWARD)}⭐\n"
        + (f"Друг: +{fmt(REF_REWARD)}⭐ после {REF_TASKS_REQUIRED} заданий "
           f"(бот на них зарабатывает от {fmt(ref_margin())}⭐)\n" if REF_TASKS_REQUIRED > 0
           else f"Друг: +{fmt(REF_REWARD)}⭐ сразу, без заданий (бот на нём не зарабатывает)\n")
        + f"Бонус дня: {fmt(BONUS_REWARD)}⭐ · комиссия за вывод: {WITHDRAW_FEE_PERCENT}%\n"
        f"Бонус к пополнению: "
        + (", ".join(f"от {m}⭐ +{p}%" for m, p in TOPUP_BONUS) + " (только на задания)\n" if TOPUP_BONUS
           else "выключен\n")
        + f"Игры возвращают игрокам {min(rtps):.0f}–{max(rtps):.0f}% ставок"
        f"{ref_note}"
    )


@admin_router.callback_query(F.data == "adm_ping")
async def adm_ping(call: CallbackQuery, bot: Bot) -> None:
    await call.answer("Замеряю…")
    await bot.send_message(call.from_user.id, await measure_speed(bot))


@admin_router.message(Command("ping"))
async def cmd_ping(message: Message, bot: Bot) -> None:
    await message.answer(await measure_speed(bot))


@admin_router.callback_query(F.data == "adm_econ")
async def adm_economy(call: CallbackQuery, bot: Bot) -> None:
    await call.answer()
    await bot.send_message(call.from_user.id, economy_text(await get_economy(), await checks_total(), await flyer_tasks_total()))


@admin_router.message(Command("economy"))
async def cmd_economy(message: Message) -> None:
    await message.answer(economy_text(await get_economy(), await checks_total(), await flyer_tasks_total()))


# ---------- Модерация заданий ----------


@admin_router.callback_query(F.data == "adm_mod")
async def adm_moderation(call: CallbackQuery, bot: Bot) -> None:
    await call.answer()
    tasks = await tasks_on_moderation()
    if not tasks:
        await bot.send_message(call.from_user.id, "🛂 Заданий на модерации нет.")
        return
    for task in tasks:
        text_, markup = moderation_card(task, await get_user(task.owner_id))
        await bot.send_message(call.from_user.id, text_, reply_markup=markup)


@admin_router.callback_query(F.data.startswith("mod_ok:"))
async def adm_mod_approve(call: CallbackQuery, bot: Bot) -> None:
    task_id = cb_int(call.data) or 0
    if not await change_task_status(task_id, T_ACTIVE, (T_MODERATION,)):
        await call.answer("Уже обработано")
        return
    task = await get_task(task_id)
    await call.answer("Одобрено")
    await edit_or_send(call, bot, f"✅ Задание #{task_id} одобрено и запущено.")
    await safe_send(bot, task.owner_id, f"🔥 Задание #{task_id} «{escape(task.title)}» прошло модерацию и запущено!")


@admin_router.callback_query(F.data.startswith("mod_no:"))
async def adm_mod_reject(call: CallbackQuery, bot: Bot) -> None:
    result = await stop_task_with_refund(cb_int(call.data) or 0, reject=True)
    if result is None:
        await call.answer("Уже обработано")
        return
    task, refund = result
    await call.answer("Отклонено")
    await edit_or_send(call, bot, f"❌ Задание #{task.id} отклонено, заказчику вернули {fmt(refund)}⭐.")
    await safe_send(bot, task.owner_id, f"⚠️ Задание #{task.id} «{escape(task.title)}» отклонено модерацией. "
                                        f"На баланс вернули {fmt(refund)}⭐.")


# ============================================================================
# ADMIN_WITHDRAW: Админка: заявки на вывод и канал выплат.
# ============================================================================

# ---------- Заявки на вывод ----------


@admin_router.callback_query(F.data == "adm_wd")
async def adm_withdrawals(call: CallbackQuery, bot: Bot) -> None:
    await call.answer()
    items = await pending_withdrawals()
    if not items:
        await bot.send_message(call.from_user.id, "💸 Заявок на вывод нет.")
        return
    for withdrawal in items:
        text_, markup = await withdrawal_card(withdrawal, bot)
        await bot.send_message(call.from_user.id, text_, reply_markup=markup)


# ---------- Канал выплат ----------

PAYOUTS_ADMIN_HINT = ("Добавь бота в канал выплат ({channel}) администратором с правом «Публикация сообщений» — "
                      "тогда каждая подтверждённая выплата будет появляться там автоматически.")


def payout_post_text(withdrawal: Withdrawal, user: User | None) -> str:
    if user is not None and user.username:
        who = f"@{escape(user.username)}"
    else:
        who = escape((user.first_name if user else None) or "Пользователь")
    return (
        f"✅ Заявка #{withdrawal.id}\n\n"
        f"👤 {who} | {withdrawal.user_id}\n"
        f"💫 Сумма: {fmt(withdrawal.amount)} ⭐\n\n"
        f"🔄 Статус: Выплачено ✅"
    )


async def post_payout(bot: Bot, withdrawal: Withdrawal) -> str | None:
    """Публикует подтверждённую выплату в канал выплат. Возвращает текст ошибки или None."""
    if PAYOUTS_CHAT is None:
        return None
    try:
        await bot.send_message(PAYOUTS_CHAT, payout_post_text(withdrawal, await get_user(withdrawal.user_id)))
    except TelegramAPIError as e:
        log.warning("Не удалось опубликовать выплату #%s в %s: %s", withdrawal.id, PAYOUTS_CHAT, e)
        return str(e)
    return None


async def can_post_payouts(bot: Bot) -> bool | None:
    """True — бот может постить в канал выплат, False — нет, None — Telegram сейчас не ответил."""
    try:
        me = await bot.me()
        member = await bot.get_chat_member(PAYOUTS_CHAT, me.id)
    except (TelegramBadRequest, TelegramForbiddenError):
        return False
    except TelegramAPIError:
        return None
    return member.status == ChatMemberStatus.ADMINISTRATOR and getattr(member, "can_post_messages", None) is not False


@admin_router.callback_query(F.data.startswith("wd_ok:"))
async def adm_wd_paid(call: CallbackQuery, bot: Bot) -> None:
    withdrawal = await process_withdrawal(cb_int(call.data) or 0, approve=True)
    if withdrawal is None:
        await call.answer("Уже обработано")
        return
    await call.answer("Отмечено как выплачено")
    await safe_send(bot, withdrawal.user_id,
                    f"🎉 Заявка #{withdrawal.id} выполнена: <b>{fmt(withdrawal.amount)}⭐</b> отправлены!")
    error = await post_payout(bot, withdrawal)
    note = " Пост в канале выплат ✅" if PAYOUTS_CHAT is not None and error is None else ""
    await edit_or_send(call, bot, f"✅ Заявка #{withdrawal.id} на {fmt(withdrawal.amount)}⭐ выплачена.{note}")
    if error:
        await bot.send_message(
            call.from_user.id,
            f"⚠️ Пост о выплате #{withdrawal.id} в канал не отправлен: <code>{escape(error)}</code>\n\n"
            + PAYOUTS_ADMIN_HINT.format(channel=escape(PAYOUTS_CHANNEL)),
        )


@admin_router.callback_query(F.data.startswith("wd_no:"))
async def adm_wd_reject(call: CallbackQuery, bot: Bot) -> None:
    withdrawal = await process_withdrawal(cb_int(call.data) or 0, approve=False)
    if withdrawal is None:
        await call.answer("Уже обработано")
        return
    await call.answer("Отклонено")
    back = fmt(withdrawal.amount + withdrawal.fee)
    await edit_or_send(call, bot, f"❌ Заявка #{withdrawal.id} отклонена, {back}⭐ вернули на баланс.")
    await safe_send(bot, withdrawal.user_id, f"Заявка #{withdrawal.id} отклонена, {back}⭐ вернулись на баланс.")


# ============================================================================
# TASK_VIEW: Показ заданий исполнителю: поиск следующего задания и карточка задания.
# ============================================================================

async def find_next_task(bot: Bot, user_id: int) -> Task | None:
    """Ищет задание для пользователя. Каналы, где он уже подписан, пропускаем — за них не платим."""
    for _ in range(15):
        task = await next_task_for(user_id)
        if task is None:
            return None
        if task.kind == "channel":
            status = await member_status(bot, task.chat_id, user_id)
            if status is None:
                if await bot_is_admin(bot, task.chat_id) is not False:
                    return None  # временный сбой Telegram — задания покажем чуть позже
                # Бота убрали из админов канала — задание на паузу, заказчику сообщение
                if await change_task_status(task.id, T_PAUSED, (T_ACTIVE,)):
                    await safe_send(
                        bot, task.owner_id,
                        f"⏸ Задание #{task.id} на паузе: бот больше не может проверять подписчиков "
                        f"канала «{escape(task.title)}». Верни бота в админы канала и нажми "
                        f"«Продолжить» в «Мои задания».",
                    )
                continue
            if status:
                await skip_task(task.id, user_id)
                continue
        return task
    return None
def task_card(task: Task) -> tuple[str, InlineKeyboardMarkup]:
    if task.kind == "channel":
        hold = f"\n<i>Не отписывайся {hold_period()}, иначе награда спишется.</i>" if HOLD_HOURS > 0 else ""
        text_ = (
            f"🎯 Подпишись на <b>«{escape(task.title)}»</b> и нажми «Проверить»\n"
            f"Награда: <b>+{fmt(task.reward)}⭐</b>{hold}"
        )
        markup = kb(
            [btn("🔗 Открыть канал", url=task.url, style="primary"), btn("✅ Проверить", f"tdone:{task.id}", style="success")],
            [btn("⏭ Пропустить", f"tskip:{task.id}", style="danger")],
        )
    else:
        text_ = (
            f"🎯 Запусти бота <b>{escape(task.title)}</b> и перешли сюда любое его сообщение\n"
            f"Награда: <b>+{fmt(task.reward)}⭐</b>"
        )
        markup = kb(
            [btn("🔗 Открыть бота", url=task.url, style="primary")],
            [btn("⏭ Пропустить", f"tskip:{task.id}", style="danger")],
        )
    return text_, markup
# Задания Flyer: что сейчас показано человеку и что он пропустил (в памяти)
flyer_shown: dict[int, dict] = {}
flyer_skipped: dict[int, set[str]] = {}


def flyer_task_title(task: dict) -> str:
    kind = str(task.get("task") or task.get("type") or "").lower()
    name = task.get("name") or task.get("title") or ""
    if "bot" in kind or "бот" in kind:
        action = "Запусти бота"
    elif "boost" in kind or "голос" in kind:
        action = "Проголосуй за канал"
    elif kind and "sub" not in kind and "channel" not in kind and "подпис" not in kind:
        action = "Выполни задание"
    else:
        action = "Подпишись на канал"
    return f"{action} <b>{escape(str(name))}</b>" if name else action


async def flyer_task_card(bot: Bot, user_id: int) -> tuple[str, InlineKeyboardMarkup] | None:
    skipped = flyer_skipped.get(user_id, set())
    tasks = [t for t in await flyer_get_tasks(bot, user_id) if t["signature"] not in skipped]
    if not tasks:
        return None
    task = tasks[0]
    flyer_shown[user_id] = task
    links = [link for link in (task.get("links") or []) if isinstance(link, str) and link.startswith("http")]
    if not links and isinstance(task.get("link"), str):
        links = [task["link"]]
    text_ = (
        f"🎯 Задание от спонсора: {flyer_task_title(task)}, потом нажми «Проверить»\n"
        f"Награда: <b>+{fmt(FLYER_TASK_REWARD)}⭐</b>\n"
        "<i>Не отписывайся, иначе задание не засчитается.</i>"
    )
    rows = [[btn("🔗 Перейти" if len(links) == 1 else f"🔗 Ссылка {i}", url=link, style="primary")]
            for i, link in enumerate(links[:3], start=1)]
    rows.append([btn("✅ Проверить", "fdone", style="success"), btn("⏭ Пропустить", "fskip", style="danger")])
    return text_, kb(*rows)


# Задания Flowly: что сейчас показано человеку и что он пропустил (в памяти)
flowly_shown: dict[int, dict] = {}
flowly_skipped: dict[int, set[str]] = {}


def flowly_sig(offer: dict) -> str:
    return f"flowly:{offer.get('offer_id')}"   # хранится в той же таблице, что и задания Flyer


async def flowly_task_card(bot: Bot, user_id: int, tg_user: TgUser | None = None) -> tuple[str, InlineKeyboardMarkup] | None:
    if not flowly_tasks_enabled():
        return None
    lang = tg_user.language_code if tg_user else None
    premium = bool(tg_user.is_premium) if tg_user else False
    offers = await flowly_get_tasks(bot, user_id, lang, premium)
    if not offers:
        return None
    skipped = flowly_skipped.get(user_id, set())
    done = await done_task_signatures(user_id, "flowly:")
    offers = [o for o in offers if flowly_sig(o) not in skipped and flowly_sig(o) not in done]
    if not offers:
        return None
    offer = offers[0]
    flowly_shown[user_id] = offer
    name = escape(str(offer.get("name") or "")[:60])
    kind = offer.get("type")
    if kind == "bot":
        action, button = f"Запусти бота <b>{name}</b>" if name else "Запусти бота", "🤖 Открыть бота"
    elif kind == "resource":
        action, button = f"Перейди на <b>{name}</b>" if name else "Перейди по ссылке", "🔗 Перейти"
    else:
        action, button = f"Подпишись на <b>{name}</b>" if name else "Подпишись на канал", "📢 Открыть канал"
    text_ = (
        f"🎯 Задание от спонсора: {action}, потом нажми «Проверить»\n"
        f"Награда: <b>+{fmt(FLOWLY_TASK_REWARD)}⭐</b>\n"
        "<i>Не отписывайся, иначе задание не засчитается.</i>"
    )
    markup = kb(
        [btn(button, url=offer["link"], style="primary")],
        [btn("✅ Проверить", "wdone", style="success"), btn("⏭ Пропустить", "wskip", style="danger")],
    )
    return text_, markup


async def show_task(bot: Bot, user_id: int, call: CallbackQuery | None = None, prefix: str = "",
                    tg_user: TgUser | None = None) -> None:
    task = await find_next_task(bot, user_id)
    flyer_card = await flyer_task_card(bot, user_id) if task is None else None
    if task is None and flyer_card is None:
        flyer_card = await flowly_task_card(bot, user_id, tg_user or (call.from_user if call else None))
    if task is None and flyer_card is not None:
        text_, markup = prefix + flyer_card[0], flyer_card[1]
    elif task is None:
        text_, markup = prefix + "🎯 Новых заданий пока нет — загляни чуть позже!", None
    else:
        text_, markup = task_card(task)
        text_ = prefix + text_
        _task_shown[user_id] = (task.id, time.monotonic())
    if call is not None:
        await edit_or_send(call, bot, text_, markup)
    else:
        await bot.send_message(user_id, text_, reply_markup=markup)


# ============================================================================
# USER_MENU: Пользователь: экраны меню (заработать, статистика, топ, задания, бонус, вывод).
# ============================================================================

# ---------- Главное меню ----------

REF_LIST_LIMIT = 10   # сколько последних друзей показывать на экране «Заработать»

@user_router.message(menu_button(BTN_EARN, OLD_BTN_LINK))
@user_router.message(Command("link"))
async def earn_screen(message: Message, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    if not await gate_message(message, bot):
        return
    await register_user(message.from_user, None, was_member=True)
    user_id = message.from_user.id
    link = await ref_link(bot, user_id)
    stats = await get_user_stats(user_id)
    wallet = await get_wallet(user_id)
    friends = await referral_list(user_id, REF_LIST_LIMIT)

    if REF_TASKS_REQUIRED > 0:
        condition = (f"└ И выполнить {REF_TASKS_REQUIRED} "
                     f"{plural(REF_TASKS_REQUIRED, 'задание', 'задания', 'заданий')} от спонсоров")
    else:
        condition = "└ И подписаться на каналы"
    lines = [
        "Зарабатывай звёзды, приглашая друзей по своей реферальной ссылке 🔗\n",
        f"├ За приглашённого друга — {fmt(REF_REWARD)} ⭐",
        "├ Друг должен перейти по твоей ссылке",
        condition,
        f"\n🔗 Твоя ссылка:\n{link}\n",
        f"👥 Всего приглашено: {stats.invited_total}",
        f"✅ Засчитано: {stats.invited_counted}\n",
    ]
    if friends:
        lines.append("👥 Кто пришёл по твоей ссылке:")
        for i, (friend, done) in enumerate(friends):
            branch = "└" if i == len(friends) - 1 and stats.invited_total <= len(friends) else "├"
            lines.append(f"{branch} {user_title(friend.username, friend.first_name, friend.id)} — "
                         f"{done} {plural(done, 'задание', 'задания', 'заданий')}")
        if stats.invited_total > len(friends):
            lines.append(f"└ …и ещё {stats.invited_total - len(friends)}")
    else:
        lines.append("👥 По твоей ссылке пока никто не пришёл — отправь её друзьям 👇")
    lines += [
        f"\n💰 Баланс: {fmt(wallet.balance)} ⭐\n",
        "⚠️ Награда начисляется только после успешной проверки выполненных заданий.",
    ]
    await message.answer(
        "\n".join(lines),
        reply_markup=kb(
            [btn("🔗 Отправить ссылку друзьям", url=share_url(link), style="success")],
            [btn("📋 Копировать ссылку", copy=link, style="primary")],
        ),
    )


@user_router.message(menu_button(OLD_BTN_STATS))
@user_router.message(Command("stats"))
async def my_stats(message: Message, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    if not await gate_message(message, bot):
        return
    await register_user(message.from_user, None, was_member=True)
    stats = await get_user_stats(message.from_user.id)
    wallet = await get_wallet(message.from_user.id)
    await message.answer(
        "📊 <b>Твоя статистика</b>\n\n"
        f"Баланс: <b>{fmt(wallet.balance)}⭐</b>\n"
        f"Засчитано друзей: <b>{stats.invited_counted}</b> (перешли по ссылке: {stats.invited_total}, "
        f"ещё выполняют условия: {stats.invited_waiting})\n"
        f"Выполнено заданий: {stats.tasks_done}\n"
        f"Место в топе: {f'#{stats.rank}' if stats.rank else 'пока нет'}",
        reply_markup=tops_kb(),
    )


TOP_KINDS = {
    "bal": "💰 Топ по балансу",
    "ref": "👥 Топ по рефералам",
    "earn": "🏆 Топ по заработку",
}
TOP_TABS = {"bal": "💰 Баланс", "ref": "👥 Рефералы", "earn": "🏆 Заработок"}


def tops_kb() -> InlineKeyboardMarkup:
    """Кнопки входа в топы (на экранах «Информация» и «Статистика»)."""
    return kb([btn(TOP_KINDS["bal"], "top:bal")],
              [btn(TOP_KINDS["ref"], "top:ref"), btn(TOP_KINDS["earn"], "top:earn")])


def top_tabs_kb(active: str) -> InlineKeyboardMarkup:
    """Вкладки внутри топа: активная помечена ✓, внизу «Назад»."""
    return kb([btn(f"{title} ✓" if kind == active else title, f"top:{kind}") for kind, title in TOP_TABS.items()],
              [btn("← Назад", "top_back")])


def _top_value(kind: str, value: int) -> str:
    if kind == "ref":
        return f"{value} {plural(value, 'друг', 'друга', 'друзей')}"
    stars = str(value // 100) if value % 100 == 0 else f"{value / 100:.2f}"   # 353 или 220.40, как на скрине
    return f"{stars} ⭐"


async def top_text(kind: str, user_id: int) -> str:
    medals = {1: "🥇", 2: "🥈", 3: "🥉"}
    if kind == "bal":
        rows = [(u, u.balance) for u in await get_top_balance(10)]
    elif kind == "earn":
        rows = list(await get_top_earnings(10))
    else:
        kind = "ref"
        rows = [(u, u.points) for u in await get_top(10)]
    lines = [f"<b>{TOP_KINDS[kind]}</b>", ""]
    if rows:
        lines += [f"{medals.get(i, f'{i}.')} {user_title(u.username, u.first_name, u.id)} — {_top_value(kind, value)}"
                  for i, (u, value) in enumerate(rows, start=1)]
    else:
        lines.append("Пока пусто — стань первым!")
    place, mine = await top_place(kind, user_id)
    lines.append(f"\n🎉 Ты на {place} месте — {_top_value(kind, mine)}")
    return "\n".join(lines)


@user_router.message(menu_button(OLD_BTN_TOP))
@user_router.message(Command("top"))
async def top_referrers(message: Message, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    if not await gate_message(message, bot):
        return
    await message.answer(await top_text("ref", message.from_user.id), reply_markup=top_tabs_kb("ref"))


@user_router.callback_query(F.data == "top")
@user_router.callback_query(F.data.startswith("top:"))
async def top_callback(call: CallbackQuery, bot: Bot) -> None:
    await call.answer()
    kind = (call.data or "").partition(":")[2] or "ref"
    if kind not in TOP_KINDS:
        kind = "ref"
    text_ = await top_text(kind, call.from_user.id)
    if call.data == "top":   # старая кнопка — новым сообщением
        await bot.send_message(call.from_user.id, text_, reply_markup=top_tabs_kb(kind))
    else:
        await edit_or_send(call, bot, text_, top_tabs_kb(kind))


@user_router.message(menu_button(BTN_TASKS))
@user_router.message(Command("tasks"))
async def tasks_screen(message: Message, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    if not await gate_message(message, bot):
        return
    await register_user(message.from_user, None, was_member=True)
    await show_task(bot, message.from_user.id, tg_user=message.from_user)


@user_router.message(menu_button(BTN_BONUS))
@user_router.message(Command("bonus"))
async def bonus_screen(message: Message, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    if not await gate_message(message, bot, fresh=True):
        return
    await register_user(message.from_user, None, was_member=True)
    if BONUS_REWARD <= 0:
        await message.answer("💎 Ежедневный бонус сейчас выключен.")
        return
    link = await ref_link(bot, message.from_user.id)
    await message.answer(
        f"💎 <b>Бонус дня: +{fmt(BONUS_REWARD)}⭐</b>\n\n"
        f"Добавь ссылку в «О себе» в профиле и забирай раз в сутки:\n"
        f"<code>{link}</code>",
        reply_markup=kb(
            [btn("📋 Копировать ссылку", copy=link, style="primary")],
            [btn("🎁 Забрать бонус", "bonus_claim", style="success")],
        ),
    )


def withdraw_lock_alert(have: int, missing: int) -> str:
    """Окошко, когда звёзд на вывод хватает, а друзей меньше, чем нужно."""
    return (f"❗ Тебе осталось пригласить {missing} {plural(missing, 'друга', 'друзей', 'друзей')}!\n\n"
            f"👥 Пригласи {'его' if missing == 1 else 'их'} чтобы разблокировать вывод!\n\n"
            f"Друзей засчитано: {have}")


async def withdraw_view(bot: Bot, user_id: int) -> tuple[str, InlineKeyboardMarkup]:
    wallet = await get_wallet(user_id)
    hold_line = f"\n🔒 На проверке: {fmt(wallet.hold)}⭐ (станут доступны после {hold_period()})" if wallet.hold else ""
    options = [btn(f"{amount}⭐", f"wd:{amount}", style="success") for amount in WITHDRAW_OPTIONS]
    fee_line = ""
    if WITHDRAW_FEE_PERCENT:
        example = WITHDRAW_OPTIONS[0] * 100 if WITHDRAW_OPTIONS else 1500
        fee_line = (f"Комиссия за вывод: {WITHDRAW_FEE_PERCENT}% (за {fmt(example)}⭐ "
                    f"спишется {fmt(example + withdraw_fee(example))}⭐)\n")
    text_ = (
        "💸 <b>Вывод звёзд</b>\n\n"
        f"Доступно к выводу: <b>{fmt(max(wallet.available, 0))}⭐</b>{hold_line}\n"
        + (f"Ожидают выплаты: {fmt(wallet.pending)}⭐\n" if wallet.pending else "")
        + f"\n{fee_line}"
        "Выплата — подарком или переводом после проверки, обычно до суток.\n"
        "🌍 Выводим только в страны СНГ.\n"
        "Выбери сумму 👇"
    )
    return text_, kb(*[options[i:i + 2] for i in range(0, len(options), 2)])


@user_router.message(menu_button(BTN_WITHDRAW))
async def withdraw_screen(message: Message, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    if not await gate_message(message, bot, fresh=True):
        return
    await register_user(message.from_user, None, was_member=True)
    text_, markup = await withdraw_view(bot, message.from_user.id)
    await message.answer(text_, reply_markup=markup)


@user_router.callback_query(F.data == "withdraw")
async def withdraw_callback(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    if not await gate_callback(call, bot, fresh=True):
        return
    await call.answer()
    text_, markup = await withdraw_view(bot, call.from_user.id)
    await edit_or_send(call, bot, text_, markup)


# ============================================================================
# USER_BALANCE: Пользователь: баланс, кабинет заказчика, проверка подписки, бонус дня, вывод, пополнение.
# ============================================================================

# ---------- Мой баланс ----------

async def balance_view(user_id: int) -> tuple[str, InlineKeyboardMarkup]:
    wallet = await get_wallet(user_id)
    lines = [
        "💰 <b>Мой баланс</b>\n",
        f"На балансе: <b>{fmt(wallet.balance)}⭐</b>",
        f"✅ Можно вывести или потратить: <b>{fmt(max(wallet.available, 0))}⭐</b>",
    ]
    if wallet.hold:
        lines.append(f"🔒 На проверке: {fmt(wallet.hold)}⭐ — станут доступны после {hold_period()}, "
                     f"если не будет отписок")
    if wallet.bonus > 0:
        lines.append(f"🎁 Бонусные: {fmt(wallet.bonus)}⭐ — только на заказ заданий")
    if wallet.pending:
        lines.append(f"⏳ Ждут выплаты: {fmt(wallet.pending)}⭐")
    lines.append(f"💸 Всего выведено: {fmt(wallet.withdrawn)}⭐")
    markup = kb(
        [btn("💳 Пополнить", "topup", style="success"), btn("💸 Вывести", "withdraw", style="primary")],
        [btn("🔄 Обновить", "balance")],
    )
    return "\n".join(lines), markup


@user_router.message(menu_button(BTN_BALANCE))
@user_router.message(Command("balance"))
async def balance_screen(message: Message, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    if not await gate_message(message, bot):
        return
    await register_user(message.from_user, None, was_member=True)
    text_, markup = await balance_view(message.from_user.id)
    await message.answer(text_, reply_markup=markup)


@user_router.callback_query(F.data == "balance")
async def balance_callback(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    if not await gate_callback(call, bot):
        return
    text_, markup = await balance_view(call.from_user.id)
    await call.answer("Обновлено ✅")
    await edit_or_send(call, bot, text_, markup)


async def cabinet_text(user_id: int) -> str:
    wallet = await get_wallet(user_id)
    hold_line = f"\n🔒 Из них на проверке: {fmt(wallet.hold)}⭐" if wallet.hold else ""
    return (
        "📢 <b>Продвижение</b>\n\n"
        f"💰 На балансе: <b>{fmt(wallet.balance)}⭐</b>{hold_line}\n"
        + (f"🎁 Бонусные: <b>{fmt(wallet.bonus)}⭐</b> — только на задания\n" if wallet.bonus > 0 else "")
        + "\nПодписчики в канал или запуски бота — платишь только за результат."
    )


def cabinet_kb() -> InlineKeyboardMarkup:
    return kb(
        [btn("📋 Мои задания", "mytasks")],
        [btn("➕ Новое задание", "newtask", style="primary")],
        [btn("💳 Пополнить баланс", "topup", style="success")],
    )


@user_router.message(menu_button(BTN_CABINET))
async def cabinet_screen(message: Message, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    if not await gate_message(message, bot):
        return
    await register_user(message.from_user, None, was_member=True)
    await message.answer(await cabinet_text(message.from_user.id), reply_markup=cabinet_kb())


@user_router.callback_query(F.data == "cabinet")
async def cabinet_callback(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    await call.answer()
    await edit_or_send(call, bot, await cabinet_text(call.from_user.id), cabinet_kb())


# ---------- Проверка подписки ----------

@user_router.callback_query(F.data == "check_sub")
async def check_subscription(call: CallbackQuery, bot: Bot) -> None:
    missing, verified = await check_access(bot, call.from_user.id, use_cache=False)
    if missing:
        await call.answer("Ты подписался не на все каналы 🙁\nПодпишись и нажми ещё раз.", show_alert=True)
        if isinstance(call.message, Message):
            try:
                await call.message.edit_reply_markup(reply_markup=subscribe_kb(missing))
            except TelegramAPIError:
                pass
        return

    if not (await flyer_check(bot, call.from_user) and await flowly_check(bot, call.from_user)):
        # свои каналы пройдены, осталась ОП спонсоров — каналы уже присланы (Flyer присылает сам, Flowly — бот)
        await call.answer("✅ Готово! Осталось подписаться на каналы спонсоров 👇")
        if isinstance(call.message, Message):
            try:
                await call.message.delete()
            except TelegramAPIError:
                pass
        return
    await register_user(call.from_user, None, was_member=True)  # на случай, если записи нет
    if verified:
        await try_credit(bot, call.from_user)
    await call.answer("Подписка подтверждена ✅")
    if isinstance(call.message, Message):
        try:
            await call.message.delete()
        except TelegramAPIError:
            pass
    await bot.send_message(
        call.from_user.id,
        WELCOME_TEXT.format(name=escape(call.from_user.first_name or "друг"), ref=fmt(REF_REWARD)),
        reply_markup=main_menu(),
    )
    await redeem_pending_check(bot, call.from_user)


@user_router.callback_query(F.data == "flowly_check")
async def flowly_recheck(call: CallbackQuery, bot: Bot) -> None:
    """Кнопка «✅ Проверить» под каналами Flowly."""
    if not await flowly_check(bot, call.from_user, use_cache=False, send=False):
        await call.answer("Ты подписался не на все каналы 🙁\nПодпишись и нажми ещё раз.", show_alert=True)
        return
    await check_subscription(call, bot)   # остальные проверки + приветствие + засчитывание друга


# ---------- Ежедневный бонус ----------

@user_router.callback_query(F.data == "bonus_claim")
async def bonus_claim(call: CallbackQuery, bot: Bot) -> None:
    if not await gate_callback(call, bot, fresh=True):
        return
    if BONUS_REWARD <= 0:
        await call.answer("Бонус сейчас выключен")
        return
    user = await get_user(call.from_user.id)
    if user is None:
        await call.answer("Нажми /start")
        return
    if FRAUD_SCORE > 0 and await current_risk(bot, call.from_user) >= FRAUD_SCORE:
        await call.answer("🚫 Бонус недоступен: аккаунт похож на накрутку. Если это ошибка — напиши администратору.",
                          show_alert=True)
        return
    if user.bonus_at and user.bonus_at > utcnow() - timedelta(hours=24):
        left = user.bonus_at + timedelta(hours=24) - utcnow()
        hours, minutes = int(left.total_seconds() // 3600), int(left.total_seconds() % 3600 // 60)
        await call.answer(f"Следующий бонус через {hours} ч {minutes} мин ⏳", show_alert=True)
        return

    # Настоящая проверка: читаем описание профиля через getChat
    try:
        chat = await bot.get_chat(call.from_user.id)
        bio = chat.bio or ""
    except TelegramAPIError:
        bio = ""
    me = await bot.me()
    needle = f"t.me/{me.username}?start=ref_{call.from_user.id}".lower()
    if needle not in bio.lower():
        await call.answer(
            "Ссылка не найдена в описании профиля 🙁\n\n"
            "Добавь её в Настройки → «О себе» и нажми ещё раз. "
            "Если «О себе» скрыто настройками приватности, бот его не видит.",
            show_alert=True,
        )
        return

    if await claim_bonus(call.from_user.id):
        await call.answer(f"+{fmt(BONUS_REWARD)}⭐ начислено!", show_alert=True)
        await edit_or_send(call, bot, f"💎 Бонус получен: <b>+{fmt(BONUS_REWARD)}⭐</b>\n"
                                      f"Возвращайся завтра — и не убирай ссылку из профиля 😉")
    else:
        await call.answer("Бонус уже получен, возвращайся завтра ⏳", show_alert=True)


# ---------- Вывод звёзд ----------

async def no_money_alert(call: CallbackQuery, total: int, available: int) -> None:
    need = f"Нужно {fmt(total)}⭐ (с комиссией {WITHDRAW_FEE_PERCENT}%). " if WITHDRAW_FEE_PERCENT else ""
    await call.answer(f"Недостаточно звёзд. {need}Доступно к выводу: {fmt(max(available, 0))}⭐", show_alert=True)


@user_router.callback_query(F.data.startswith("wd:"))
async def withdraw_request(call: CallbackQuery, bot: Bot) -> None:
    if not await gate_callback(call, bot, fresh=True):
        return
    amount = cb_int(call.data)
    if amount not in WITHDRAW_OPTIONS:
        await call.answer("Эта сумма больше недоступна")
        return
    wallet = await get_wallet(call.from_user.id)
    total = amount * 100 + withdraw_fee(amount * 100)
    if wallet.available < total:
        await no_money_alert(call, total, wallet.available)
        return
    # звёзд хватает — проверяем друзей (сообщение о друзьях показываем, только когда на вывод уже накоплено)
    have, missing = await withdraw_refs_missing(call.from_user.id)
    if missing:
        await call.answer(withdraw_lock_alert(have, missing), show_alert=True)
        return
    withdrawal, reason = await create_withdrawal(call.from_user.id, amount * 100)
    if reason == "pending":
        await call.answer("У тебя уже есть заявка в обработке. Дождись её 🙂", show_alert=True)
        return
    if reason == "no_money":
        wallet = await get_wallet(call.from_user.id)
        await no_money_alert(call, total, wallet.available)
        return

    await call.answer("Заявка создана ✅")
    fee_note = f"\nС баланса списано {fmt(withdrawal.amount + withdrawal.fee)}⭐ (комиссия {fmt(withdrawal.fee)}⭐)." \
        if withdrawal.fee else ""
    await edit_or_send(
        call, bot,
        f"✅ Заявка <b>#{withdrawal.id}</b> на <b>{amount}⭐</b> создана.{fee_note}\n"
        f"Звёзды отправим после проверки — я пришлю уведомление.",
    )
    await send_withdrawal_card(bot, withdrawal)


# ---------- Пополнение баланса (Telegram Stars) ----------

def topup_bonus_text() -> str:
    if not TOPUP_BONUS:
        return ""
    lines = "\n".join(f"от {min_stars}⭐ — <b>+{pct}%</b>" for min_stars, pct in TOPUP_BONUS)
    return f"🎁 <b>Бонус к пополнению</b> (на задания):\n{lines}\n\n"


def topup_kb() -> InlineKeyboardMarkup:
    presets = [amount for amount in TOPUP_PRESETS if MIN_TOPUP <= amount <= MAX_TOPUP] or [MIN_TOPUP]
    buttons = [btn(f"{amount}⭐" + (f" +{fmt(topup_bonus(amount))}🎁" if topup_bonus(amount) else ""),
                   f"topup:{amount}") for amount in presets]
    rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    return kb(*rows, [btn("✏️ Другая сумма", "topup_custom")], [btn("❌ Отмена", "topup_cancel", style="danger")])


@user_router.callback_query(F.data == "topup")
async def topup_screen(call: CallbackQuery, bot: Bot) -> None:
    await call.answer()
    wallet = await get_wallet(call.from_user.id)
    await edit_or_send(
        call, bot,
        "💳 <b>Пополнить баланс</b>\n\n"
        f"Сейчас: <b>{fmt(wallet.balance)}⭐</b> · минимум <b>{MIN_TOPUP}⭐</b> · зачисление сразу\n\n"
        f"{topup_bonus_text()}"
        "Сколько добавить? 👇",
        topup_kb(),
    )


async def send_topup_invoice(bot: Bot, user_id: int, amount: int) -> None:
    await bot.send_invoice(
        chat_id=user_id,
        title=f"Баланс +{amount}⭐",
        description=f"{amount}⭐ поступят на твой баланс в боте сразу после оплаты."
                    + (f" Бонус: +{fmt(topup_bonus(amount))}⭐ на задания." if topup_bonus(amount) else ""),
        payload=f"topup:{amount}",
        provider_token="",  # для Telegram Stars платёжный токен не нужен
        currency="XTR",
        prices=[LabeledPrice(label=f"{amount}⭐", amount=amount)],
        reply_markup=kb(
            [btn(f"Оплатить {amount}⭐", pay=True)],
            [btn("❌ Отмена", "topup_cancel", style="danger")],
        ),
    )


@user_router.callback_query(F.data.startswith("topup:"))
async def topup_preset(call: CallbackQuery, bot: Bot) -> None:
    amount = cb_int(call.data)
    if amount is None or not MIN_TOPUP <= amount <= MAX_TOPUP:
        await call.answer("Эта сумма недоступна")
        return
    await call.answer()
    await send_topup_invoice(bot, call.from_user.id, amount)


@user_router.callback_query(F.data == "topup_custom")
async def topup_custom(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    await state.set_state(TopupForm.amount)
    await call.answer()
    await bot.send_message(call.from_user.id,
                           f"✏️ Напиши сумму пополнения — от {MIN_TOPUP} до {MAX_TOPUP}⭐.\nОтмена: /cancel")


@user_router.callback_query(F.data == "topup_cancel")
async def topup_cancel(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await call.answer("Отменено")
    if isinstance(call.message, Message):
        try:
            await call.message.delete()
        except TelegramAPIError:
            pass


# ============================================================================
# USER_TASKS: Пользователь: выполнение заданий, свои задания заказчика, начало создания задания.
# ============================================================================

# ---------- Задания: выполнение ----------


async def after_task_done(bot: Bot, task: Task, finished: bool) -> None:
    if finished:
        await safe_send(bot, task.owner_id,
                        f"✅ Задание #{task.id} «{escape(task.title)}» выполнено полностью: {task.quantity} из {task.quantity}.")


@user_router.callback_query(F.data.startswith("tdone:"))
async def task_confirm(call: CallbackQuery, bot: Bot) -> None:
    if not await gate_callback(call, bot):
        return
    task = await get_task(cb_int(call.data) or 0)
    if task is None or task.kind != "channel" or task.status != T_ACTIVE:
        await call.answer("Это задание уже недоступно")
        await show_task(bot, call.from_user.id, call)
        return
    problem = await task_speed_problem(call.from_user.id, task.id)
    if problem:
        await call.answer(problem, show_alert=True)
        return
    status = await member_status(bot, task.chat_id, call.from_user.id)
    if status is None:
        await call.answer("Не получилось проверить подписку. Попробуй позже.", show_alert=True)
        return
    if not status:
        await call.answer("Ты ещё не подписался на канал 🙁", show_alert=True)
        return
    result, task, finished = await complete_task(task.id, call.from_user.id)
    if result == DoneResult.OK:
        await call.answer(f"+{fmt(task.reward)}⭐")
        await after_task_done(bot, task, finished)
        await try_credit(bot, call.from_user)
        await show_task(bot, call.from_user.id, call, prefix=f"✅ Засчитано: <b>+{fmt(task.reward)}⭐</b>\n\n")
    elif result == DoneResult.ALREADY:
        await call.answer("Ты уже выполнял это задание")
        await show_task(bot, call.from_user.id, call)
    else:
        await call.answer("Задание уже закончилось")
        await show_task(bot, call.from_user.id, call)


@user_router.callback_query(F.data.startswith("tskip:"))
async def task_skip(call: CallbackQuery, bot: Bot) -> None:
    task_id = cb_int(call.data)
    if task_id:
        await skip_task(task_id, call.from_user.id)
    await call.answer()
    await show_task(bot, call.from_user.id, call)


@user_router.callback_query(F.data == "fdone")
async def flyer_task_confirm(call: CallbackQuery, bot: Bot) -> None:
    if not await gate_callback(call, bot):
        return
    user_id = call.from_user.id
    task = flyer_shown.get(user_id)
    if task is None:
        await call.answer("Это задание уже недоступно")
        await show_task(bot, user_id, call)
        return
    status = await flyer_check_task(user_id, task["signature"])
    if status is None:
        await call.answer("Не получилось проверить задание. Попробуй через минуту.", show_alert=True)
        return
    if status not in DONE_STATUSES:
        await call.answer("Задание ещё не выполнено 🙁\nВыполни его и нажми «Проверить» ещё раз.", show_alert=True)
        return
    flyer_shown.pop(user_id, None)
    flyer_forget_tasks(user_id)
    flyer_skipped.setdefault(user_id, set()).add(task["signature"])   # больше не показываем это задание
    if await record_flyer_task(user_id, task["signature"], FLYER_TASK_REWARD):
        await call.answer(f"+{fmt(FLYER_TASK_REWARD)}⭐")
        await try_credit(bot, call.from_user)
    else:
        await call.answer("За это задание награда уже получена")
    await show_task(bot, user_id, call)


@user_router.callback_query(F.data == "fskip")
async def flyer_task_skip(call: CallbackQuery, bot: Bot) -> None:
    task = flyer_shown.pop(call.from_user.id, None)
    if task is not None:
        skipped = flyer_skipped.setdefault(call.from_user.id, set())
        if len(skipped) > 200:
            skipped.clear()
        skipped.add(task["signature"])
    await call.answer()
    await show_task(bot, call.from_user.id, call)


@user_router.callback_query(F.data == "wdone")
async def flowly_task_confirm(call: CallbackQuery, bot: Bot) -> None:
    """Кнопка «✅ Проверить» под заданием Flowly."""
    if not await gate_callback(call, bot):
        return
    user_id = call.from_user.id
    offer = flowly_shown.get(user_id)
    if offer is None:
        await call.answer("Это задание уже недоступно")
        await show_task(bot, user_id, call)
        return
    status = await flowly_check_offer(user_id, offer["offer_id"])
    if status is None:
        await call.answer("Не получилось проверить задание. Попробуй через минуту.", show_alert=True)
        return
    if status == "offer_unavailable":
        flowly_shown.pop(user_id, None)
        flowly_forget_tasks(user_id)
        flowly_skipped.setdefault(user_id, set()).add(flowly_sig(offer))
        await call.answer("Это задание закончилось — вот следующее", show_alert=True)
        await show_task(bot, user_id, call)
        return
    if status != "subscribed":
        await call.answer("Задание ещё не выполнено 🙁\nВыполни его и нажми «Проверить» ещё раз.", show_alert=True)
        return
    flowly_shown.pop(user_id, None)
    flowly_forget_tasks(user_id)
    if await record_flyer_task(user_id, flowly_sig(offer), FLOWLY_TASK_REWARD):
        await call.answer(f"+{fmt(FLOWLY_TASK_REWARD)}⭐")
        await try_credit(bot, call.from_user)
    else:
        await call.answer("За это задание награда уже получена")
    await show_task(bot, user_id, call)


@user_router.callback_query(F.data == "wskip")
async def flowly_task_skip(call: CallbackQuery, bot: Bot) -> None:
    offer = flowly_shown.pop(call.from_user.id, None)
    if offer is not None:
        skipped = flowly_skipped.setdefault(call.from_user.id, set())
        if len(skipped) > 200:
            skipped.clear()
        skipped.add(flowly_sig(offer))
    await call.answer()
    await show_task(bot, call.from_user.id, call)


# ---------- Задания: свои (заказчик) ----------

@user_router.callback_query(F.data == "mytasks")
async def my_tasks(call: CallbackQuery, bot: Bot) -> None:
    await call.answer()
    tasks = await list_user_tasks(call.from_user.id)
    legend = (
        "📋 <b>Мои задания</b>\n\n"
        "Статусы: ✅ готово · 🔥 идёт · ⏸ пауза · ⏳ проверка · ⛔ отменено · ⚠️ не прошло проверку\n\n"
    )
    if not tasks:
        await edit_or_send(call, bot, legend + "Заданий пока нет — создай первое!",
                           kb([btn("➕ Новое задание", "newtask", style="primary")], [btn("↩️ Назад", "cabinet")]))
        return
    rows = [[btn(f"{TASK_EMOJI.get(t.status, '•')} #{t.id} {t.title[:22]} — {t.done_count}/{t.quantity}",
                 f"mytask:{t.id}")] for t in tasks]
    await edit_or_send(call, bot, legend + "Выбери задание 👇", kb(*rows, [btn("↩️ Назад", "cabinet")]))


def my_task_view(task: Task) -> tuple[str, InlineKeyboardMarkup]:
    text_ = (
        f"{TASK_EMOJI.get(task.status, '•')} <b>Задание #{task.id}</b>\n\n"
        f"Тип: {task_kind_name(task.kind)}\n"
        f"Цель: <a href=\"{escape(task.url)}\">{escape(task.title)}</a>\n"
        f"Выполнено: <b>{task.done_count} из {task.quantity}</b>\n"
        f"Цена: {fmt(task.price)}⭐ за одно выполнение\n"
        f"Статус: {TASK_STATUS_NAME.get(task.status, task.status)}"
    )
    rows = []
    if task.status == T_ACTIVE:
        rows.append([btn("⏸ Пауза", f"tpause:{task.id}")])
    if task.status == T_PAUSED:
        rows.append([btn("▶️ Продолжить", f"tresume:{task.id}", style="success")])
    if task.status in (T_MODERATION, T_ACTIVE, T_PAUSED):
        rows.append([btn("❌ Отменить и вернуть остаток", f"tcancel:{task.id}", style="danger")])
    rows.append([btn("↩️ К списку", "mytasks")])
    return text_, kb(*rows)


@user_router.callback_query(F.data.startswith("mytask:"))
async def my_task_details(call: CallbackQuery, bot: Bot) -> None:
    task = await get_task(cb_int(call.data) or 0)
    if task is None or task.owner_id != call.from_user.id:
        await call.answer("Задание не найдено")
        return
    await call.answer()
    await edit_or_send(call, bot, *my_task_view(task))


@user_router.callback_query(F.data.startswith("tpause:"))
async def my_task_pause(call: CallbackQuery, bot: Bot) -> None:
    task_id = cb_int(call.data) or 0
    ok = await change_task_status(task_id, T_PAUSED, (T_ACTIVE,), owner_id=call.from_user.id)
    await call.answer("Задание на паузе" if ok else "Не получилось")
    task = await get_task(task_id)
    if task and task.owner_id == call.from_user.id:
        await edit_or_send(call, bot, *my_task_view(task))


@user_router.callback_query(F.data.startswith("tresume:"))
async def my_task_resume(call: CallbackQuery, bot: Bot) -> None:
    task = await get_task(cb_int(call.data) or 0)
    if task is None or task.owner_id != call.from_user.id:
        await call.answer("Задание не найдено")
        return
    if task.kind == "channel" and not await bot_is_admin(bot, task.chat_id):
        await call.answer("Сначала верни бота в администраторы канала", show_alert=True)
        return
    ok = await change_task_status(task.id, T_ACTIVE, (T_PAUSED,), owner_id=call.from_user.id)
    await call.answer("Задание снова выполняется" if ok else "Не получилось")
    task = await get_task(task.id)
    await edit_or_send(call, bot, *my_task_view(task))


@user_router.callback_query(F.data.startswith("tcancel:"))
async def my_task_cancel_ask(call: CallbackQuery, bot: Bot) -> None:
    task = await get_task(cb_int(call.data) or 0)
    if task is None or task.owner_id != call.from_user.id:
        await call.answer("Задание не найдено")
        return
    await call.answer()
    refund = max(0, task.quantity - task.done_count) * task.price
    await edit_or_send(
        call, bot,
        f"Точно отменить задание #{task.id}?\nНа баланс вернётся <b>{fmt(refund)}⭐</b> за невыполненную часть.",
        kb([btn("❌ Да, отменить", f"tcancelok:{task.id}", style="danger")], [btn("↩️ Назад", f"mytask:{task.id}")]),
    )


@user_router.callback_query(F.data.startswith("tcancelok:"))
async def my_task_cancel(call: CallbackQuery, bot: Bot) -> None:
    result = await stop_task_with_refund(cb_int(call.data) or 0, reject=False, owner_id=call.from_user.id)
    if result is None:
        await call.answer("Это задание уже нельзя отменить")
        return
    task, refund = result
    await call.answer("Задание отменено")
    await edit_or_send(call, bot, f"⛔ Задание #{task.id} отменено. Вернули на баланс: <b>{fmt(refund)}⭐</b>",
                       kb([btn("↩️ К списку", "mytasks")]))


# ---------- Задания: создание ----------

@user_router.callback_query(F.data == "newtask")
async def new_task_menu(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    await call.answer()
    await edit_or_send(
        call, bot,
        "➕ <b>Новое задание</b>\n\n"
        "Пользователи бота выполнят твоё задание за награду, а ты платишь только за результат.\n\n"
        f"🤖 <b>Запуски бота</b> — {fmt(BOT_TASK_PRICE)}⭐ за каждого нового пользователя\n"
        f"👥 <b>Подписчики канала</b> — {fmt(SUB_TASK_PRICE)}⭐ за каждого подписчика\n\n"
        "Что продвигаем? 👇",
        kb(
            [btn("🤖 Запуски бота", "newtask:bot", style="primary")],
            [btn("👥 Подписчики канала", "newtask:channel", style="primary")],
            [btn("↩️ Назад", "cabinet")],
        ),
    )


@user_router.callback_query(F.data == "newtask:channel")
async def new_task_channel(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    await state.set_state(TaskForm.channel)
    await call.answer()
    me = await bot.me()
    await bot.send_message(
        call.from_user.id,
        "👥 <b>Подписчики канала</b>\n\n"
        f"1️⃣ Добавь бота @{me.username} в администраторы своего канала. Права можно минимальные; "
        "если канал приватный — включи «Пригласительные ссылки».\n"
        "2️⃣ Перешли сюда любой пост из канала или пришли его @username.\n\n"
        "Отмена: /cancel",
    )


@user_router.callback_query(F.data == "newtask:bot")
async def new_task_bot(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    await state.set_state(TaskForm.bot)
    await call.answer()
    await bot.send_message(
        call.from_user.id,
        "🤖 <b>Запуски бота</b>\n\n"
        "Пришли ссылку на своего бота (например https://t.me/my_bot или https://t.me/my_bot?start=promo) "
        "или его @username.\n\n"
        "Исполнитель запустит бота и перешлёт сюда сообщение от него — так бот проверит, что запуск был.\n\n"
        "Отмена: /cancel",
    )


@user_router.callback_query(F.data == "newtask_pay", StateFilter(TaskForm.confirm))
async def new_task_pay(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    data = await state.get_data()
    await state.clear()
    is_admin = call.from_user.id in ADMIN_IDS
    price = SUB_TASK_PRICE if data["kind"] == "channel" else BOT_TASK_PRICE
    reward = SUB_TASK_REWARD if data["kind"] == "channel" else BOT_TASK_REWARD
    task = await create_task(
        owner_id=call.from_user.id, kind=data["kind"], chat_id=data.get("chat_id"), target=data["target"],
        title=data["title"], url=data["url"], quantity=data["quantity"], price=price, reward=reward,
        auto_approve=is_admin,
    )
    if task is None:
        await call.answer("Не хватает звёзд на балансе", show_alert=True)
        await edit_or_send(call, bot, "Не хватает звёзд на балансе 🙁", kb([btn("➕ Пополнить баланс", "topup", style="success")]))
        return
    await call.answer("Готово ✅")
    if is_admin:
        await edit_or_send(call, bot, f"🔥 Задание #{task.id} запущено (ты админ — без модерации).",
                           kb([btn("📋 Мои задания", "mytasks")]))
        return
    await edit_or_send(call, bot, f"⏳ Задание #{task.id} оплачено и отправлено на модерацию. "
                                  f"Сообщу, когда его проверят.", kb([btn("📋 Мои задания", "mytasks")]))
    await send_moderation_card(bot, task)


@user_router.callback_query(F.data.in_({"newtask_pay", "newtask_cancel"}))
async def new_task_cancel(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    await call.answer("Отменено" if call.data == "newtask_cancel" else "Создай задание заново")
    await edit_or_send(call, bot, "Создание задания отменено.", kb([btn("↩️ В кабинет", "cabinet")]))


# ============================================================================
# USER_TASK_CREATE: Пользователь: ввод данных нового задания, пересланное сообщение от бота, «Информация».
# ============================================================================

# ---------- Состояния (ввод текста) ----------

@user_router.message(StateFilter(TopupForm.amount))
async def topup_custom_amount(message: Message, bot: Bot, state: FSMContext) -> None:
    raw = (message.text or "").strip()
    if not _is_number(raw) or not MIN_TOPUP <= int(raw) <= MAX_TOPUP:
        await message.answer(f"Напиши целое число от {MIN_TOPUP} до {MAX_TOPUP}. Отмена: /cancel")
        return
    await state.clear()
    await send_topup_invoice(bot, message.from_user.id, int(raw))


CHANNEL_REF_RE = re.compile(r"(?:https?://)?(?:t\.me/|@)([A-Za-z][A-Za-z0-9_]{3,31})/?")
BOT_LINK_RE = re.compile(r"(?:https?://)?t\.me/([A-Za-z][A-Za-z0-9_]{3,31})(\?start=[A-Za-z0-9_-]{1,64})?/?")
BOT_NAME_RE = re.compile(r"@?([A-Za-z][A-Za-z0-9_]{3,31})")


@user_router.message(StateFilter(TaskForm.channel))
async def task_form_channel(message: Message, bot: Bot, state: FSMContext) -> None:
    ref: int | str | None = None
    if isinstance(message.forward_origin, MessageOriginChannel):
        ref = message.forward_origin.chat.id
    elif message.text and (match := CHANNEL_REF_RE.fullmatch(message.text.strip())):
        ref = "@" + match.group(1)
    if ref is None:
        await message.answer("Перешли сюда любой пост из канала или пришли его @username. Отмена: /cancel")
        return

    try:
        chat = await bot.get_chat(ref)
    except TelegramAPIError:
        await message.answer("Не нашёл такой канал. Проверь, что бот добавлен в его администраторы.")
        return
    if chat.type not in ("channel", "supergroup"):
        await message.answer("Это не канал. Перешли пост именно из канала.")
        return

    me = await bot.me()
    try:
        bot_member = await bot.get_chat_member(chat.id, me.id)
        bot_is_admin = bot_member.status == ChatMemberStatus.ADMINISTRATOR
    except TelegramAPIError:
        bot_is_admin = False
    if not bot_is_admin:
        await message.answer(f"Бот не админ в «{escape(chat.title or '')}». "
                             f"Добавь @{me.username} в администраторы канала и пришли пост ещё раз.")
        return
    try:
        owner = await bot.get_chat_member(chat.id, message.from_user.id)
        owner_ok = owner.status in (ChatMemberStatus.CREATOR, ChatMemberStatus.ADMINISTRATOR)
    except TelegramAPIError:
        owner_ok = False
    if not owner_ok:
        await message.answer("Создать задание для канала может только его администратор.")
        return

    if chat.username:
        url = f"https://t.me/{chat.username}"
    else:
        try:
            invite = await bot.create_chat_invite_link(chat.id, name="Задания")
            url = invite.invite_link
        except TelegramAPIError:
            await message.answer("Канал приватный, а у бота нет права «Пригласительные ссылки». "
                                 "Включи это право и пришли пост ещё раз.")
            return

    await state.update_data(kind="channel", chat_id=chat.id, target=str(chat.id), title=chat.title or "Канал", url=url)
    await ask_quantity(message, state)


@user_router.message(StateFilter(TaskForm.bot))
async def task_form_bot(message: Message, bot: Bot, state: FSMContext) -> None:
    raw = (message.text or "").strip()
    start_part = ""
    if match := BOT_LINK_RE.fullmatch(raw):
        username, start_part = match.group(1), match.group(2) or ""
    elif match := BOT_NAME_RE.fullmatch(raw):
        username = match.group(1)
    else:
        await message.answer("Пришли ссылку вида https://t.me/my_bot или @my_bot. Отмена: /cancel")
        return
    if not username.lower().endswith("bot"):
        await message.answer("Это не похоже на бота: username бота всегда заканчивается на «bot».")
        return
    me = await bot.me()
    if username.lower() == (me.username or "").lower():
        await message.answer("Этого бота продвигать нельзя 🙂")
        return
    await state.update_data(kind="bot", chat_id=None, target=username.lower(), title="@" + username,
                            url=f"https://t.me/{username}{start_part}")
    await ask_quantity(message, state)


async def ask_quantity(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    price = SUB_TASK_PRICE if data["kind"] == "channel" else BOT_TASK_PRICE
    wallet = await get_wallet(message.from_user.id)
    spendable = max(wallet.available, 0) + max(wallet.bonus, 0)
    can = spendable // max(price, 1)
    what = "подписчиков" if data["kind"] == "channel" else "запусков"
    bonus_part = f" + бонусные {fmt(wallet.bonus)}⭐" if wallet.bonus > 0 else ""
    await state.set_state(TaskForm.quantity)
    await message.answer(
        f"Цель: <b>{escape(data['title'])}</b>\n\n"
        f"Сколько {what} нужно?\n"
        f"Цена: {fmt(price)}⭐ за одного, минимум {TASK_MIN_QTY}.\n"
        f"Доступно: {fmt(max(wallet.available, 0))}⭐{bonus_part} (хватит на {can}).\n\n"
        "Напиши число. Отмена: /cancel"
    )


@user_router.message(StateFilter(TaskForm.quantity))
async def task_form_quantity(message: Message, state: FSMContext) -> None:
    raw = (message.text or "").strip()
    if not _is_number(raw) or not TASK_MIN_QTY <= int(raw) <= MAX_TASK_QTY:
        await message.answer(f"Напиши число от {TASK_MIN_QTY} до {MAX_TASK_QTY}. Отмена: /cancel")
        return
    quantity = int(raw)
    data = await state.get_data()
    price = SUB_TASK_PRICE if data["kind"] == "channel" else BOT_TASK_PRICE
    cost = quantity * price
    wallet = await get_wallet(message.from_user.id)
    spendable = max(wallet.available, 0) + max(wallet.bonus, 0)
    if spendable < cost:
        await message.answer(
            f"Не хватает звёзд: нужно <b>{fmt(cost)}⭐</b>, доступно {fmt(spendable)}⭐.\n"
            "Пополни баланс или напиши число поменьше.",
            reply_markup=kb([btn("➕ Пополнить баланс", "topup", style="success")]),
        )
        return
    await state.update_data(quantity=quantity)
    await state.set_state(TaskForm.confirm)
    moderation = "" if message.from_user.id in ADMIN_IDS else "\n\nПосле оплаты задание проверит модератор."
    await message.answer(
        "📝 <b>Проверь задание</b>\n\n"
        f"Тип: {task_kind_name(data['kind'])}\n"
        f"Цель: {escape(data['title'])}\n"
        f"Количество: {quantity}\n"
        f"Стоимость: <b>{fmt(cost)}⭐</b>"
        + (f" (из них бонусными {fmt(min(max(wallet.bonus, 0), cost))}⭐)" if wallet.bonus > 0 else "")
        + moderation,
        reply_markup=kb(
            [btn(f"✅ Оплатить {fmt(cost)}⭐", "newtask_pay", style="success")],
            [btn("❌ Отмена", "newtask_cancel", style="danger")],
        ),
    )


# ---------- Задание «Запуск бота»: пересланное сообщение ----------

@user_router.message(F.forward_origin)
async def bot_task_forward(message: Message, bot: Bot) -> None:
    origin = message.forward_origin
    if not isinstance(origin, MessageOriginUser) or not origin.sender_user.is_bot or not origin.sender_user.username:
        await message.answer("Чтобы выполнить задание с ботом, перешли сюда сообщение именно от того бота.")
        return
    if not await gate_message(message, bot):
        return
    problem = await task_speed_problem(message.from_user.id, None)
    if problem:
        await message.answer(problem)
        return
    task = await find_bot_task(origin.sender_user.username, message.from_user.id)
    if task is None:
        await message.answer("Не нашёл активного задания для этого бота — или ты его уже выполнил.")
        return
    sent_at = origin.date if origin.date.tzinfo else origin.date.replace(tzinfo=timezone.utc)
    if sent_at < datetime.now(timezone.utc) - timedelta(minutes=BOT_TASK_FRESH_MINUTES):
        await message.answer(f"Это старое сообщение. Запусти бота ещё раз и перешли свежее "
                             f"(не старше {BOT_TASK_FRESH_MINUTES} минут).")
        return
    result, task, finished = await complete_task(task.id, message.from_user.id)
    if result != DoneResult.OK:
        await message.answer("Это задание уже недоступно.")
        return
    await after_task_done(bot, task, finished)
    await try_credit(bot, message.from_user)
    await show_task(bot, message.from_user.id, prefix=f"✅ Засчитано: <b>+{fmt(task.reward)}⭐</b>\n\n",
                    tg_user=message.from_user)


# ---------- Информация ----------

async def info_text() -> str:
    start, users, paid = await get_bot_info()
    return (
        "ℹ️ <b>Информация</b>\n\n"
        f"🚀 Старт бота: <b>{start.strftime('%d.%m.%Y') if start else '—'}</b>\n"
        f"👥 Всего пользователей: <b>{users}</b>\n"
        f"💸 Всего выплачено: <b>{fmt(paid)}⭐</b>\n\n"
        + (f"💸 Канал выплат — {escape(PAYOUTS_URL)}\n" if PAYOUTS_URL else "")
        + (f"💬 Чат бота — {escape(CHAT_URL)}\n" if CHAT_URL else "")
        + ("\n" if PAYOUTS_URL or CHAT_URL else "")
        + "Правила — /terms"
    )


@user_router.message(menu_button(BTN_INFO))
@user_router.message(Command("info"))
async def info_screen(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(await info_text(), reply_markup=tops_kb())


@user_router.callback_query(F.data == "top_back")
async def top_back(call: CallbackQuery, bot: Bot) -> None:
    """«← Назад» из топа — обратно на «Информацию»."""
    await call.answer()
    await edit_or_send(call, bot, await info_text(), tops_kb())


# ============================================================================
# USER_GAMES: Пользователь: игры на баланс (слоты, кости, баскетбол, боулинг).
# ============================================================================

# ---------- Игры ----------

class GameForm(StatesGroup):
    bet = State()


BET_PRESETS = [50, 100, 200, 500, 1000, 2500]  # сотые ⭐
BIG_WIN_ALERT = 5000                           # о выигрышах от 50⭐ сообщаем админу
_playing: set[int] = set()                     # кто сейчас ждёт результат — второй раз нажать нельзя
GAMES_TEXT = (
    "🎮 <b>Игры</b>\n\n"
    "Ставка — с баланса, выигрыш — сразу на баланс.\n"
    "🎰 7️⃣7️⃣7️⃣ — <b>×20</b> · 🎳 страйк — <b>×5</b> · 🎲 шестёрка — <b>×2.5</b>\n"
    + (f"🎁 Каждый день — <b>бесплатный спин</b> в слотах на {fmt(FREE_SPIN_BET)}⭐!\n" if FREE_SPIN_BET else "")
    + "Кубики бросает сам Telegram — результат честный.\n\nВыбери игру 👇"
)


def games_menu_kb() -> InlineKeyboardMarkup:
    b = [btn(f"{g.emoji} {g.title}", f"game:{g.key}") for g in GAMES.values()]
    free = [btn("🎁 Бесплатный спин", "gfree", style="success")] if FREE_SPIN_BET else []
    return kb(free, b[0:2], b[2:4])


def game_from(data: str | None) -> Game | None:
    parts = (data or "").split(":")
    return GAMES.get(parts[1]) if len(parts) > 1 else None


async def game_screen(user_id: int, game: Game, prefix: str = "") -> tuple[str, InlineKeyboardMarkup]:
    user = await get_user(user_id)
    wallet = await get_wallet(user_id)
    bet = clamp_bet(user.game_bet if user else None)
    hold = f" (ещё {fmt(wallet.hold)}⭐ на проверке)" if wallet.hold else ""
    text_ = (
        f"{prefix}{game.emoji} <b>{game.title}</b>\n"
        f"💰 Баланс: <b>{fmt(max(wallet.available, 0))}⭐</b>{hold}\n\n"
        f"{game.rules}"
    )
    markup = kb(
        [btn(f"⭐ {fmt(bet)} | Изменить ставку", f"gbet:{game.key}")],
        [btn(f"{game.emoji} {game.action}", f"gplay:{game.key}", style="success"), btn("↩️ Назад", "games")],
    )
    return text_, markup


def parse_stars(raw: str | None) -> int | None:
    """'1.5' / '1,5' / '2' -> сотые ⭐. Всё остальное — None."""
    value = (raw or "").strip().replace(",", ".")
    if not re.fullmatch(r"\d{1,6}(\.\d{1,2})?", value):
        return None
    return round(float(value) * 100)


@user_router.message(menu_button(BTN_GAMES))
@user_router.message(Command("games"))
async def games_screen(message: Message, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    if not GAMES_ENABLED:
        await message.answer("🎮 Игры сейчас выключены.")
        return
    if not await gate_message(message, bot):
        return
    await register_user(message.from_user, None, was_member=True)
    await message.answer(GAMES_TEXT, reply_markup=games_menu_kb())


@user_router.callback_query(F.data == "games")
async def games_callback(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    await call.answer()
    await edit_or_send(call, bot, GAMES_TEXT, games_menu_kb())


@user_router.callback_query(F.data.startswith("game:"))
async def game_open(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    game = game_from(call.data)
    if game is None or not GAMES_ENABLED:
        await call.answer("Игра недоступна")
        return
    await state.clear()
    await call.answer()
    text_, markup = await game_screen(call.from_user.id, game)
    await edit_or_send(call, bot, text_, markup)


@user_router.callback_query(F.data.startswith("gbet:"))
async def game_bet_menu(call: CallbackQuery, bot: Bot) -> None:
    game = game_from(call.data)
    if game is None:
        await call.answer("Игра недоступна")
        return
    presets = sorted({GAME_MIN_BET, GAME_MAX_BET, *(b for b in BET_PRESETS if GAME_MIN_BET <= b <= GAME_MAX_BET)})
    buttons = [btn(f"{fmt(b)}⭐", f"gset:{game.key}:{b}") for b in presets]
    rows = [buttons[i:i + 3] for i in range(0, len(buttons), 3)]
    await call.answer()
    await edit_or_send(
        call, bot, f"⭐ Выбери ставку — от {fmt(GAME_MIN_BET)} до {fmt(GAME_MAX_BET)}⭐:",
        kb(*rows, [btn("✏️ Своя ставка", f"gcustom:{game.key}")], [btn("↩️ Назад", f"game:{game.key}")]),
    )


@user_router.callback_query(F.data.startswith("gset:"))
async def game_bet_set(call: CallbackQuery, bot: Bot) -> None:
    game = game_from(call.data)
    raw = (call.data or "").split(":")[-1]
    bet = int(raw) if _is_number(raw) and len(raw) <= 9 else 0
    if game is None or not GAME_MIN_BET <= bet <= GAME_MAX_BET:
        await call.answer("Такую ставку поставить нельзя")
        return
    await register_user(call.from_user, None, was_member=True)
    await set_game_bet(call.from_user.id, bet)
    await call.answer(f"Ставка: {fmt(bet)}⭐")
    text_, markup = await game_screen(call.from_user.id, game)
    await edit_or_send(call, bot, text_, markup)


@user_router.callback_query(F.data.startswith("gcustom:"))
async def game_bet_custom(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    game = game_from(call.data)
    if game is None:
        await call.answer("Игра недоступна")
        return
    await state.set_state(GameForm.bet)
    await state.update_data(game=game.key)
    await call.answer()
    await bot.send_message(call.from_user.id, f"✏️ Напиши ставку числом — от {fmt(GAME_MIN_BET)} до "
                                              f"{fmt(GAME_MAX_BET)}⭐. Например: 1.5\nОтмена: /cancel")


@user_router.message(StateFilter(GameForm.bet))
async def game_bet_input(message: Message, state: FSMContext) -> None:
    game = GAMES.get((await state.get_data()).get("game", ""), GAMES["slots"])
    bet = parse_stars(message.text)
    if bet is None or not GAME_MIN_BET <= bet <= GAME_MAX_BET:
        await message.answer(f"Нужно число от {fmt(GAME_MIN_BET)} до {fmt(GAME_MAX_BET)}, например 1.5. "
                             f"Отмена: /cancel")
        return
    await state.clear()
    await register_user(message.from_user, None, was_member=True)
    await set_game_bet(message.from_user.id, bet)
    text_, markup = await game_screen(message.from_user.id, game, prefix=f"✅ Ставка: <b>{fmt(bet)}⭐</b>\n\n")
    await message.answer(text_, reply_markup=markup)


@user_router.callback_query(F.data.startswith("gplay:"))
async def game_play(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    game = game_from(call.data)
    if game is None or not GAMES_ENABLED:
        await call.answer("Игра недоступна", show_alert=True)
        return
    user_id = call.from_user.id
    if user_id in _playing:
        await call.answer("Подожди, прошлая игра ещё идёт ⏳")
        return
    _playing.add(user_id)
    try:
        if not await gate_callback(call, bot):
            return
        await state.clear()
        user = await get_user(user_id)
        bet = clamp_bet(user.game_bet if user else None)
        if user is None or not await place_bet(user_id, bet):
            wallet = await get_wallet(user_id)
            await call.answer(f"Не хватает звёзд: доступно {fmt(max(wallet.available, 0))}⭐, ставка {fmt(bet)}⭐.\n"
                              f"Уменьши ставку или пополни баланс.", show_alert=True)
            return
        await call.answer()
        try:
            dice_message = await bot.send_dice(user_id, emoji=game.emoji)
        except TelegramAPIError:
            await add_balance(user_id, bet)  # кубик не отправился — ставку возвращаем
            return
        value = dice_message.dice.value if dice_message.dice else 0
        multiplier = game.payouts.get(value, 0)
        payout = bet * multiplier // 100
        await finish_round(user_id, game.key, bet, value, payout)  # выигрыш начисляем сразу
        await asyncio.sleep(game.delay * GAME_WAIT_FACTOR)         # ждём, пока доиграет анимация
        if payout:
            prefix = f"🎉 <b>Выигрыш: +{fmt(payout)}⭐</b> (×{fmt(multiplier)})\n\n"
        else:
            prefix = f"😔 Ставка {fmt(bet)}⭐ не сыграла\n\n"
        text_, markup = await game_screen(user_id, game, prefix)
        await bot.send_message(user_id, text_, reply_markup=markup)
        if payout >= BIG_WIN_ALERT:
            await notify_admins(bot, f"🎮 Крупный выигрыш: {user_link(user, user_id)} — {game.title}, "
                                     f"ставка {fmt(bet)}⭐, выигрыш {fmt(payout)}⭐")
    finally:
        _playing.discard(user_id)


# ---------- Бесплатный спин раз в сутки ----------

@user_router.callback_query(F.data == "gfree")
async def free_spin(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    game = GAMES["slots"]
    user_id = call.from_user.id
    if not GAMES_ENABLED or not FREE_SPIN_BET:
        await call.answer("Бесплатных спинов сейчас нет")
        return
    if user_id in _playing:
        await call.answer("Подожди, прошлая игра ещё идёт ⏳")
        return
    _playing.add(user_id)
    try:
        if not await gate_callback(call, bot, fresh=True):
            return
        await state.clear()
        await register_user(call.from_user, None, was_member=True)
        if not await claim_free_spin(user_id):
            left = await free_spin_left(user_id)
            hours, minutes = (divmod(int(left.total_seconds()) // 60, 60) if left else (0, 0))
            await call.answer(f"Бесплатный спин уже был сегодня 🙂\nСледующий через {hours} ч {minutes} мин.",
                              show_alert=True)
            return
        await call.answer()
        try:
            dice_message = await bot.send_dice(user_id, emoji=game.emoji)
        except TelegramAPIError:
            return
        value = dice_message.dice.value if dice_message.dice else 0
        multiplier = game.payouts.get(value, 0)
        payout = FREE_SPIN_BET * multiplier // 100
        await finish_round(user_id, game.key, 0, value, payout)   # ставка 0 — спин за счёт бота
        await asyncio.sleep(game.delay * GAME_WAIT_FACTOR)
        if payout:
            prefix = f"🎁🎉 <b>Бесплатный спин принёс +{fmt(payout)}⭐</b> (×{fmt(multiplier)})\n\n"
        else:
            prefix = "🎁 Бесплатный спин не сыграл — приходи завтра за новым!\n\n"
        text_, markup = await game_screen(user_id, game, prefix)
        await bot.send_message(user_id, text_, reply_markup=markup)
    finally:
        _playing.discard(user_id)


# ============================================================================
# ADMIN_MONEY: Админка: каналы обязательной подписки, ручное изменение баланса, возвраты.
# ============================================================================

# ---------- Каналы обязательной подписки ----------

CHANNELS_HELP = (
    "Добавить: <code>/addchannel @username</code>\n"
    "С лимитом подписчиков: <code>/addchannel @username 500</code> — когда через бота подпишутся 500 человек, "
    "канал сам уберётся из ОП\n"
    "Приватный канал/чат: <code>/addchannel -100123 https://t.me/+ссылка 500</code>\n"
    "Поменять лимит: <code>/setlimit -100123 1000</code> (0 — без лимита)\n"
    "Удалить: <code>/delchannel -100123</code>\n\n"
    "Сначала добавь бота в администраторы канала/чата, иначе он не сможет проверять подписку.\n"
    "<i>Считаются только те, кто подписался после того, как бот показал им канал.</i>"
)


def _limit_text(sponsor) -> str:
    if sponsor.target:
        return f" — {sponsor.joined}/{sponsor.target} подп."
    return f" — без лимита ({sponsor.joined} подп. через бота)" if sponsor.joined else " — без лимита"


@admin_router.callback_query(F.data == "adm_channels")
async def adm_channels(call: CallbackQuery, bot: Bot) -> None:
    await call.answer()
    lines = [f"1. {escape(MAIN_CHANNEL.title)} <code>{CHANNEL_ID}</code> — основной (из CHANNEL_ID)"]
    for i, sponsor in enumerate(await list_sponsors(), start=2):
        lines.append(f"{i}. {escape(sponsor.title)} <code>{sponsor.chat_id}</code>{_limit_text(sponsor)}")
    await bot.send_message(
        call.from_user.id,
        "📢 <b>Каналы и чаты обязательной подписки</b>\n\n" + "\n".join(lines) + "\n\n" + CHANNELS_HELP,
    )


@admin_router.message(Command("addchannel"))
async def cmd_addchannel(message: Message, command: CommandObject, bot: Bot) -> None:
    args = (command.args or "").split()
    if not args:
        await message.answer(CHANNELS_HELP)
        return
    url_arg = next((a for a in args[1:] if a.startswith(("https://", "http://"))), None)
    limit_args = [a for a in args[1:] if a.isdigit()]
    other = [a for a in args[1:] if a != url_arg and a not in limit_args]
    if other or len(limit_args) > 1:
        await message.answer("Не понял параметры.\n\n" + CHANNELS_HELP)
        return
    target = int(limit_args[0]) if limit_args else 0
    try:
        ref = _parse_chat_ref(args[0])
    except ConfigError:
        await message.answer("Для приватного канала укажи числовой ID и ссылку: "
                             "<code>/addchannel -100123 https://t.me/+ссылка</code>")
        return
    try:
        chat = await bot.get_chat(ref)
    except TelegramAPIError:
        await message.answer("Не нашёл канал. Сначала добавь бота в администраторы этого канала.")
        return
    if chat.id == _main_chat_numeric_id:
        await message.answer("Это основной канал — он и так обязательный.")
        return
    me = await bot.me()
    try:
        is_admin = (await bot.get_chat_member(chat.id, me.id)).status == ChatMemberStatus.ADMINISTRATOR
    except TelegramAPIError:
        is_admin = False
    if not is_admin:
        await message.answer("Бот не админ в этом канале — добавь его в администраторы и повтори.")
        return
    if url_arg:
        url = url_arg
    elif chat.username:
        url = f"https://t.me/{chat.username}"
    else:
        try:
            url = (await bot.create_chat_invite_link(chat.id, name="ОП")).invite_link
        except TelegramAPIError:
            await message.answer("Канал приватный: пришли ссылку-приглашение вторым параметром.")
            return
    if not await add_sponsor(chat.id, chat.title or "Канал", url, target):
        await message.answer("Этот канал уже в списке. Поменять лимит: "
                             f"<code>/setlimit {chat.id} {target or 500}</code>")
        return
    invalidate_channels()
    limit_note = (f"\nЛимит: <b>{target}</b> подписчиков — потом канал сам уберётся из ОП, я напишу."
                  if target else "\nБез лимита — убрать можно командой /delchannel.")
    await message.answer(f"✅ «{escape(chat.title or '')}» добавлен в обязательную подписку.{limit_note}")


@admin_router.message(Command("setlimit"))
async def cmd_setlimit(message: Message, command: CommandObject, bot: Bot) -> None:
    args = (command.args or "").split()
    if len(args) != 2 or not args[1].isdigit():
        await message.answer("Использование: <code>/setlimit -100123 1000</code> (0 — без лимита)")
        return
    chat_id = await _resolve_chat_id(bot, args[0])
    sponsor = await set_sponsor_target(chat_id, int(args[1])) if chat_id is not None else None
    if sponsor is None:
        await message.answer("Такого канала нет в списке ОП.")
        return
    if 0 < sponsor.target <= sponsor.joined:
        await delete_sponsor(chat_id)
        invalidate_channels()
        await message.answer(f"✅ «{escape(sponsor.title)}» уже набрал {sponsor.joined} подписчиков — "
                             f"убран из обязательной подписки.")
        return
    invalidate_channels()
    if sponsor.target:
        await message.answer(f"✅ Лимит «{escape(sponsor.title)}»: {sponsor.joined}/{sponsor.target}. "
                             f"Канал сам уберётся из ОП, когда наберёт лимит.")
    else:
        await message.answer(f"✅ У «{escape(sponsor.title)}» больше нет лимита.")


async def _resolve_chat_id(bot: Bot, raw: str) -> int | None:
    if _is_number(raw.lstrip("-")):
        return int(raw)
    try:
        return (await bot.get_chat(_parse_chat_ref(raw))).id
    except (TelegramAPIError, ConfigError):
        return None


@admin_router.message(Command("delchannel"))
async def cmd_delchannel(message: Message, command: CommandObject, bot: Bot) -> None:
    raw = (command.args or "").strip()
    if not raw:
        await message.answer("Использование: <code>/delchannel -100123</code> или <code>/delchannel @username</code>")
        return
    chat_id = await _resolve_chat_id(bot, raw)
    if chat_id is None or not await delete_sponsor(chat_id):
        await message.answer("Такого канала нет в списке ОП.")
        return
    invalidate_channels()
    await message.answer("✅ Канал убран из обязательной подписки.")


# ---------- Балансы и возвраты ----------

@admin_router.callback_query(F.data == "adm_money")
async def adm_money(call: CallbackQuery, bot: Bot) -> None:
    await call.answer()
    await bot.send_message(
        call.from_user.id,
        "💰 <b>Балансы</b>\n\n"
        "<code>/addbalance ID 10</code> — начислить 10⭐\n"
        "<code>/addbalance ID -10</code> — списать 10⭐\n"
        "<code>/refund CHARGE_ID</code> — вернуть пользователю оплату Telegram Stars "
        "(CHARGE_ID приходит в уведомлении о пополнении)\n"
        "<code>/user ID</code> — карточка пользователя",
    )


@admin_router.message(Command("addbalance"))
async def cmd_addbalance(message: Message, command: CommandObject) -> None:
    parts = (command.args or "").split()
    match = re.fullmatch(r"-?\d+(?:[.,]\d{1,2})?", parts[1]) if len(parts) == 2 else None
    if len(parts) != 2 or not _is_number(parts[0]) or match is None:
        await message.answer("Использование: <code>/addbalance 123456789 10</code> (или -10, чтобы списать)")
        return
    cents = round(float(parts[1].replace(",", ".")) * 100)
    if not await add_balance(int(parts[0]), cents):
        await message.answer("Пользователь не найден.")
        return
    wallet = await get_wallet(int(parts[0]))
    await message.answer(f"Готово. Баланс <code>{parts[0]}</code>: {fmt(wallet.balance)}⭐")


@admin_router.message(Command("refund"))
async def cmd_refund(message: Message, command: CommandObject, bot: Bot) -> None:
    charge_id = (command.args or "").strip()
    if not charge_id:
        await message.answer("Использование: <code>/refund CHARGE_ID</code>")
        return
    payment = await get_payment(charge_id)
    if payment is None:
        await message.answer("Платёж не найден.")
        return
    if payment.refunded:
        await message.answer("Этот платёж уже возвращён.")
        return
    try:
        await bot.refund_star_payment(user_id=payment.user_id, telegram_payment_charge_id=charge_id)
    except TelegramAPIError as e:
        await message.answer(f"Telegram не дал вернуть платёж: {escape(str(e))}")
        return
    await refund_payment_in_db(charge_id)
    await message.answer(f"✅ Возвращено {payment.amount}⭐ пользователю <code>{payment.user_id}</code>, "
                         f"с его баланса списано столько же"
                         + (f" и бонус {fmt(payment.bonus)}⭐." if payment.bonus else "."))
    await safe_send(bot, payment.user_id, f"↩️ Оплата {payment.amount}⭐ возвращена.")


# ============================================================================
# ADMIN_USERS: Админка: выгрузка, баны, доверие, карточка пользователя, рассылка.
# ============================================================================

# ---------- Выгрузка, баны, карточка пользователя ----------

def _csv_safe(value: Any) -> str:
    """Защита от «формул» в именах, чтобы Excel не выполнил их при открытии файла."""
    s = "" if value is None else str(value)
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s


@admin_router.callback_query(F.data == "adm_export")
async def adm_export(call: CallbackQuery, bot: Bot) -> None:
    await call.answer("Готовлю файл…")
    users = await get_all_users()
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";")
    writer.writerow(["user_id", "username", "имя", "кто_пригласил", "был_подписан_раньше", "засчитан",
                     "статус_реферала", "когда_засчитан", "друзей", "баланс", "забанен", "дата_регистрации"])
    for u in users:
        writer.writerow([
            u.id, _csv_safe(u.username), _csv_safe(u.first_name), u.referrer_id or "",
            "да" if u.was_member_before else "нет",
            "да" if u.ref_counted else "нет",
            u.ref_status or "",
            u.counted_at.strftime("%Y-%m-%d %H:%M") if u.counted_at else "",
            u.points, fmt(u.balance).replace(".", ","), "да" if u.is_banned else "нет",
            u.created_at.strftime("%Y-%m-%d %H:%M"),
        ])
    data = buf.getvalue().encode("utf-8-sig")  # utf-8-sig — чтобы Excel понял русские буквы
    await bot.send_document(
        call.from_user.id,
        BufferedInputFile(data, filename=f"users_{utcnow():%Y%m%d_%H%M}.csv"),
        caption=f"Пользователей: {len(users)} (время в UTC)",
    )


@admin_router.callback_query(F.data == "adm_ban")
async def adm_ban_help(call: CallbackQuery, bot: Bot) -> None:
    await call.answer()
    await bot.send_message(
        call.from_user.id,
        "🚫 <b>Управление банами</b>\n\n"
        "<code>/user ID</code> — посмотреть пользователя\n"
        "<code>/ban ID</code> — забанить (не получает награды, скрыт из топа, бот ему не отвечает)\n"
        "<code>/unban ID</code> — разбанить\n\n"
        "ID можно взять из выгрузки CSV.",
    )


def _parse_id(command: CommandObject) -> int | None:
    raw = (command.args or "").strip()
    return int(raw) if _is_number(raw) and len(raw) <= 18 else None


@admin_router.message(Command("ban"))
async def cmd_ban(message: Message, command: CommandObject) -> None:
    user_id = _parse_id(command)
    if user_id is None:
        await message.answer("Использование: <code>/ban 123456789</code>")
        return
    if user_id in ADMIN_IDS:
        await message.answer("Админа забанить нельзя.")
        return
    ok = await set_ban(user_id, True)
    await message.answer(f"⛔ Пользователь <code>{user_id}</code> забанен." if ok else "Пользователь не найден.")


@admin_router.message(Command("unban"))
async def cmd_unban(message: Message, command: CommandObject) -> None:
    user_id = _parse_id(command)
    if user_id is None:
        await message.answer("Использование: <code>/unban 123456789</code>")
        return
    ok = await set_ban(user_id, False)
    await message.answer(f"✅ Пользователь <code>{user_id}</code> разбанен." if ok else "Пользователь не найден.")


@admin_router.message(Command("trust"))
async def cmd_trust(message: Message, command: CommandObject, bot: Bot) -> None:
    user_id = _parse_id(command)
    if user_id is None or not await trust_user(user_id):
        await message.answer("Использование: <code>/trust 123456789</code> — снять подозрение в накрутке")
        return
    result, referrer_id = await credit_referral(user_id)
    note = ""
    if result == CreditResult.CREDITED and referrer_id:
        note = f"\nДруг засчитан, пригласившему начислено {fmt(REF_REWARD)}⭐."
        await safe_send(bot, referrer_id, f"🎉 Администратор проверил друга <code>{user_id}</code> — "
                                          f"он засчитан! Начислено: <b>+{fmt(REF_REWARD)}⭐</b>")
    await message.answer(f"✅ <code>{user_id}</code> отмечен как проверенный — больше не считается накруткой.{note}")


@admin_router.message(Command("user"))
async def cmd_user(message: Message, command: CommandObject, bot: Bot) -> None:
    user_id = _parse_id(command)
    if user_id is None:
        await message.answer("Использование: <code>/user 123456789</code>")
        return
    u = await get_user(user_id)
    if u is None:
        await message.answer("Пользователь не найден.")
        return
    s = await get_user_stats(user_id)
    wallet = await get_wallet(user_id)
    risk = await assess_user(bot, user_id)
    await message.answer(
        f"👤 {user_link(u, u.id)}\n\n"
        f"Кто пригласил: {u.referrer_id or '-'} (засчитан: {'да' if u.ref_counted else 'нет'}"
        f"{', ' + REF_STATUS_NAMES.get(u.ref_status, u.ref_status) if u.ref_status else ''})\n"
        f"Был подписан до бота: {'да' if u.was_member_before else 'нет'}\n"
        f"Привёл всего: {s.invited_total}, засчитано: {s.invited_counted}\n"
        f"Выполнено заданий: {s.tasks_done}\n"
        f"Баланс: {fmt(wallet.balance)}⭐ (на проверке {fmt(wallet.hold)}⭐)\n"
        f"Выводы: ждут {fmt(wallet.pending)}⭐, выплачено {fmt(wallet.withdrawn)}⭐\n"
        f"Забанен: {'да' if u.is_banned else 'нет'}\n"
        f"🛡 Риск накрутки: {risk.score}/100 — {escape(risk.text)}\n"
        f"Друзей отсеяно как накрутка: {s.invited_fraud}\n"
        f"Бонусные звёзды: {fmt(u.bonus_balance)}⭐\n"
        f"Регистрация: {u.created_at:%Y-%m-%d %H:%M} UTC"
    )


# ---------- Рассылка ----------

@admin_router.callback_query(F.data == "adm_broadcast")
async def adm_broadcast_start(call: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    await state.set_state(Broadcast.waiting_message)
    await call.answer()
    await bot.send_message(
        call.from_user.id,
        "📣 Пришли сообщение для рассылки (текст, фото, видео — что угодно).\nОтмена: /cancel",
    )


@admin_router.message(StateFilter(Broadcast.waiting_message), ~F.successful_payment)
async def adm_broadcast_preview(message: Message, state: FSMContext) -> None:
    await state.update_data(from_chat_id=message.chat.id, message_id=message.message_id)
    await state.set_state(Broadcast.confirm)
    await message.answer(
        "👆 Так сообщение увидят пользователи. Отправляем?",
        reply_markup=kb([btn("✅ Отправить всем", "bc_confirm", style="success"),
                         btn("❌ Отмена", "bc_cancel", style="danger")]),
    )


@admin_router.callback_query(StateFilter(Broadcast.confirm), F.data == "bc_cancel")
async def adm_broadcast_cancel(call: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    await state.clear()
    await call.answer()
    await edit_or_send(call, bot, "Рассылка отменена.")


@admin_router.callback_query(StateFilter(Broadcast.confirm), F.data == "bc_confirm")
async def adm_broadcast_confirm(call: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    await state.clear()
    await call.answer()
    await edit_or_send(call, bot, "🚀 Рассылка запущена. Пришлю отчёт, когда закончу.")
    _run_in_background(run_broadcast(bot, call.from_user.id, data["from_chat_id"], data["message_id"]))


def games_news_text() -> str:
    """Готовый текст рассылки про новые выигрыши — проценты берутся из настоящих таблиц игр."""
    rtps = [game_rtp(g) for g in GAMES.values()]
    lines = ["🎮 <b>Игры стали щедрее!</b>\n", "Мы подняли выигрыши во всех играх:"]
    lines += [f"{g.emoji} {g.title}: {g.rules.replace(chr(10), ', ')}" for g in GAMES.values()]
    if FREE_SPIN_BET:
        lines.append(f"\n🎁 <b>Новое:</b> каждый день бесплатный спин в слотах на {fmt(FREE_SPIN_BET)}⭐!")
    lines.append(f"\nТеперь игры возвращают игрокам в среднем {min(rtps):.0f}–{max(rtps):.0f}% ставок. "
                 "Кубики бросает сам Telegram — результат честный.")
    lines.append("\nЖми «🎮 Игры» в меню 👇")
    return "\n".join(lines)


@admin_router.callback_query(F.data == "adm_games_news")
async def adm_games_news(call: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    """Готовая рассылка: показываем админу текст и спрашиваем, отправлять ли всем."""
    await call.answer()
    preview = await bot.send_message(call.from_user.id, games_news_text())
    await state.update_data(from_chat_id=preview.chat.id, message_id=preview.message_id)
    await state.set_state(Broadcast.confirm)
    await bot.send_message(
        call.from_user.id,
        "👆 Так сообщение увидят пользователи. Отправляем?",
        reply_markup=kb([btn("✅ Отправить всем", "bc_confirm", style="success"),
                         btn("❌ Отмена", "bc_cancel", style="danger")]),
    )


async def run_broadcast(bot: Bot, admin_id: int, from_chat_id: int, message_id: int) -> None:
    sent = failed = 0
    for user_id in await get_active_user_ids():
        for attempt in range(2):
            try:
                await bot.copy_message(chat_id=user_id, from_chat_id=from_chat_id, message_id=message_id)
                sent += 1
                break
            except TelegramRetryAfter as e:
                await asyncio.sleep(e.retry_after + 1)  # Telegram просит подождать
                if attempt == 1:
                    failed += 1
            except TelegramAPIError:
                failed += 1  # заблокировал бота или удалил аккаунт
                break
        await asyncio.sleep(0.05)  # ~20 сообщений в секунду — в пределах лимитов Telegram
    await safe_send(bot, admin_id, f"✅ Рассылка завершена.\nДоставлено: {sent}\nНе доставлено: {failed}")


# ============================================================================
# ADMIN_EMOJI: Админка: настройка премиум-эмодзи (/emoji).
# ============================================================================

# ---------- Премиум-эмодзи ----------

class EmojiForm(StatesGroup):
    waiting = State()


MENU_EMOJI = "⭐ 🎯 💎 💸 📢 🎮 ℹ️"
EMOJI_FIND_TEXT = (
    "🔎 Пришли сообщение с премиум-эмодзи — можно несколько сразу.\n"
    "Их выбирают в панели смайлов из наборов с Telegram Premium.\nОтмена: /cancel"
)
EMOJI_USAGE = (
    "Не понял. Примеры:\n"
    "<code>/emoji 💎 5368324170671202286</code> — поставить на 💎 эмодзи с этим ID\n"
    "<code>/emoji 💎 off</code> — вернуть обычный 💎\n"
    "<code>/emoji off</code> — выключить все премиум-эмодзи\n"
    "<code>/emoji</code> — меню"
)


def custom_emoji_in(message: Message) -> list[tuple[str, str]]:
    """Премиум-эмодзи из сообщения: [(обычный смайл, ID), ...] без повторов."""
    if message.text is not None:
        source, entities = message.text, message.entities
    else:
        source, entities = message.caption or "", message.caption_entities
    found: dict[str, str] = {}
    for entity in entities or []:
        if entity.type == "custom_emoji" and entity.custom_emoji_id:
            found.setdefault(entity.custom_emoji_id, emoji_key(entity.extract_from(source)))
    return [(alt, emoji_id) for emoji_id, alt in found.items()]


def emoji_status_text(is_premium: bool | None) -> str:
    if EMOJI_MAP:
        rows = "\n".join(f"{key} вместо <code>{key}</code> — ID <code>{emoji_id}</code>"
                         for key, emoji_id in EMOJI_MAP.items())
        current = f"Сейчас включены ({len(EMOJI_MAP)}):\n{rows}"
    else:
        current = "Сейчас не настроены — бот показывает обычные смайлы."
    error = ""
    if _emoji_state["error"]:
        error = f"\n\n⚠️ Последняя ошибка Telegram: <code>{escape(_emoji_state['error'])}</code>"
    premium = {True: "есть ✅", False: "нет ❌"}.get(is_premium, "не знаю")
    return (
        "✨ <b>Премиум-эмодзи</b>\n\n"
        f"{current}\n\n"
        "<b>Как поставить:</b> нажми «🔎 Узнать ID» и пришли сообщение с премиум-эмодзи. "
        "Бот покажет их ID и предложит сохранить. Каждое премиум-эмодзи встанет вместо похожего "
        "обычного смайла во всём боте: в текстах и на кнопках.\n"
        f"Смайлы главного меню: <code>{MENU_EMOJI}</code>\n\n"
        f"<b>Вручную:</b>\n{EMOJI_USAGE.split(chr(10), 1)[1]}\n\n"
        "❗ Telegram показывает премиум-эмодзи от бота, только если у аккаунта, который создал бота "
        "в @BotFather, есть Telegram Premium (или боту куплен юзернейм на Fragment). "
        f"У тебя Premium: {premium}"
        f"{error}"
    )


def emoji_kb() -> InlineKeyboardMarkup:
    rows = [[btn("🔎 Узнать ID", "emoji_find", style="primary")]]
    if EMOJI_MAP:
        rows.append([btn("🗑 Выключить все", "emoji_off", style="danger")])
    return kb(*rows)


async def show_found_emoji(message: Message, state: FSMContext) -> None:
    found = custom_emoji_in(message)[:20]
    pairs = {alt: emoji_id for alt, emoji_id in found if is_emoji_key(alt)}
    lines = []
    for i, (alt, emoji_id) in enumerate(found, 1):
        shown = alt if is_emoji_key(alt) else "⭐"
        lines.append(f'{i}. <tg-emoji emoji-id="{emoji_id}">{shown}</tg-emoji> встанет вместо '
                     f"<code>{escape(alt)}</code>\n    ID: <code>{emoji_id}</code>")
    await state.set_state(EmojiForm.waiting)
    await state.update_data(emoji_found=pairs)
    await message.answer(
        f"Нашёл премиум-эмодзи: {len(found)}\n\n" + "\n".join(lines) + "\n\n"
        "Нажми «Сохранить» — и они заменят обычные смайлы во всём боте.\n"
        "Поставить эмодзи на другой смайл: <code>/emoji 💎 ID</code>",
        reply_markup=kb([btn("💾 Сохранить", "emoji_save", style="success"),
                         btn("❌ Отмена", "emoji_cancel", style="danger")]),
    )


@admin_router.callback_query(F.data == "adm_emoji")
async def adm_emoji(call: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    await state.clear()
    await call.answer()
    await edit_or_send(call, bot, emoji_status_text(call.from_user.is_premium), emoji_kb())


@admin_router.message(Command("emoji"))
async def cmd_emoji(message: Message, command: CommandObject, state: FSMContext) -> None:
    await state.clear()
    args = (command.args or "").split()
    custom = custom_emoji_in(message)
    if not args:
        await message.answer(emoji_status_text(message.from_user.is_premium), reply_markup=emoji_kb())
        return
    if len(args) == 1 and args[0].casefold() in EMOJI_OFF_WORDS:
        count = len(EMOJI_MAP)
        await save_emoji({key: "" for key in EMOJI_MAP})
        await message.answer(f"✅ Премиум-эмодзи выключены ({count}). Снова обычные смайлы.", reply_markup=main_menu())
        return
    if custom and (len(args) != 2 or len(custom) > 1):  # просто прислали премиум-эмодзи после /emoji
        await show_found_emoji(message, state)
        return
    key = emoji_key(args[0])
    value = args[1] if len(args) == 2 else ""
    if value.casefold() in EMOJI_OFF_WORDS and value:
        emoji_id = ""
    elif is_emoji_id(value):
        emoji_id = value
    elif custom and value:
        emoji_id = custom[-1][1]
    else:
        emoji_id = None
    if emoji_id is None or not is_emoji_key(key):
        await message.answer(EMOJI_USAGE)
        return
    await save_emoji({key: emoji_id})
    if emoji_id:
        text_ = f"✅ Теперь вместо <code>{key}</code> будет {key}. Посмотри на меню внизу 👇"
    else:
        text_ = f"✅ <code>{key}</code> снова обычный."
    await message.answer(text_, reply_markup=main_menu())


@admin_router.message(Command("emojiid"))
async def cmd_emojiid(message: Message, state: FSMContext) -> None:
    if custom_emoji_in(message):
        await show_found_emoji(message, state)
        return
    await state.set_state(EmojiForm.waiting)
    await message.answer(EMOJI_FIND_TEXT)


@admin_router.callback_query(F.data == "emoji_find")
async def adm_emoji_find(call: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    await state.set_state(EmojiForm.waiting)
    await call.answer()
    await bot.send_message(call.from_user.id, EMOJI_FIND_TEXT)


@admin_router.message(StateFilter(EmojiForm.waiting), lambda message: bool(custom_emoji_in(message)))
async def adm_emoji_found(message: Message, state: FSMContext) -> None:
    await show_found_emoji(message, state)


@admin_router.message(StateFilter(EmojiForm.waiting),
                      lambda message: not (message.text or "").startswith("/") and not is_menu_text(message.text))
async def adm_emoji_not_found(message: Message) -> None:
    await message.answer("В этом сообщении нет премиум-эмодзи. Пришли другое или нажми /cancel.\n"
                         "Обычные смайлы не подойдут — нужны эмодзи из наборов Telegram Premium.")


@admin_router.callback_query(F.data == "emoji_save")
async def adm_emoji_save(call: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    pairs = (await state.get_data()).get("emoji_found") or {}
    await state.clear()
    await call.answer()
    if not pairs:
        await edit_or_send(call, bot, "Нечего сохранять — пришли эмодзи ещё раз: /emojiid")
        return
    await save_emoji(pairs)
    await edit_or_send(call, bot, f"✅ Сохранено: {len(pairs)}. Список и настройки — /emoji")
    await bot.send_message(
        call.from_user.id,
        "Так теперь выглядит меню 👇\n\nЕсли на кнопках пропали смайлы или видны обычные — значит, у аккаунта, "
        "который создал бота, нет Telegram Premium. Тогда выключи: /emoji off",
        reply_markup=main_menu(),
    )


@admin_router.callback_query(F.data == "emoji_cancel")
async def adm_emoji_cancel(call: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    await state.clear()
    await call.answer()
    await edit_or_send(call, bot, "Отменено.")


@admin_router.callback_query(F.data == "emoji_off")
async def adm_emoji_off(call: CallbackQuery, bot: Bot) -> None:
    await save_emoji({key: "" for key in EMOJI_MAP})
    await call.answer("Выключено")
    await edit_or_send(call, bot, emoji_status_text(call.from_user.is_premium), emoji_kb())
    await bot.send_message(call.from_user.id, "Снова обычные смайлы 👇", reply_markup=main_menu())


# ============================================================================
# ADMIN_CHECKS: Админка: чеки на звёзды. Админ создаёт ссылку на N⭐ с M активациями, каждый может активировать её один раз.
# ============================================================================

MAX_CHECK_STARS = 10_000      # защита от опечатки: не больше 10 000⭐ на одну активацию
MAX_ACTIVATIONS = 100_000

CHECK_HELP = (
    "Напиши сумму на одного и количество активаций через пробел.\n"
    "Например <code>5 100</code> — чек на 5⭐, его смогут забрать 100 человек (всего 500⭐).\n\n"
    "Отмена: /cancel"
)


class CheckForm(StatesGroup):
    params = State()


async def check_link(bot: Bot, check: Check) -> str:
    me = await bot.me()
    return f"https://t.me/{me.username}?start=chk_{check.code}"


def check_line(check: Check) -> str:
    status = "" if check.active and check.used < check.activations else " (закончился)" if check.active else " (удалён)"
    return (f"#{check.id}: <b>{fmt(check.amount)}⭐</b> × {check.activations} — "
            f"активировано {check.used}/{check.activations}{status}")


async def checks_screen() -> tuple[str, InlineKeyboardMarkup]:
    checks = await list_checks()
    lines = ["🧾 <b>Чеки на звёзды</b>\n",
             "Чек — ссылка, по которой каждый может один раз забрать звёзды на баланс, пока не кончатся активации.\n"]
    if checks:
        lines.append("<b>Активные:</b>")
        lines += [check_line(c) for c in checks]
    else:
        lines.append("Активных чеков нет.")
    lines.append("\nСоздать командой: <code>/check 5 100</code> — 5⭐ на 100 активаций")
    rows = [[btn("➕ Создать чек", "chk_new", style="success")]]
    rows += [[btn(f"🔗 #{c.id}", f"chk_show:{c.id}"), btn(f"🗑 Удалить #{c.id}", f"chk_del:{c.id}", style="danger")]
             for c in checks[:10]]
    return "\n".join(lines), kb(*rows)


@admin_router.callback_query(F.data == "adm_checks")
async def adm_checks(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    await call.answer()
    text_, markup = await checks_screen()
    await bot.send_message(call.from_user.id, text_, reply_markup=markup)


@admin_router.message(Command("checks"))
async def cmd_checks(message: Message, state: FSMContext) -> None:
    await state.clear()
    text_, markup = await checks_screen()
    await message.answer(text_, reply_markup=markup)


@admin_router.callback_query(F.data == "chk_new")
async def chk_new(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    await state.set_state(CheckForm.params)
    await call.answer()
    await bot.send_message(call.from_user.id, "🧾 <b>Новый чек</b>\n\n" + CHECK_HELP)


def parse_check_params(raw: str) -> tuple[int, int] | None:
    """'5 100' -> (500 сотых ⭐, 100 активаций). Сумма может быть дробной: 0.5."""
    match = re.fullmatch(r"\s*(\d+(?:[.,]\d{1,2})?)\s*⭐?\s+(\d+)\s*", raw or "")
    if not match:
        return None
    cents = round(float(match.group(1).replace(",", ".")) * 100)
    activations = int(match.group(2))
    if cents <= 0 or cents > MAX_CHECK_STARS * 100 or not 1 <= activations <= MAX_ACTIVATIONS:
        return None
    return cents, activations


async def make_check(message: Message, bot: Bot, raw: str) -> bool:
    params = parse_check_params(raw)
    if params is None:
        await message.answer("Не понял 🤔\n\n" + CHECK_HELP)
        return False
    cents, activations = params
    check = await create_check(message.from_user.id, cents, activations)
    link = await check_link(bot, check)
    await message.answer(
        f"✅ <b>Чек #{check.id} создан</b>\n\n"
        f"Сумма: <b>{fmt(cents)}⭐</b> на одного\n"
        f"Активаций: <b>{activations}</b>\n"
        f"Всего может уйти: <b>{fmt(cents * activations)}⭐</b>\n\n"
        f"🔗 <code>{link}</code>\n\n"
        "Каждый активирует один раз. Перед активацией бот проверит подписку на каналы ОП.",
        reply_markup=kb([btn("📋 Копировать ссылку", copy=link, style="primary")],
                        [btn("🗑 Удалить чек", f"chk_del:{check.id}", style="danger")]),
    )
    return True


@admin_router.message(CheckForm.params, F.text, ~F.text.startswith("/"))
async def chk_params(message: Message, bot: Bot, state: FSMContext) -> None:
    if await make_check(message, bot, message.text):
        await state.clear()


@admin_router.message(Command("check"))
async def cmd_check(message: Message, command: CommandObject, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    if not command.args:
        await message.answer("Использование: <code>/check 5 100</code> — чек на 5⭐ для 100 человек.\n"
                             "Список чеков: /checks")
        return
    await make_check(message, bot, command.args)


@admin_router.callback_query(F.data.startswith("chk_show:"))
async def chk_show(call: CallbackQuery, bot: Bot) -> None:
    check = await get_check(cb_int(call.data) or 0)
    if check is None:
        await call.answer("Чек не найден")
        return
    await call.answer()
    link = await check_link(bot, check)
    left = max(0, check.activations - check.used)
    await bot.send_message(
        call.from_user.id,
        f"{check_line(check)}\nОсталось: {left} {plural(left, 'активация', 'активации', 'активаций')}\n\n"
        f"🔗 <code>{link}</code>",
        reply_markup=kb([btn("📋 Копировать ссылку", copy=link, style="primary")]),
    )


@admin_router.callback_query(F.data.startswith("chk_del:"))
async def chk_delete(call: CallbackQuery, bot: Bot) -> None:
    check = await disable_check(cb_int(call.data) or 0)
    if check is None:
        await call.answer("Чек уже удалён")
        return
    await call.answer("Чек удалён")
    await edit_or_send(call, bot, f"🗑 Чек #{check.id} удалён. Активировано было {check.used}/{check.activations}, "
                                  f"выдано {fmt(check.amount * check.used)}⭐.")


@admin_router.message(Command("delcheck"))
async def cmd_delcheck(message: Message, command: CommandObject) -> None:
    raw = (command.args or "").strip().lstrip("#")
    check = await disable_check(int(raw)) if raw.isdigit() else None
    if check is None:
        await message.answer("Использование: <code>/delcheck 3</code> (номер из /checks)")
        return
    await message.answer(f"🗑 Чек #{check.id} удалён.")


# ============================================================================
# ADMIN_FILTERS: Админка: фильтры друзей (🛡 Фильтры друзей, /setlangs, /setnewid).
# ============================================================================

FILTER_NAMES = {"username": "Без username", "new": "Новые аккаунты", "lang": "Языки «дешёвых» стран"}


async def filters_screen() -> tuple[str, InlineKeyboardMarkup]:
    await refresh_new_id_cutoff()
    info = cutoff_info()

    def mark(key: str) -> str:
        return "✅ вкл" if FILTERS[key] else "❌ выкл"

    if FILTERS["manual_id"]:
        cutoff_line = f"граница задана вручную: ID больше <code>{FILTERS['manual_id']}</code>"
    elif info["id"]:
        cutoff_line = (f"граница (авто): ID больше <code>{info['id']}</code>\n"
                       f"   самый свежий ID за неделю: <code>{info['frontier']}</code>")
    else:
        cutoff_line = "граница ещё не посчитана (мало людей в базе)"
    text_ = (
        "🛡 <b>Фильтры друзей</b>\n\n"
        "За таких друзей пригласивший <b>не получает награду</b>. Сами они пользуются ботом как обычно.\n\n"
        f"👤 Без username: <b>{mark('username')}</b>\n\n"
        f"🆕 Новые аккаунты (моложе ~{NEW_ACCOUNT_DAYS} дн.): <b>{mark('new')}</b>\n"
        f"   {cutoff_line}\n"
        "   Возраст считается примерно, по ID. Задать границу вручную: <code>/setnewid 8000000000</code>, "
        "вернуть авто: <code>/setnewid 0</code>\n\n"
        f"🌍 Языки «дешёвых» стран: <b>{mark('lang')}</b>\n"
        f"   <code>{', '.join(FILTERS['langs']) or '—'}</code>\n"
        "   Страну Telegram не сообщает, смотрим язык приложения — это примерно. "
        "Изменить список: <code>/setlangs hi,bn,id,vi</code>"
    )
    markup = kb(
        [btn(f"👤 Username: {mark('username')}", "rf_toggle:username")],
        [btn(f"🆕 Новые: {mark('new')}", "rf_toggle:new")],
        [btn(f"🌍 Языки: {mark('lang')}", "rf_toggle:lang")],
    )
    return text_, markup


@admin_router.callback_query(F.data == "adm_filters")
async def adm_filters(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    await call.answer()
    text_, markup = await filters_screen()
    await edit_or_send(call, bot, text_, markup)


@admin_router.callback_query(F.data.startswith("rf_toggle:"))
async def rf_toggle(call: CallbackQuery, bot: Bot) -> None:
    key = call.data.split(":", 1)[1]
    if key not in FILTER_NAMES:
        await call.answer()
        return
    await save_filter(key, not FILTERS[key])
    await call.answer(f"{FILTER_NAMES[key]}: {'включено' if FILTERS[key] else 'выключено'}")
    text_, markup = await filters_screen()
    await edit_or_send(call, bot, text_, markup)


@admin_router.message(Command("filters"))
async def cmd_filters(message: Message) -> None:
    text_, markup = await filters_screen()
    await message.answer(text_, reply_markup=markup)


@admin_router.message(Command("setlangs"))
async def cmd_setlangs(message: Message, command: CommandObject) -> None:
    langs = parse_langs(command.args or "")
    if not langs and (command.args or "").strip().lower() not in ("-", "off", "нет"):
        await message.answer("Напиши коды языков через запятую, например: <code>/setlangs hi,bn,id,vi</code>\n"
                             "Очистить список: <code>/setlangs -</code>")
        return
    await save_filter("langs", langs)
    text_, markup = await filters_screen()
    await message.answer("✅ Список языков сохранён.\n\n" + text_, reply_markup=markup)


@admin_router.message(Command("setnewid"))
async def cmd_setnewid(message: Message, command: CommandObject) -> None:
    raw = (command.args or "").strip()
    if not _is_number(raw):
        await message.answer("Напиши ID-границу: <code>/setnewid 8000000000</code> — аккаунты с ID больше неё "
                             "считаются новыми. <code>/setnewid 0</code> — бот считает границу сам.")
        return
    await save_filter("manual_id", int(raw))
    text_, markup = await filters_screen()
    await message.answer("✅ Сохранено.\n\n" + text_, reply_markup=markup)


# ============================================================================
# BOT: ЗАПУСК БОТА: порядок обработчиков, фоновые задачи, main()
# ============================================================================

# Файлы с обработчиками подключаются в этом порядке — от него зависит, какой обработчик сработает первым


# =====================================================================
# Всё остальное (должно быть последним)
# =====================================================================

@user_router.message()
async def fallback(message: Message) -> None:
    await message.answer("Не понял 🤔 Пользуйся кнопками меню 👇", reply_markup=main_menu())


@user_router.callback_query()
async def fallback_callback(call: CallbackQuery, bot: Bot) -> None:
    """Неизвестная кнопка (старое сообщение или кнопка проверки в сообщении Flyer): проверяем подписку и открываем меню."""
    if not await gate_callback(call, bot):
        return
    await call.answer("✅ Готово")
    await bot.send_message(
        call.from_user.id,
        WELCOME_TEXT.format(name=escape(call.from_user.first_name or "друг"), ref=fmt(REF_REWARD)),
        reply_markup=main_menu(),
    )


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
        *([BotCommand(command="games", description="Игры")] if GAMES_ENABLED else []),
        BotCommand(command="info", description="Информация о боте"),
        BotCommand(command="paysupport", description="Помощь с оплатой"),
        BotCommand(command="terms", description="Правила"),
    ])
    await check_channel_access(bot)
    await flyer_startup(bot)
    await flowly_startup(bot)
    await load_ref_filters()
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

    if EMOJI_MAP:
        log.info("Премиум-эмодзи включены: %s", " ".join(EMOJI_MAP))
    _run_in_background(hold_checker(bot))
    _run_in_background(health_watcher(bot))
    await bot.delete_webhook(drop_pending_updates=False)
    log.info("Бот запущен")
    try:
        await dp.start_polling(bot)
    finally:
        await flyer_close()
        await flowly_close()
        await bot.session.close()
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
