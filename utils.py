"""Общие помощники: отправка сообщений без падений, уведомления админам, фоновые задачи."""

import asyncio

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from config import ADMIN_IDS


async def safe_send(bot: Bot, chat_id: int, text_: str, **kwargs) -> None:
    """Отправка, которая не падает, если человек заблокировал бота."""
    try:
        await bot.send_message(chat_id, text_, **kwargs)
    except TelegramAPIError:
        pass
async def notify_admins(bot: Bot, text_: str, **kwargs) -> None:
    for admin_id in ADMIN_IDS:
        await safe_send(bot, admin_id, text_, **kwargs)
_background_tasks: set[asyncio.Task] = set()
def _run_in_background(coro) -> None:
    task = asyncio.create_task(coro)
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)
