"""Админка: настройка премиум-эмодзи (/emoji)."""

from html import escape

from aiogram import Bot, F
from aiogram.filters import Command, CommandObject, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

import premium_emoji
from config import EMOJI_OFF_WORDS, emoji_key, is_emoji_id, is_emoji_key
from premium_emoji import _emoji_state, save_emoji
from keyboards import btn, edit_or_send, is_menu_text, kb, main_menu
from admin_main import admin_router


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
    if premium_emoji.EMOJI_MAP:
        rows = "\n".join(f"{key} вместо <code>{key}</code> — ID <code>{emoji_id}</code>"
                         for key, emoji_id in premium_emoji.EMOJI_MAP.items())
        current = f"Сейчас включены ({len(premium_emoji.EMOJI_MAP)}):\n{rows}"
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
    if premium_emoji.EMOJI_MAP:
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
        count = len(premium_emoji.EMOJI_MAP)
        await save_emoji({key: "" for key in premium_emoji.EMOJI_MAP})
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
    await save_emoji({key: "" for key in premium_emoji.EMOJI_MAP})
    await call.answer("Выключено")
    await edit_or_send(call, bot, emoji_status_text(call.from_user.is_premium), emoji_kb())
    await bot.send_message(call.from_user.id, "Снова обычные смайлы 👇", reply_markup=main_menu())
