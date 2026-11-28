"""Middleware: баны, замер скорости ответа и защита от спама кнопками."""

import logging
import time
from collections import deque
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from config import ADMIN_IDS, log
from db_users import is_banned


# =====================================================================
# MIDDLEWARE: баны и защита от спама кнопками
# =====================================================================

class BanMiddleware(BaseMiddleware):
    async def __call__(self, handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
                       event: TelegramObject, data: dict[str, Any]) -> Any:
        tg_user = data.get("event_from_user")
        if isinstance(event, Message) and event.successful_payment:
            return await handler(event, data)  # оплату пропускаем всегда, чтобы звёзды не потерялись
        if tg_user is not None and tg_user.id not in ADMIN_IDS:
            if await is_banned(tg_user.id):
                chat = data.get("event_chat")
                if isinstance(event, CallbackQuery):
                    await event.answer("⛔ Доступ ограничен", show_alert=True)
                elif isinstance(event, Message) and chat is not None and chat.type == "private":
                    await event.answer("⛔ Ты заблокирован за нарушение правил.")
                return None
        return await handler(event, data)


_speed: deque[tuple[float, str]] = deque(maxlen=300)   # (сколько секунд отвечали, на что)


def _event_label(event: TelegramObject) -> str:
    if isinstance(event, CallbackQuery):
        return "кнопка " + (event.data or "").split(":")[0]
    if isinstance(event, Message):
        return (event.text or event.content_type or "сообщение")[:24]
    return type(event).__name__


class SpeedMiddleware(BaseMiddleware):
    """Запоминает, сколько бот думал над каждым нажатием — это видно в /ping."""

    async def __call__(self, handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
                       event: TelegramObject, data: dict[str, Any]) -> Any:
        started = time.perf_counter()
        try:
            return await handler(event, data)
        finally:
            spent = time.perf_counter() - started
            label = _event_label(event)
            if not label.startswith("кнопка gplay"):   # в играх бот специально ждёт анимацию кубика
                _speed.append((spent, label))
                if spent > 3:
                    log.warning("Медленный ответ: %.1f с на «%s»", spent, label)


class _ConflictCounter(logging.Handler):
    """Ловит ошибку Telegram «бот запущен в двух местах» (Conflict: terminated by other getUpdates)."""

    def __init__(self) -> None:
        super().__init__(logging.ERROR)
        self.count = 0

    def emit(self, record: logging.LogRecord) -> None:
        if "Conflict" in record.getMessage():
            self.count += 1


_conflicts = _ConflictCounter()
logging.getLogger("aiogram.dispatcher").addHandler(_conflicts)

CONFLICT_TEXT = (
    "⚠️ <b>Бот запущен в двух местах одновременно</b>\n\n"
    "Telegram отдаёт нажатия то одной копии, то другой — поэтому бот отвечает с задержкой или молчит.\n\n"
    "Останови лишнюю копию с тем же токеном: бот на компьютере, второй сервис или вторую реплику в Railway."
)


class ThrottleMiddleware(BaseMiddleware):
    def __init__(self, seconds: float) -> None:
        self.seconds = seconds
        self.last: dict[int, float] = {}

    async def __call__(self, handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
                       event: TelegramObject, data: dict[str, Any]) -> Any:
        tg_user = data.get("event_from_user")
        if tg_user is not None and self.seconds > 0:
            now = time.monotonic()
            if now - self.last.get(tg_user.id, 0.0) < self.seconds:
                if isinstance(event, CallbackQuery):
                    await event.answer("Не так быстро 🙂")
                return None
            self.last[tg_user.id] = now
        return await handler(event, data)
