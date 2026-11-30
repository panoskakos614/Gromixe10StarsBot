"""Пользователь: роутер, состояния форм, /start, засчитывание друга, оплата Stars."""

import time
from html import escape

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message, PreCheckoutQuery, User as TgUser

from config import (
    ADMIN_IDS,
    FRAUD_SCORE,
    GAMES_ENABLED,
    HOLD_HOURS,
    MAX_REFS_PER_HOUR,
    ONLY_NEW_SUBSCRIBERS,
    REF_REWARD,
    REF_TASKS_REQUIRED,
    SUPPORT_CONTACT,
    WITHDRAW_FEE_PERCENT,
    WITHDRAW_MIN_REFS,
    fmt,
    hold_period,
    log,
    plural,
)
from utils import notify_admins, safe_send
from db_users import CreditResult, credit_referral, get_user, register_user
from db_wallet import credit_payment, get_payment
from db_checks import CheckResult, activate_check
from antifraud import FARM_ALERT_COUNT, _farm_alerts, assess_user, fraud_referrals, mark_referral_fraud
from subscription import check_access
from keyboards import (
    SUBSCRIBE_TEXT,
    fake_reason,
    main_menu,
    parse_referrer,
    subscribe_kb,
    user_link,
    user_title,
)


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


async def gate_message(message: Message, bot: Bot) -> bool:
    """True — доступ есть. Иначе показывает каналы для подписки."""
    missing, _ = await check_access(bot, message.from_user.id)
    if not missing:
        return True
    await message.answer(SUBSCRIBE_TEXT, reply_markup=subscribe_kb(missing))
    return False


async def gate_callback(call: CallbackQuery, bot: Bot) -> bool:
    missing, _ = await check_access(bot, call.from_user.id)
    if not missing:
        return True
    await call.answer("Сначала подпишись на каналы 👇")
    await bot.send_message(call.from_user.id, SUBSCRIBE_TEXT, reply_markup=subscribe_kb(missing))
    return False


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

    if is_new and user.referrer_id and already_member and ONLY_NEW_SUBSCRIBERS:
        await safe_send(
            bot, user.referrer_id,
            f"По твоей ссылке зашёл {user_title(tg_user.username, tg_user.first_name, tg_user.id)}, "
            f"но не засчитан: уже был подписан на каналы раньше.",
        )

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
    if verified:
        await try_credit(bot, tg_user)
    await message.answer(
        WELCOME_TEXT.format(name=escape(tg_user.first_name or "друг"), ref=fmt(REF_REWARD)),
        reply_markup=main_menu(),
    )
    if check_code:
        await redeem_check(bot, tg_user, check_code)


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
              "Вопросы по оплате — /paysupport."]
    await message.answer("📜 <b>Правила</b>\n\n" + "\n".join(f"{i}. {r}" for i, r in enumerate(rules, 1)))
