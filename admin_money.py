"""Админка: каналы обязательной подписки, ручное изменение баланса, возвраты."""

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
from db_wallet import get_payment, get_wallet, refund_payment_in_db
from db_tasks import add_sponsor, delete_sponsor, list_sponsors, set_sponsor_target
from subscription import MAIN_CHANNEL, invalidate_channels
from admin_main import admin_router


# ---------- Каналы обязательной подписки ----------

CHANNELS_HELP = (
    "Добавить: <code>/addchannel @username</code>\n"
    "С лимитом подписчиков: <code>/addchannel @username 500</code> — когда через бота подпишутся 500 человек, "
    "канал сам уберётся из ОП\n"
    "Приватный канал/чат: <code>/addchannel -100123 https://t.me/+ссылка 500</code>\n"
    "Поменять лимит: <code>/setlimit -100123 1000</code> (0 — без лимита)\n"
    "Удалить: <code>/delchannel -100123</code>\n\n"
    "Сначала добавь бота в администраторы канала/чата, иначе он не сможет проверять подписку.\n"
    "<i>Считаются только те, кто подписался после того, как бот показал им канал.</i>"
)


def _limit_text(sponsor) -> str:
    if sponsor.target:
        return f" — {sponsor.joined}/{sponsor.target} подп."
    return f" — без лимита ({sponsor.joined} подп. через бота)" if sponsor.joined else " — без лимита"


@admin_router.callback_query(F.data == "adm_channels")
async def adm_channels(call: CallbackQuery, bot: Bot) -> None:
    await call.answer()
    lines = [f"1. {escape(MAIN_CHANNEL.title)} <code>{CHANNEL_ID}</code> — основной (из CHANNEL_ID)"]
    for i, sponsor in enumerate(await list_sponsors(), start=2):
        lines.append(f"{i}. {escape(sponsor.title)} <code>{sponsor.chat_id}</code>{_limit_text(sponsor)}")
    await bot.send_message(
        call.from_user.id,
        "📢 <b>Каналы и чаты обязательной подписки</b>\n\n" + "\n".join(lines) + "\n\n" + CHANNELS_HELP,
    )


@admin_router.message(Command("addchannel"))
async def cmd_addchannel(message: Message, command: CommandObject, bot: Bot) -> None:
    args = (command.args or "").split()
    if not args:
        await message.answer(CHANNELS_HELP)
        return
    url_arg = next((a for a in args[1:] if a.startswith(("https://", "http://"))), None)
    limit_args = [a for a in args[1:] if a.isdigit()]
    other = [a for a in args[1:] if a != url_arg and a not in limit_args]
    if other or len(limit_args) > 1:
        await message.answer("Не понял параметры.\n\n" + CHANNELS_HELP)
        return
    target = int(limit_args[0]) if limit_args else 0
    try:
        ref = _parse_chat_ref(args[0])
    except ConfigError:
        await message.answer("Для приватного канала укажи числовой ID и ссылку: "
                             "<code>/addchannel -100123 https://t.me/+ссылка</code>")
        return
    try:
        chat = await bot.get_chat(ref)
    except TelegramAPIError:
        await message.answer("Не нашёл канал. Сначала добавь бота в администраторы этого канала.")
        return
    if chat.id == subscription._main_chat_numeric_id:
        await message.answer("Это основной канал — он и так обязательный.")
        return
    me = await bot.me()
    try:
        is_admin = (await bot.get_chat_member(chat.id, me.id)).status == ChatMemberStatus.ADMINISTRATOR
    except TelegramAPIError:
        is_admin = False
    if not is_admin:
        await message.answer("Бот не админ в этом канале — добавь его в администраторы и повтори.")
        return
    if url_arg:
        url = url_arg
    elif chat.username:
        url = f"https://t.me/{chat.username}"
    else:
        try:
            url = (await bot.create_chat_invite_link(chat.id, name="ОП")).invite_link
        except TelegramAPIError:
            await message.answer("Канал приватный: пришли ссылку-приглашение вторым параметром.")
            return
    if not await add_sponsor(chat.id, chat.title or "Канал", url, target):
        await message.answer("Этот канал уже в списке. Поменять лимит: "
                             f"<code>/setlimit {chat.id} {target or 500}</code>")
        return
    invalidate_channels()
    limit_note = (f"\nЛимит: <b>{target}</b> подписчиков — потом канал сам уберётся из ОП, я напишу."
                  if target else "\nБез лимита — убрать можно командой /delchannel.")
    await message.answer(f"✅ «{escape(chat.title or '')}» добавлен в обязательную подписку.{limit_note}")


@admin_router.message(Command("setlimit"))
async def cmd_setlimit(message: Message, command: CommandObject, bot: Bot) -> None:
    args = (command.args or "").split()
    if len(args) != 2 or not args[1].isdigit():
        await message.answer("Использование: <code>/setlimit -100123 1000</code> (0 — без лимита)")
        return
    chat_id = await _resolve_chat_id(bot, args[0])
    sponsor = await set_sponsor_target(chat_id, int(args[1])) if chat_id is not None else None
    if sponsor is None:
        await message.answer("Такого канала нет в списке ОП.")
        return
    if 0 < sponsor.target <= sponsor.joined:
        await delete_sponsor(chat_id)
        invalidate_channels()
        await message.answer(f"✅ «{escape(sponsor.title)}» уже набрал {sponsor.joined} подписчиков — "
                             f"убран из обязательной подписки.")
        return
    invalidate_channels()
    if sponsor.target:
        await message.answer(f"✅ Лимит «{escape(sponsor.title)}»: {sponsor.joined}/{sponsor.target}. "
                             f"Канал сам уберётся из ОП, когда наберёт лимит.")
    else:
        await message.answer(f"✅ У «{escape(sponsor.title)}» больше нет лимита.")


async def _resolve_chat_id(bot: Bot, raw: str) -> int | None:
    if _is_number(raw.lstrip("-")):
        return int(raw)
    try:
        return (await bot.get_chat(_parse_chat_ref(raw))).id
    except (TelegramAPIError, ConfigError):
        return None


@admin_router.message(Command("delchannel"))
async def cmd_delchannel(message: Message, command: CommandObject, bot: Bot) -> None:
    raw = (command.args or "").strip()
    if not raw:
        await message.answer("Использование: <code>/delchannel -100123</code> или <code>/delchannel @username</code>")
        return
    chat_id = await _resolve_chat_id(bot, raw)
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
        "<code>/user ID</code> — карточка пользователя",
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
