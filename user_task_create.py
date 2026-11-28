"""Пользователь: ввод данных нового задания, пересланное сообщение от бота, «Информация»."""

import re
from datetime import datetime, timedelta, timezone
from html import escape

from aiogram import Bot, F
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, MessageOriginChannel, MessageOriginUser

from config import (
    ADMIN_IDS,
    BOT_TASK_FRESH_MINUTES,
    BOT_TASK_PRICE,
    CHAT_URL,
    MAX_TASK_QTY,
    MAX_TOPUP,
    MIN_TOPUP,
    PAYOUTS_URL,
    SUB_TASK_PRICE,
    TASK_MIN_QTY,
    _is_number,
    fmt,
)
from db_wallet import get_wallet
from db_tasks import DoneResult, complete_task, find_bot_task
from antifraud import task_speed_problem
from db_games import get_bot_info
from keyboards import BTN_INFO, btn, kb, menu_button, task_kind_name, edit_or_send
from task_view import show_task
from user_start import TaskForm, TopupForm, gate_message, try_credit, user_router
from user_menu import tops_kb
from user_balance import send_topup_invoice
from user_tasks import after_task_done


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
    await show_task(bot, message.from_user.id, prefix=f"✅ Засчитано: <b>+{fmt(task.reward)}⭐</b>\n\n")


# ---------- Информация ----------

async def get_info_text() -> str:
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
    await message.answer(await get_info_text(), reply_markup=tops_kb())


@user_router.callback_query(F.data == "info")
async def info_callback(call: CallbackQuery, bot: Bot) -> None:
    await call.answer()
    await edit_or_send(call, bot, await get_info_text(), tops_kb())