"""Админка: роутер, меню админки, статистика, экономика, модерация заданий."""

from html import escape

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from config import (
    ADMIN_IDS,
    BONUS_REWARD,
    BOT_TASK_PRICE,
    BOT_TASK_REWARD,
    REF_REWARD,
    REF_TASKS_REQUIRED,
    SUB_TASK_PRICE,
    SUB_TASK_REWARD,
    TOPUP_BONUS,
    WITHDRAW_FEE_PERCENT,
    fmt,
)
from utils import safe_send
from games_rules import GAMES, game_rtp
from db_models import T_ACTIVE, T_MODERATION
from db_users import get_top, get_user
from db_wallet import pending_withdrawals
from db_tasks import change_task_status, get_task, stop_task_with_refund, tasks_on_moderation
from db_games import Economy, get_economy, get_global_stats, ref_margin
from db_checks import checks_total
from keyboards import btn, cb_int, edit_or_send, kb, main_menu, user_title
from background import measure_speed
from admin_cards import moderation_card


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


def economy_text(e: Economy, checks: int = 0) -> str:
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
        + f"Ручные начисления и прочее: {signed(e.other + checks)}⭐\n\n"
        "<b>Настройки</b>\n"
        f"Подписчик: заказчик платит {fmt(SUB_TASK_PRICE)}⭐, исполнитель получает {fmt(SUB_TASK_REWARD)}⭐\n"
        f"Запуск бота: {fmt(BOT_TASK_PRICE)}⭐ → {fmt(BOT_TASK_REWARD)}⭐\n"
        f"Друг: +{fmt(REF_REWARD)}⭐ после {REF_TASKS_REQUIRED} заданий "
        f"(бот на них зарабатывает от {fmt(ref_margin())}⭐)\n"
        f"Бонус дня: {fmt(BONUS_REWARD)}⭐ · комиссия за вывод: {WITHDRAW_FEE_PERCENT}%\n"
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
    await bot.send_message(call.from_user.id, economy_text(await get_economy(), await checks_total()))


@admin_router.message(Command("economy"))
async def cmd_economy(message: Message) -> None:
    await message.answer(economy_text(await get_economy(), await checks_total()))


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
