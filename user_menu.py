"""Пользователь: экраны меню (заработать, статистика, топ, задания, бонус, вывод)."""

from aiogram import Bot, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from config import (
    BONUS_REWARD,
    HOLD_HOURS,
    ONLY_NEW_SUBSCRIBERS,
    REF_REWARD,
    REF_TASKS_REQUIRED,
    WITHDRAW_FEE_PERCENT,
    WITHDRAW_MIN_REFS,
    WITHDRAW_OPTIONS,
    fmt,
    hold_period,
    plural,
)
from db_models import User
from db_users import (
    counted_friends,
    get_earned,
    get_top,
    get_top_balance,
    get_top_earnings,
    get_user_stats,
    register_user,
    withdraw_refs_missing,
)
from db_wallet import get_wallet, withdraw_fee
from keyboards import (
    BTN_BONUS,
    BTN_EARN,
    BTN_TASKS,
    BTN_WITHDRAW,
    BTN_BACK,
    OLD_BTN_LINK,
    OLD_BTN_STATS,
    OLD_BTN_TOP,
    btn,
    edit_or_send,
    kb,
    menu_button,
    ref_link,
    share_url,
    user_title,
)
from task_view import show_task
from user_start import gate_callback, gate_message, user_router


# ---------- Главное меню ----------

def ref_tasks_note() -> str:
    if not REF_TASKS_REQUIRED:
        return ""
    return f" и выполнит {REF_TASKS_REQUIRED} {plural(REF_TASKS_REQUIRED, 'задание', 'задания', 'заданий')}"


