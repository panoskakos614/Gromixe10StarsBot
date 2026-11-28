"""Карточки для админов: задание на модерации и заявка на вывод."""

from html import escape

from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup
from sqlalchemy import func, select

from config import fmt
from utils import notify_admins
from db_models import Payment, Session, Task, User, Withdrawal
from db_users import get_user, get_user_stats
from db_wallet import get_wallet
from antifraud import assess_user
from keyboards import btn, kb, task_kind_name, user_link


def moderation_card(task: Task, owner: User | None) -> tuple[str, InlineKeyboardMarkup]:
    text_ = (
        f"🛂 <b>Задание #{task.id} на модерации</b>\n\n"
        f"Тип: {task_kind_name(task.kind)}\n"
        f"Цель: <a href=\"{escape(task.url)}\">{escape(task.title)}</a>\n"
        f"Количество: {task.quantity}\n"
        f"Оплачено: {fmt(task.quantity * task.price)}⭐\n"
        f"Заказчик: {user_link(owner, task.owner_id)}"
    )
    return text_, kb([btn("✅ Одобрить", f"mod_ok:{task.id}", style="success"),
                      btn("❌ Отклонить", f"mod_no:{task.id}", style="danger")])
async def send_moderation_card(bot: Bot, task: Task) -> None:
    text_, markup = moderation_card(task, await get_user(task.owner_id))
    await notify_admins(bot, text_, reply_markup=markup)
async def withdrawal_card(withdrawal: Withdrawal, bot: Bot) -> tuple[str, InlineKeyboardMarkup]:
    risk = await assess_user(bot, withdrawal.user_id)
    user = await get_user(withdrawal.user_id)
    stats = await get_user_stats(withdrawal.user_id)
    wallet = await get_wallet(withdrawal.user_id)
    async with Session() as session:
        topups = int(await session.scalar(select(func.coalesce(func.sum(Payment.amount), 0)).where(
            Payment.user_id == withdrawal.user_id, Payment.refunded.is_(False))) or 0)
    registered = f"{user.created_at:%Y-%m-%d}" if user else "?"
    text_ = (
        f"💸 <b>Заявка на вывод #{withdrawal.id}</b>\n\n"
        f"Пользователь: {user_link(user, withdrawal.user_id)}\n"
        f"Сумма: <b>{fmt(withdrawal.amount)}⭐</b> (комиссия бота {fmt(withdrawal.fee)}⭐)\n\n"
        f"Зарегистрирован: {registered}\n"
        f"Засчитано друзей: {stats.invited_counted if stats else 0}"
        f" (отсеяно как накрутка: {stats.invited_fraud if stats else 0})\n"
        f"🛡 Риск накрутки: {risk.score}/100 — {escape(risk.text)}\n"
        f"Выполнено заданий: {stats.tasks_done if stats else 0}\n"
        f"Пополнял: {topups}⭐\n"
        f"Остаток на балансе: {fmt(wallet.balance)}⭐ (на проверке {fmt(wallet.hold)}⭐)\n\n"
        "Проверь, нет ли накрутки, отправь звёзды или подарок вручную и нажми «Выплачено»."
    )
    return text_, kb([btn("✅ Выплачено", f"wd_ok:{withdrawal.id}", style="success"),
                      btn("❌ Отклонить", f"wd_no:{withdrawal.id}", style="danger")])
async def send_withdrawal_card(bot: Bot, withdrawal: Withdrawal) -> None:
    text_, markup = await withdrawal_card(withdrawal, bot)
    await notify_admins(bot, text_, reply_markup=markup)
