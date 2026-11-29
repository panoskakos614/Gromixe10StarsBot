"""Пользователь: баланс, кабинет заказчика, проверка подписки, бонус дня, вывод, пополнение, чеки."""

from datetime import timedelta
from html import escape

from aiogram import Bot, F
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, LabeledPrice, Message

from config import (
    BONUS_REWARD,
    FRAUD_SCORE,
    MAX_TOPUP,
    MIN_TOPUP,
    REF_REWARD,
    REF_TASKS_REQUIRED,
    TOPUP_BONUS,
    WITHDRAW_FEE_PERCENT,
    WITHDRAW_MIN_REFS,
    WITHDRAW_OPTIONS,
    fmt,
    hold_period,
    plural,
    topup_bonus,
    utcnow,
)
from db_users import (
    claim_bonus,
    get_user,
    register_user,
    withdraw_refs_missing,
    withdraw_refs_tasks_status,
)
from db_wallet import activate_promo, create_withdrawal, get_wallet, withdraw_fee
from antifraud import current_risk
from subscription import check_access
from keyboards import (
    BTN_BALANCE,
    BTN_CABINET,
    TOPUP_PRESETS,
    btn,
    cb_int,
    edit_or_send,
    kb,
    main_menu,
    menu_button,
    subscribe_kb,
    BANNER_URL,
)
from admin_cards import send_withdrawal_card
from user_start import TopupForm, WELCOME_TEXT, gate_callback, gate_message, try_credit, user_router


# ---------- Мой баланс ----------

async def balance_view(user_id: int) -> tuple[str, InlineKeyboardMarkup]:
    wallet = await get_wallet(user_id)
    lines = [
        "💰 <b>ФИНАНСОВЫЙ БАЛАНС</b>\n",
        f"Доступно: <b>{fmt(wallet.balance)}⭐</b>",
        f"✅ К выводу/трате: <b>{fmt(max(wallet.available, 0))}⭐</b>",
    ]
    if wallet.hold:
        lines.append(f"🔒 На проверке: {fmt(wallet.hold)}⭐ — разблокируются через {hold_period()}, "
                     f"если не будет отписок")
    if wallet.bonus > 0:
        lines.append(f"🎁 Бонусные: {fmt(wallet.bonus)}⭐ — только на заказ заданий")
    if wallet.pending:
        lines.append(f"⏳ В обработке: {fmt(wallet.pending)}⭐")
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
    if BANNER_URL:
        await message.answer_photo(photo=BANNER_URL, caption=text_, reply_markup=markup)
    else:
        await message.answer(text_, reply_markup=markup)


