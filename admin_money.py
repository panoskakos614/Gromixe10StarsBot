"""Админка: каналы обязательной подписки, ручное изменение баланса, возвраты, чеки."""

import re
from html import escape

from aiogram import Bot, F
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery, Message

import subscription
from config import CHANNEL_ID, ConfigError, _is_number, _parse_chat_ref, fmt
from utils import safe_send
from db_users import add_balance
from db_wallet import (
    create_promo,
    get_payment,
    get_wallet,
    list_promos,
    refund_payment_in_db,
)
from db_tasks import add_sponsor, delete_sponsor, list_sponsors
from subscription import MAIN_CHANNEL, invalidate_channels
from admin_main import admin_router


# ---------- Каналы обязательной подписки ----------

@admin_router.callback_query(F.data == "adm_channels")
async def adm_channels(call: CallbackQuery, bot: Bot) -> None:
    await call.answer()
    lines = [f"1. {escape(MAIN_CHANNEL.title)} <code>{CHANNEL_ID}</code> — основной (из CHANNEL_ID)"]
    for i, sponsor in enumerate(await list_sponsors(), start=2):
        limit = (f", набрано {sponsor.done_count}/{sponsor.quantity}"
                 if sponsor.quantity > 0 else ", без лимита")
        lines.append(f"{i}. {escape(sponsor.title)} <code>{sponsor.chat_id}</code>{limit}")
    await bot.send_message(
        call.from_user.id,
        "📢 <b>Каналы обязательной подписки</b>\n\n" + "\n".join(lines) + "\n\n"
        "Добавить: <code>/addchannel @username</code>, "
        "<code>/addchannel -100123 https://t.me/+ссылка 100</code> — "
        "последнее число — сколько подписчиков нужно набрать (0 или пусто — без лимита).\n"
        "Удалить: <code>/delchannel -100123</code>\n\n"
        "Сначала добавь бота в администраторы канала, иначе он не сможет проверять подписку.",
    )


@admin_router.message(Command("addchannel"))
async def cmd_addchannel(message: Message, command: CommandObject, bot: Bot) -> None:
    args = (command.args or "").split()
    if not args:
        await message.answer("Использование: <code>/addchannel @username</code>, "
                             "<code>/addchannel -100123 https://t.me/+ссылка</code> "
                             "или <code>/addchannel -100123 https://t.me/+ссылка 100</code>")
        return
    try:
        ref = _parse_chat_ref(args[0])
    except ConfigError:
        await message.answer("Для приватного канала укажи числовой ID и ссылку: "
                             "<code>/addchannel -100123 https://t.me/+ссылка 100</code>")
        return
    try:
        chat = await bot.get_chat(ref)
    except TelegramAPIError:
        await message.answer("Не нашёл канал. Сначала добавь бота в администраторы этого канала.")
        return
    if chat.id == subscription._main_chat_numeric_id:
        await message.answer("Это основной канал — он и так обязательный.")
        return

    quantity = 0
    url: str | None = None
    for arg in args[1:]:
        if arg.startswith(("https://", "http://")):
            url = arg
        elif _is_number(arg.lstrip("-")):
            quantity = max(int(arg), 0)

    me = await bot.me()
    try:
        is_admin = (await bot.get_chat_member(chat.id, me.id)).status == ChatMemberStatus.ADMINISTRATOR
    except TelegramAPIError:
        is_admin = False
    if not is_admin:
        await message.answer("Бот не админ в этом канале — добавь его в администраторы и повтори.")
        return
    if url is None:
        if chat.username:
            url = f"https://t.me/{chat.username}"
        else:
            try:
                url = (await bot.create_chat_invite_link(chat.id, name="ОП")).invite_link
            except TelegramAPIError:
                await message.answer("Канал приватный: пришли ссылку-приглашение вторым параметром.")
                return
    if not url.startswith(("https://", "http://")):
        await message.answer("Ссылка должна начинаться с https:// — например https://t.me/+abcdef")
        return

    if not await add_sponsor(chat.id, chat.title or "Канал", url, quantity):
        await message.answer("Этот канал уже в списке.")
        return
    invalidate_channels()
    limit_note = f", нужно подписчиков: {quantity}" if quantity > 0 else ""
    await message.answer(f"✅ Канал «{escape(chat.title or '')}» добавлен в обязательную подписку{limit_note}.")


@admin_router.message(Command("delchannel"))
async def cmd_delchannel(message: Message, command: CommandObject, bot: Bot) -> None:
    raw = (command.args or "").strip()
    if not raw:
        await message.answer("Использование: <code>/delchannel -100123</code> или <code>/delchannel @username</code>")
        return
    chat_id: int | None = None
    if _is_number(raw.lstrip("-")):
        chat_id = int(raw)
    else:
        try:
            chat_id = (await bot.get_chat(_parse_chat_ref(raw))).id
        except (TelegramAPIError, ConfigError):
            chat_id = None
    if chat_id is None or not await delete_sponsor(chat_id):
        await message.answer("Такого канала нет в списке ОП.")
        return
    invalidate_channels()
    await message.answer("✅ Канал убран из обязательной подписки.")


# ---------- Балансы и возвраты ----------

@admin_router.callback_query(F.data == "adm_money")
async def adm_money(call: CallbackQuery, bot: Bot) -> None:
    await call.answer()
    await bot.send_message(
        call.from_user.id,
        "💰 <b>Балансы</b>\n\n"
        "<code>/addbalance ID 10</code> — начислить 10⭐\n"
        "<code>/addbalance ID -10</code> — списать 10⭐\n"
        "<code>/refund CHARGE_ID</code> — вернуть пользователю оплату Telegram Stars "
        "(CHARGE_ID приходит в уведомлении о пополнении)\n"
        "<code>/user ID</code> — карточка пользователя\n\n"
        "🎟 <b>Чеки</b>\n"
        "<code>/newcheck 100</code> — чек на 100⭐\n"
        "<code>/newcheck 100 50</code> — чек на 100⭐ и 50 активаций\n"
        "<code>/newcheck 100 50 5</code> — то же, но на 5 использований\n"
        "<code>/checks</code> — последние чеки",
    )


