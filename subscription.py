"""Обязательная подписка: проверка подписки на основной канал и каналы спонсоров."""

import asyncio
import time
from dataclasses import dataclass
from html import escape

from aiogram import Bot
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramForbiddenError

from config import ADMIN_IDS, CHANNEL_ID, CHANNEL_URL, log
from utils import safe_send
from db_tasks import list_sponsors, try_count_sponsor_sub


# =====================================================================
# ОБЯЗАТЕЛЬНАЯ ПОДПИСКА (основной канал + каналы спонсоров)
# =====================================================================

@dataclass
class Channel:
    chat_id: int | str
    title: str
    url: str
    sponsor_id: int | None = None


MAIN_CHANNEL = Channel(CHANNEL_ID, "Наш канал", CHANNEL_URL)
_main_chat_numeric_id: int | None = CHANNEL_ID if isinstance(CHANNEL_ID, int) else None
_channels_cache: tuple[float, list[Channel]] = (0.0, [])
_access_cache: dict[int, float] = {}       # user_id -> до какого времени подписка считается проверенной
_channel_alerts: dict[str, float] = {}     # чтобы не спамить админу о проблемном канале
SUBSCRIBED_STATUSES = {ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR}


async def required_channels() -> list[Channel]:
    global _channels_cache
    cached_at, channels = _channels_cache
    if time.monotonic() - cached_at < 60 and channels:
        return channels
    channels = [MAIN_CHANNEL]
    for sponsor in await list_sponsors():
        if sponsor.chat_id == _main_chat_numeric_id:
            continue
        if sponsor.quantity > 0 and sponsor.done_count >= sponsor.quantity:
            continue
        channels.append(Channel(sponsor.chat_id, sponsor.title, sponsor.url, sponsor.id))
    _channels_cache = (time.monotonic(), channels)
    return channels


def invalidate_channels() -> None:
    global _channels_cache
    _channels_cache = (0.0, [])
    _access_cache.clear()


async def member_status(bot: Bot, chat_id: int | str, user_id: int) -> bool | None:
    """True — подписан, False — нет, None — проверить не удалось (бот не админ / канал не найден)."""
    try:
        member = await bot.get_chat_member(chat_id=chat_id, user_id=user_id)
    except TelegramAPIError as e:
        log.warning("Не удалось проверить подписку %s в %s: %s", user_id, chat_id, e)
        return None
    if member.status in SUBSCRIBED_STATUSES:
        return True
    if member.status == ChatMemberStatus.RESTRICTED:
        return bool(getattr(member, "is_member", False))
    return False


async def _alert_channel_problem(bot: Bot, channel: Channel) -> None:
    key = str(channel.chat_id)
    now = time.monotonic()
    if now - _channel_alerts.get(key, -3600.0) < 3600:
        return
    _channel_alerts[key] = now
    for admin_id in ADMIN_IDS:
        await safe_send(
            bot, admin_id,
            f"⚠️ Не могу проверить подписку на «{escape(channel.title)}» (<code>{channel.chat_id}</code>). "
            f"Скорее всего, бот не админ в этом канале. Пока проверка этого канала пропускается.",
        )


async def check_access(bot: Bot, user_id: int, use_cache: bool = True) -> tuple[list[Channel], bool]:
    """Возвращает (каналы, на которые не подписан; удалось ли проверить основной канал).

    Канал спонсора, который бот не может проверить (бот не админ), пропускается,
    чтобы из-за одной ошибки не заблокировать всех пользователей. Админу приходит предупреждение.
    """
    if use_cache and _access_cache.get(user_id, 0) > time.monotonic():
        return [], True
    missing: list[Channel] = []
    main_ok = True
    channels = await required_channels()
    # все каналы проверяем одновременно, а не по очереди
    statuses = await asyncio.gather(*(member_status(bot, ch.chat_id, user_id) for ch in channels))
    for channel, status in zip(channels, statuses):
        if status is None:
            if channel is MAIN_CHANNEL:
                main_ok = False
            await _alert_channel_problem(bot, channel)
        elif not status:
            missing.append(channel)
        elif channel.sponsor_id is not None:
            # пользователь подписан на канал-спонсор — засчитываем его
            await try_count_sponsor_sub(channel.sponsor_id, user_id)
    if not missing and main_ok:
        _access_cache[user_id] = time.monotonic() + 300
    return missing, main_ok


async def bot_is_admin(bot: Bot, chat_id: int | str) -> bool | None:
    """True/False — админ ли бот в канале; None — Telegram сейчас не ответил (сбой сети)."""
    try:
        me = await bot.me()
        member = await bot.get_chat_member(chat_id, me.id)
    except (TelegramBadRequest, TelegramForbiddenError):
        return False
    except TelegramAPIError:
        return None
    return member.status == ChatMemberStatus.ADMINISTRATOR


async def check_channel_access(bot: Bot) -> None:
    """При запуске пишет в лог, видит ли бот основной канал и админ ли он там."""
    global _main_chat_numeric_id
    try:
        me = await bot.me()
        chat = await bot.get_chat(CHANNEL_ID)
        MAIN_CHANNEL.title = chat.title or MAIN_CHANNEL.title
        _main_chat_numeric_id = chat.id
        member = await bot.get_chat_member(chat_id=CHANNEL_ID, user_id=me.id)
        if member.status == ChatMemberStatus.ADMINISTRATOR:
            log.info("Доступ к каналу %s есть, бот — админ.", CHANNEL_ID)
        else:
            log.warning("Бот НЕ админ канала %s — проверка подписки работать не будет! "
                        "Добавь бота в администраторы канала.", CHANNEL_ID)
    except TelegramAPIError as e:
        log.warning("Нет доступа к каналу %s: %s. Проверь CHANNEL_ID и добавь бота в админы канала.",
                    CHANNEL_ID, e)