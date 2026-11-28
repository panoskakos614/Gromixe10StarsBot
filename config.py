"""Настройки: читает переменные окружения (.env / Railway Variables) и общие мелкие функции."""

import logging
import os
import re
from datetime import datetime, timezone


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

    REF_REWARD = _env_money("REF_REWARD", 1)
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
    REQUIRE_USERNAME = _env_bool("REQUIRE_USERNAME", False)
    SUPPORT_CONTACT = _env("SUPPORT_CONTACT", "@ewiqc") or "@ewiqc"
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
    REF_TASKS_REQUIRED = max(0, _env_int("REF_TASKS_REQUIRED", 5))
    GAMES_ENABLED = _env_bool("GAMES_ENABLED", True)
    GAME_MIN_BET = _env_money("GAME_MIN_BET", 0.5)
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
