"""Клавиатуры, кнопки меню и общие помощники для текстов и сообщений."""

import re
from html import escape
from typing import Callable
from urllib.parse import quote

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.types import (
    CallbackQuery,
    CopyTextButton,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
    InputMediaPhoto,
    User as TgUser,
)

from config import GAMES_ENABLED, REQUIRE_USERNAME, _is_number
from db_models import User
from subscription import Channel


# =====================================================================
# КЛАВИАТУРЫ И ТЕКСТЫ
# =====================================================================
# ВСТАВЬТЕ ВАШ FILE_ID ИЛИ ССЫЛКУ НА БАННЕР GROMIX10 НИЖЕ В КАВЫЧКИ:
BANNER_URL = "ВАШ_FILE_ID_ИЛИ_ССЫЛКА_ЗДЕСЬ"

BTN_EARN = "🔗 Рефералы"
BTN_TASKS = "🎯 Задания"
BTN_BONUS = "💎 Бонус"
BTN_WITHDRAW = "💸 Вывод Stars"   # в меню больше нет (вывод — из «💰 Мой баланс»), но старые клавиатуры работают
BTN_CABINET = "📢 Заказать"
BTN_BALANCE = "💰 Баланс"
BTN_GAMES = "🎮 Игры"
BTN_INFO = "ℹ️ Инфо"
BTN_BACK = "🔙 Назад"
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
    "🔒 <b>ДОСТУП ЗАКРЫТ</b>\n\n"
    "Подпишись на каналы из списка ниже и нажми «✅ Проверить»."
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
    return f"https://t.me/share/url?url={quote(link)}&text={quote('Забирай звёзды в GROMIX10 STARS BOT 👇')}"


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
                       reply_markup: InlineKeyboardMarkup | None = None,
                       photo_url: str | None = None) -> None:
    """Меняет текст сообщения с кнопками, а если не выйдет — присылает новое."""
    if isinstance(call.message, Message):
        try:
            if photo_url:
                # Если есть фото, меняем media (фото + текст)
                await call.message.edit_media(
                    media=InputMediaPhoto(media=photo_url, caption=text_),
                    reply_markup=reply_markup
                )
            elif call.message.text is not None:
                # Если это просто текст
                await call.message.edit_text(text_, reply_markup=reply_markup)
            elif call.message.caption is not None:
                # Если это фото без медиа (например, старое сообщение)
                await call.message.edit_caption(caption=text_, reply_markup=reply_markup)
            else:
                raise TelegramBadRequest(method="", message="unknown")
            return
        except TelegramBadRequest as e:
            if "not modified" in str(e):
                return
        except TelegramAPIError:
            pass
    
    # Если редактирование не удалось, отправляем новое
    if photo_url:
        await bot.send_photo(call.from_user.id, photo=photo_url, caption=text_, reply_markup=reply_markup)
    else:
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
    if REQUIRE_USERNAME and not tg_user.username:
        return "нет username"
    return None