@user_router.callback_query(F.data == "balance")
async def balance_callback(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    if not await gate_callback(call, bot):
        return
    text_, markup = await balance_view(call.from_user.id)
    await call.answer("Обновлено ✅")
    await edit_or_send(call, bot, text_, markup, photo_url=BANNER_URL)


async def cabinet_text(user_id: int) -> str:
    wallet = await get_wallet(user_id)
    hold_line = f"\n🔒 Из них на проверке: {fmt(wallet.hold)}⭐" if wallet.hold else ""
    return (
        "📢 <b>ПРОДВИЖЕНИЕ</b>\n\n"
        f"💰 Баланс: <b>{fmt(wallet.balance)}⭐</b>{hold_line}\n"
        + (f"🎁 Бонусные: <b>{fmt(wallet.bonus)}⭐</b> — только на задания\n" if wallet.bonus > 0 else "")
        + "\nПодписчики в канал или запуски бота — оплата за результат."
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
    text = await cabinet_text(message.from_user.id)
    if BANNER_URL:
        await message.answer_photo(photo=BANNER_URL, caption=text, reply_markup=cabinet_kb())
    else:
        await message.answer(text, reply_markup=cabinet_kb())


@user_router.callback_query(F.data == "cabinet")
async def cabinet_callback(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    await call.answer()
    text = await cabinet_text(call.from_user.id)
    await edit_or_send(call, bot, text, cabinet_kb(), photo_url=BANNER_URL)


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

    await register_user(call.from_user, None, was_member=True)
    if verified:
        await try_credit(bot, call.from_user)
    await call.answer("Доступ разрешён ✅")
    if isinstance(call.message, Message):
        try:
            await call.message.delete()
        except TelegramAPIError:
            pass
    
    text = WELCOME_TEXT.format(name=escape(call.from_user.first_name or "друг"), ref=fmt(REF_REWARD))
    if BANNER_URL:
        await bot.send_photo(call.from_user.id, photo=BANNER_URL, caption=text, reply_markup=main_menu())
    else:
        await bot.send_message(call.from_user.id, text, reply_markup=main_menu())


# ---------- Ежедневный бонус ----------

@user_router.callback_query(F.data == "bonus_claim")
async def bonus_claim(call: CallbackQuery, bot: Bot) -> None:
    if not await gate_callback(call, bot):
        return
    if BONUS_REWARD <= 0:
        await call.answer("Бонус сейчас выключен")
        return
    user = await get_user(call.from_user.id)
    if user is None:
        await call.answer("Нажми /start")
        return
    if FRAUD_SCORE > 0 and await current_risk(bot, call.from_user) >= FRAUD_SCORE:
        await call.answer("🚫 Бонус недоступен: аккаунт не прошёл проверку. Если это ошибка — напиши в поддержку.",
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

@user_router.callback_query(F.data.startswith("wd:"))
async def withdraw_request(call: CallbackQuery, bot: Bot) -> None:
    if not await gate_callback(call, bot):
        return
    amount = cb_int(call.data)
    if amount not in WITHDRAW_OPTIONS:
        await call.answer("Эта сумма больше недоступна")
        return

    # 1. Проверка на минимальное количество засчитанных друзей
    have, missing = await withdraw_refs_missing(call.from_user.id)
    if missing:
        missing_text = f"{missing} {plural(missing, 'друга', 'друзей', 'друзей')}"
        alert_text = (
            f"❗ Тебе осталось пригласить {missing_text}!\n\n"
            f"👥 Пригласи их чтобы разблокировать вывод!\n\n"
            f"Ещё друзей засчитано: {have}, друзья засчитываются даже когда уже были в каналах или не прошли 5 заданий, но не дают звёзд на баланс"
        )
        await call.answer(alert_text, show_alert=True)
        return

    # 2. Проверка, что каждый засчитанный друг выполнил нужное число заданий
    ready, total, missing_tasks = await withdraw_refs_tasks_status(call.from_user.id)
    if missing_tasks:
        lines = [
            f"👥 <b>Для вывода каждый засчитанный реферал должен выполнить {REF_TASKS_REQUIRED}+ заданий.</b>",
            f"Готово: <b>{ready}/{total}</b>.",
            "",
            "❌ <b>Ещё не выполнили:</b>"
        ]
        for i, (name, count) in enumerate(missing_tasks, 1):
            lines.append(f"{i}. {escape(name)} — {count}/{REF_TASKS_REQUIRED}")
        lines.append("")
        lines.append("Выполни условие и нажми сумму вывода снова.")
        await bot.send_message(call.from_user.id, "\n".join(lines))
        await call.answer("❗ Условия вывода не выполнены.\nПодробности — в сообщении бота.", show_alert=True)
        return

    # 3. Создание заявки
    withdrawal, reason = await create_withdrawal(call.from_user.id, amount * 100)
    if reason == "pending":
        await call.answer("У тебя уже есть заявка в обработке. Дождись её 🙂", show_alert=True)
        return
    if reason == "no_money":
        wallet = await get_wallet(call.from_user.id)
        total = amount * 100 + withdraw_fee(amount * 100)
        need = f"Нужно {fmt(total)}⭐ (с комиссией {WITHDRAW_FEE_PERCENT}%). " if WITHDRAW_FEE_PERCENT else ""
        await call.answer(f"Недостаточно звёзд. {need}Доступно к выводу: {fmt(max(wallet.available, 0))}⭐",
                          show_alert=True)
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


# ---------- Чеки ----------

@user_router.message(Command("activate"))
async def activate_check(message: Message, command: CommandObject, bot: Bot) -> None:
    code = (command.args or "").strip().upper()
    if not code:
        await message.answer("Использование: <code>/activate КОД</code>")
        return
    ok, promo = await activate_promo(code, message.from_user.id)
    if not ok:
        if promo is None:
            await message.answer("❌ Чек не найден.")
        else:
            await message.answer("❌ Этот чек уже использован максимальное число раз.")
        return
    parts = []
    if promo.stars:
        parts.append(f"+{fmt(promo.stars)}⭐ на баланс")
    if promo.bonus:
        parts.append(f"+{fmt(promo.bonus)}⭐ активаций (на задания)")
    await message.answer("✅ <b>Чек активирован!</b>\n" + "\n".join(parts))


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
    
    text = (
        "💳 <b>ПОПОЛНЕНИЕ БАЛАНСА</b>\n\n"
        f"Текущий баланс: <b>{fmt(wallet.balance)}⭐</b> · минимум <b>{MIN_TOPUP}⭐</b> · зачисление сразу\n\n"
        f"{topup_bonus_text()}"
        "Выбери сумму для пополнения 👇"
    )
    await edit_or_send(call, bot, text, topup_kb(), photo_url=BANNER_URL)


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