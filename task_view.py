"""Показ заданий исполнителю: поиск следующего задания и карточка задания."""

import time
from html import escape

from aiogram import Bot
from aiogram.types import CallbackQuery, InlineKeyboardMarkup

from config import HOLD_HOURS, fmt, hold_period
from utils import safe_send
from db_models import T_ACTIVE, T_PAUSED, Task
from db_tasks import change_task_status, next_task_for, skip_task
from antifraud import _task_shown
from subscription import bot_is_admin, member_status
from keyboards import btn, edit_or_send, kb


async def find_next_task(bot: Bot, user_id: int) -> Task | None:
    """Ищет задание для пользователя. Каналы, где он уже подписан, пропускаем — за них не платим."""
    for _ in range(15):
        task = await next_task_for(user_id)
        if task is None:
            return None
        if task.kind == "channel":
            status = await member_status(bot, task.chat_id, user_id)
            if status is None:
                if await bot_is_admin(bot, task.chat_id) is not False:
                    return None  # временный сбой Telegram — задания покажем чуть позже
                # Бота убрали из админов канала — задание на паузу, заказчику сообщение
                if await change_task_status(task.id, T_PAUSED, (T_ACTIVE,)):
                    await safe_send(
                        bot, task.owner_id,
                        f"⏸ Задание #{task.id} на паузе: бот больше не может проверять подписчиков "
                        f"канала «{escape(task.title)}». Верни бота в админы канала и нажми "
                        f"«Продолжить» в «Мои задания».",
                    )
                continue
            if status:
                await skip_task(task.id, user_id)
                continue
        return task
    return None
def task_card(task: Task) -> tuple[str, InlineKeyboardMarkup]:
    if task.kind == "channel":
        hold = f"\n<i>Не отписывайся {hold_period()}, иначе награда спишется.</i>" if HOLD_HOURS > 0 else ""
        text_ = (
            f"🎯 Подпишись на <b>«{escape(task.title)}»</b> и нажми «Проверить»\n"
            f"Награда: <b>+{fmt(task.reward)}⭐</b>{hold}"
        )
        markup = kb(
            [btn("🔗 Открыть канал", url=task.url, style="primary"), btn("✅ Проверить", f"tdone:{task.id}", style="success")],
            [btn("⏭ Пропустить", f"tskip:{task.id}", style="danger")],
        )
    else:
        text_ = (
            f"🎯 Запусти бота <b>{escape(task.title)}</b> и перешли сюда любое его сообщение\n"
            f"Награда: <b>+{fmt(task.reward)}⭐</b>"
        )
        markup = kb(
            [btn("🔗 Открыть бота", url=task.url, style="primary")],
            [btn("⏭ Пропустить", f"tskip:{task.id}", style="danger")],
        )
    return text_, markup
async def show_task(bot: Bot, user_id: int, call: CallbackQuery | None = None, prefix: str = "") -> None:
    task = await find_next_task(bot, user_id)
    if task is None:
        text_, markup = prefix + "🎯 Новых заданий пока нет — загляни чуть позже!", None
    else:
        text_, markup = task_card(task)
        text_ = prefix + text_
        _task_shown[user_id] = (task.id, time.monotonic())
    if call is not None:
        await edit_or_send(call, bot, text_, markup)
    else:
        await bot.send_message(user_id, text_, reply_markup=markup)
