"""Премиум-эмодзи: замена обычных смайлов на премиум во всех сообщениях бота."""

import re
import time
from html import escape
from typing import Any

from aiogram import Bot
from aiogram.client.default import Default
from aiogram.client.session.middlewares.base import BaseRequestMiddleware
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup
from sqlalchemy import select

from config import CUSTOM_EMOJI, emoji_key, log
from utils import _run_in_background, notify_admins
from db_models import CustomEmoji, Session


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