@user_router.message(menu_button(BTN_EARN, OLD_BTN_LINK))
@user_router.message(Command("link"))
async def earn_screen(message: Message, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    if not await gate_message(message, bot):
        return
    await register_user(message.from_user, None, was_member=True)
    link = await ref_link(bot, message.from_user.id)
    stats = await get_user_stats(message.from_user.id)
    notes = []
    if ONLY_NEW_SUBSCRIBERS:
        notes.append("уже подписанные раньше не считаются")
    if HOLD_HOURS > 0:
        notes.append(f"отписка раньше {hold_period()} — награда спишется")
    notes_line = "; ".join(notes)
    notes_text = f"\n<i>{notes_line[:1].upper()}{notes_line[1:]}.</i>" if notes else ""
    await message.answer(
        f"⭐ <b>+{fmt(REF_REWARD)}⭐ за каждого друга</b>\n\n"
        f"🔗 <code>{link}</code>\n\n"
        f"Друг засчитывается, когда подпишется на каналы{ref_tasks_note()}.{notes_text}\n\n"
        f"👥 Друзей засчитано: <b>{stats.invited_counted}</b>"
        + (f"\n⏳ Ещё выполняют условия: <b>{stats.invited_waiting}</b>" if stats.invited_waiting else "")
        + (f"\n🚫 Не засчитано (похоже на накрутку): <b>{stats.invited_fraud}</b>" if stats.invited_fraud else "")
        + (f"\n🔒 Вывод откроется на {WITHDRAW_MIN_REFS} друзьях"
           if 0 < WITHDRAW_MIN_REFS and stats.invited_counted < WITHDRAW_MIN_REFS else ""),
        reply_markup=kb(
            [btn("📋 Копировать ссылку", copy=link, style="primary")],
            [btn("📤 Отправить друзьям", url=share_url(link), style="success")],
            [btn("🏆 Топ рефоводов", "top:ref")],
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


def tops_kb(back: bool = False) -> InlineKeyboardMarkup:
    rows = [
        [btn(TOP_KINDS["bal"], "top:bal")],
        [btn(TOP_KINDS["ref"], "top:ref"), btn(TOP_KINDS["earn"], "top:earn")]
    ]
    if back:
        rows.append([btn(BTN_BACK, "info", style="danger")])
    return kb(*rows)


async def top_text(kind: str, user_id: int) -> str:
    medals = {1: "🥇", 2: "🥈", 3: "🥉"}
    rows: list[tuple[User, str]] = []
    if kind == "bal":
        rows = [(u, f"{fmt(u.balance)}⭐") for u in await get_top_balance(10)]
        wallet = await get_wallet(user_id)
        mine = f"{fmt(wallet.balance)}⭐"
    elif kind == "earn":
        rows = [(u, f"{fmt(amount)}⭐") for u, amount in await get_top_earnings(10)]
        mine = f"{fmt(await get_earned(user_id))}⭐"
    else:
        kind = "ref"
        rows = [(u, f"{u.points} {plural(u.points, 'друг', 'друга', 'друзей')}") for u in await get_top(10)]
        have = await counted_friends(user_id)
        mine = f"{have} {plural(have, 'друг', 'друга', 'друзей')}"
    lines = [f"<b>{TOP_KINDS[kind]}</b>"]
    if kind == "earn":
        lines.append("<i>задания, друзья и бонусы</i>")
    lines.append("")
    if rows:
        lines += [f"{medals.get(i, f'{i}.')} {user_title(u.username, u.first_name, u.id)} — {value}"
                  for i, (u, value) in enumerate(rows, start=1)]
    else:
        lines.append("Пока пусто — стань первым!")
    lines.append(f"\nУ тебя: <b>{mine}</b>")
    return "\n".join(lines)


@user_router.message(menu_button(OLD_BTN_TOP))
@user_router.message(Command("top"))
async def top_referrers(message: Message, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    if not await gate_message(message, bot):
        return
    await message.answer(await top_text("ref", message.from_user.id), reply_markup=tops_kb(back=True))


@user_router.callback_query(F.data == "top")
@user_router.callback_query(F.data.startswith("top:"))
async def top_callback(call: CallbackQuery, bot: Bot) -> None:
    await call.answer()
    kind = (call.data or "").partition(":")[2] or "ref"
    text_ = await top_text(kind, call.from_user.id)
    markup = tops_kb(back=True)
    if call.data == "top":   # старая кнопка — новым сообщением
        await bot.send_message(call.from_user.id, text_, reply_markup=markup)
    else:
        await edit_or_send(call, bot, text_, markup)


@user_router.message(menu_button(BTN_TASKS))
@user_router.message(Command("tasks"))
async def tasks_screen(message: Message, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    if not await gate_message(message, bot):
        return
    await register_user(message.from_user, None, was_member=True)
    await show_task(bot, message.from_user.id)


@user_router.message(menu_button(BTN_BONUS))
@user_router.message(Command("bonus"))
async def bonus_screen(message: Message, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    if not await gate_message(message, bot):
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


def withdraw_lock_line(have: int) -> str:
    return (f"🔒 Вывод откроется, когда засчитается <b>{WITHDRAW_MIN_REFS}</b> "
            f"{plural(WITHDRAW_MIN_REFS, 'друг', 'друга', 'друзей')}. Сейчас: <b>{have}/{WITHDRAW_MIN_REFS}</b>")


async def withdraw_view(bot: Bot, user_id: int) -> tuple[str, InlineKeyboardMarkup]:
    have, missing = await withdraw_refs_missing(user_id)
    if missing:
        wallet = await get_wallet(user_id)
        link = await ref_link(bot, user_id)
        text_ = (
            "💸 <b>Вывод звёзд</b>\n\n"
            f"На балансе: <b>{fmt(wallet.balance)}⭐</b>\n\n"
            f"{withdraw_lock_line(have)}\n\n"
            f"🔗 <code>{link}</code>"
        )
        return text_, kb([btn("📤 Пригласить друзей", url=share_url(link), style="success")])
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
        "Выбери сумму 👇"
    )
    return text_, kb(*[options[i:i + 2] for i in range(0, len(options), 2)])


@user_router.message(menu_button(BTN_WITHDRAW))
async def withdraw_screen(message: Message, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    if not await gate_message(message, bot):
        return
    await register_user(message.from_user, None, was_member=True)
    text_, markup = await withdraw_view(bot, message.from_user.id)
    await message.answer(text_, reply_markup=markup)


@user_router.callback_query(F.data == "withdraw")
async def withdraw_callback(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    if not await gate_callback(call, bot):
        return
    await call.answer()
    text_, markup = await withdraw_view(bot, call.from_user.id)
    await edit_or_send(call, bot, text_, markup)