@admin_router.message(Command("addbalance"))
async def cmd_addbalance(message: Message, command: CommandObject) -> None:
    parts = (command.args or "").split()
    match = re.fullmatch(r"-?\d+(?:[.,]\d{1,2})?", parts[1]) if len(parts) == 2 else None
    if len(parts) != 2 or not _is_number(parts[0]) or match is None:
        await message.answer("Использование: <code>/addbalance 123456789 10</code> (или -10, чтобы списать)")
        return
    cents = round(float(parts[1].replace(",", ".")) * 100)
    if not await add_balance(int(parts[0]), cents):
        await message.answer("Пользователь не найден.")
        return
    wallet = await get_wallet(int(parts[0]))
    await message.answer(f"Готово. Баланс <code>{parts[0]}</code>: {fmt(wallet.balance)}⭐")


@admin_router.message(Command("refund"))
async def cmd_refund(message: Message, command: CommandObject, bot: Bot) -> None:
    charge_id = (command.args or "").strip()
    if not charge_id:
        await message.answer("Использование: <code>/refund CHARGE_ID</code>")
        return
    payment = await get_payment(charge_id)
    if payment is None:
        await message.answer("Платёж не найден.")
        return
    if payment.refunded:
        await message.answer("Этот платёж уже возвращён.")
        return
    try:
        await bot.refund_star_payment(user_id=payment.user_id, telegram_payment_charge_id=charge_id)
    except TelegramAPIError as e:
        await message.answer(f"Telegram не дал вернуть платёж: {escape(str(e))}")
        return
    await refund_payment_in_db(charge_id)
    await message.answer(f"✅ Возвращено {payment.amount}⭐ пользователю <code>{payment.user_id}</code>, "
                         f"с его баланса списано столько же"
                         + (f" и бонус {fmt(payment.bonus)}⭐." if payment.bonus else "."))
    await safe_send(bot, payment.user_id, f"↩️ Оплата {payment.amount}⭐ возвращена.")


# ---------- Чеки ----------

@admin_router.message(Command("newcheck"))
async def cmd_newcheck(message: Message, command: CommandObject) -> None:
    parts = (command.args or "").split()
    if not parts:
        await message.answer(
            "Использование:\n"
            "<code>/newcheck 100</code> — чек на 100⭐\n"
            "<code>/newcheck 100 50</code> — 100⭐ и 50 активаций\n"
            "<code>/newcheck 100 50 5</code> — то же на 5 использований"
        )
        return
    try:
        stars = round(float(parts[0].replace(",", ".")) * 100)
        bonus = round(float(parts[1].replace(",", ".")) * 100) if len(parts) > 1 else 0
        max_uses = int(parts[2]) if len(parts) > 2 else 1
    except ValueError:
        await message.answer("Неверный формат. Пример: <code>/newcheck 100 50 3</code>")
        return
    if stars < 0 or bonus < 0 or max_uses < 1:
        await message.answer("Числа должны быть положительными.")
        return
    promo = await create_promo(stars, bonus, max_uses, message.from_user.id)
    await message.answer(
        f"🎟 <b>Чек создан</b>\n\n"
        f"Код: <code>{promo.code}</code>\n"
        f"Звёзды: {fmt(promo.stars)}⭐\n"
        f"Активации: {fmt(promo.bonus)}⭐\n"
        f"Использований: {promo.max_uses}\n\n"
        f"Пользователь активирует: <code>/activate {promo.code}</code>",
    )


@admin_router.message(Command("checks"))
async def cmd_checks(message: Message) -> None:
    promos = await list_promos(20)
    if not promos:
        await message.answer("Чеков пока нет. Создай: <code>/newcheck 100 50</code>")
        return
    lines = ["🎟 <b>Последние чеки</b>\n"]
    for p in promos:
        state = "✅" if p.used_count < p.max_uses else "⛔"
        parts = []
        if p.stars:
            parts.append(f"{fmt(p.stars)}⭐")
        if p.bonus:
            parts.append(f"{fmt(p.bonus)} активаций")
        lines.append(
            f"{state} <code>{p.code}</code> — " + ", ".join(parts) +
            f" · использован {p.used_count}/{p.max_uses}"
        )
    await message.answer("\n".join(lines))


@admin_router.callback_query(F.data == "adm_checks")
async def adm_checks(call: CallbackQuery, bot: Bot) -> None:
    await call.answer()
    await cmd_checks(call.message if isinstance(call.message, Message) else None) if False else None
    promos = await list_promos(20)
    if not promos:
        await bot.send_message(call.from_user.id, "Чеков пока нет. Создай: <code>/newcheck 100 50</code>")
        return
    lines = ["🎟 <b>Последние чеки</b>\n"]
    for p in promos:
        state = "✅" if p.used_count < p.max_uses else "⛔"
        parts = []
        if p.stars:
            parts.append(f"{fmt(p.stars)}⭐")
        if p.bonus:
            parts.append(f"{fmt(p.bonus)} активаций")
        lines.append(
            f"{state} <code>{p.code}</code> — " + ", ".join(parts) +
            f" · использован {p.used_count}/{p.max_uses}"
        )
    await bot.send_message(call.from_user.id, "\n".join(lines))