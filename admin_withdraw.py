"""Админка: заявки на вывод и канал выплат."""

from html import escape

from aiogram import Bot, F
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramForbiddenError
from aiogram.types import CallbackQuery

from config import PAYOUTS_CHANNEL, PAYOUTS_CHAT, fmt, log
from utils import safe_send
from db_models import User, Withdrawal
from db_users import get_user
from db_wallet import pending_withdrawals, process_withdrawal
from keyboards import cb_int, edit_or_send
from admin_cards import withdrawal_card
from admin_main import admin_router


# ---------- Заявки на вывод ----------


@admin_router.callback_query(F.data == "adm_wd")
async def adm_withdrawals(call: CallbackQuery, bot: Bot) -> None:
    await call.answer()
    items = await pending_withdrawals()
    if not items:
        await bot.send_message(call.from_user.id, "💸 Заявок на вывод нет.")
        return
    for withdrawal in items:
        text_, markup = await withdrawal_card(withdrawal, bot)
        await bot.send_message(call.from_user.id, text_, reply_markup=markup)


# ---------- Канал выплат ----------

PAYOUTS_ADMIN_HINT = ("Добавь бота в канал выплат ({channel}) администратором с правом «Публикация сообщений» — "
                      "тогда каждая подтверждённая выплата будет появляться там автоматически.")


def payout_post_text(withdrawal: Withdrawal, user: User | None) -> str:
    if user is not None and user.username:
        who = f"@{escape(user.username)}"
    else:
        who = escape((user.first_name if user else None) or "Пользователь")
    return (
        f"✅ Заявка #{withdrawal.id}\n\n"
        f"👤 {who} | {withdrawal.user_id}\n"
        f"💫 Сумма: {fmt(withdrawal.amount)} ⭐\n\n"
        f"🔄 Статус: Выплачено ✅"
    )


async def post_payout(bot: Bot, withdrawal: Withdrawal) -> str | None:
    """Публикует подтверждённую выплату в канал выплат. Возвращает текст ошибки или None."""
    if PAYOUTS_CHAT is None:
        return None
    try:
        await bot.send_message(PAYOUTS_CHAT, payout_post_text(withdrawal, await get_user(withdrawal.user_id)))
    except TelegramAPIError as e:
        log.warning("Не удалось опубликовать выплату #%s в %s: %s", withdrawal.id, PAYOUTS_CHAT, e)
        return str(e)
    return None


async def can_post_payouts(bot: Bot) -> bool | None:
    """True — бот может постить в канал выплат, False — нет, None — Telegram сейчас не ответил."""
    try:
        me = await bot.me()
        member = await bot.get_chat_member(PAYOUTS_CHAT, me.id)
    except (TelegramBadRequest, TelegramForbiddenError):
        return False
    except TelegramAPIError:
        return None
    return member.status == ChatMemberStatus.ADMINISTRATOR and getattr(member, "can_post_messages", None) is not False


@admin_router.callback_query(F.data.startswith("wd_ok:"))
async def adm_wd_paid(call: CallbackQuery, bot: Bot) -> None:
    withdrawal = await process_withdrawal(cb_int(call.data) or 0, approve=True)
    if withdrawal is None:
        await call.answer("Уже обработано")
        return
    await call.answer("Отмечено как выплачено")
    await safe_send(bot, withdrawal.user_id,
                    f"🎉 Заявка #{withdrawal.id} выполнена: <b>{fmt(withdrawal.amount)}⭐</b> отправлены!")
    error = await post_payout(bot, withdrawal)
    note = " Пост в канале выплат ✅" if PAYOUTS_CHAT is not None and error is None else ""
    await edit_or_send(call, bot, f"✅ Заявка #{withdrawal.id} на {fmt(withdrawal.amount)}⭐ выплачена.{note}")
    if error:
        await bot.send_message(
            call.from_user.id,
            f"⚠️ Пост о выплате #{withdrawal.id} в канал не отправлен: <code>{escape(error)}</code>\n\n"
            + PAYOUTS_ADMIN_HINT.format(channel=escape(PAYOUTS_CHANNEL)),
        )


@admin_router.callback_query(F.data.startswith("wd_no:"))
async def adm_wd_reject(call: CallbackQuery, bot: Bot) -> None:
    withdrawal = await process_withdrawal(cb_int(call.data) or 0, approve=False)
    if withdrawal is None:
        await call.answer("Уже обработано")
        return
    await call.answer("Отклонено")
    back = fmt(withdrawal.amount + withdrawal.fee)
    await edit_or_send(call, bot, f"❌ Заявка #{withdrawal.id} отклонена, {back}⭐ вернули на баланс.")
    await safe_send(bot, withdrawal.user_id, f"Заявка #{withdrawal.id} отклонена, {back}⭐ вернулись на баланс.")
