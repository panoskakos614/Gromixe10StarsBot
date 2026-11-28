"""Админка: выгрузка, баны, доверие, карточка пользователя, рассылка."""

import asyncio
import csv
import io
from html import escape
from typing import Any

from aiogram import Bot, F
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter
from aiogram.filters import Command, CommandObject, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import BufferedInputFile, CallbackQuery, Message

from config import ADMIN_IDS, REF_REWARD, _is_number, fmt, utcnow
from utils import _run_in_background, safe_send
from db_models import REF_STATUS_NAMES
from db_users import (
    CreditResult,
    credit_referral,
    get_active_user_ids,
    get_all_users,
    get_user,
    get_user_stats,
    set_ban,
)
from db_wallet import get_wallet
from antifraud import assess_user, trust_user
from keyboards import btn, edit_or_send, kb, user_link
from admin_main import Broadcast, admin_router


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
