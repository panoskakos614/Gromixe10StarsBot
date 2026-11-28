"""Фоновые задачи: проверка отписок (холд), проверка базы и замер скорости."""

import asyncio
import os
import time
from datetime import timedelta
from html import escape

from aiogram import Bot
from sqlalchemy import text

from config import (
    CHANNEL_ID,
    DATABASE_URL,
    HOLD_CHECK_INTERVAL,
    HOLD_HOURS,
    REF_TASKS_REQUIRED,
    fmt,
    log,
    utcnow,
)
from utils import notify_admins, safe_send
from db_models import Session, engine
from db_users import confirm_referral, referrals_in_hold, revoke_referral, task_counts
from db_tasks import actions_in_hold, confirm_action, revoke_action
from subscription import member_status
from keyboards import user_title
from middlewares import CONFLICT_TEXT, _conflicts, _speed


# =====================================================================
# ФОНОВАЯ ПРОВЕРКА ОТПИСОК
# =====================================================================

async def run_hold_check(bot: Bot) -> None:
    """Кто отписался раньше HOLD_HOURS — у того списываем награду. Кто выдержал срок — награда окончательная."""
    if HOLD_HOURS <= 0:
        return
    deadline = utcnow() - timedelta(hours=HOLD_HOURS)
    checked: dict[tuple[int | str, int], bool | None] = {}

    async def status_of(chat_id: int | str, user_id: int) -> bool | None:
        key = (chat_id, user_id)
        if key not in checked:
            checked[key] = await member_status(bot, chat_id, user_id)
            await asyncio.sleep(0.05)  # не больше ~20 проверок в секунду — остальным пользователям бот отвечает сразу
        return checked[key]

    for action in await actions_in_hold():
        status = await status_of(action.chat_id, action.user_id)
        if status is False:
            if await revoke_action(action.id):
                await safe_send(bot, action.user_id,
                                f"⚠️ Ты отписался от канала «{escape(action.title)}» раньше срока — "
                                f"списано {fmt(action.reward)}⭐.")
        elif action.created_at <= deadline:
            await confirm_action(action.id)

    for friend in await referrals_in_hold():
        status = await status_of(CHANNEL_ID, friend.id)
        tasks_lost = False
        if REF_TASKS_REQUIRED > 0:
            valid, revoked_tasks = await task_counts(friend.id)
            # друг был засчитан за задания, но часть из них списали за отписку
            tasks_lost = valid < REF_TASKS_REQUIRED <= valid + revoked_tasks
        if status is False or tasks_lost:
            revoked = await revoke_referral(friend.id)
            if revoked and revoked.referrer_id:
                where = "от канала" if status is False else "от каналов из заданий"
                await safe_send(bot, revoked.referrer_id,
                                f"⚠️ {user_title(friend.username, friend.first_name, friend.id)} отписался "
                                f"{where} раньше срока — списано {fmt(friend.ref_reward)}⭐.")
        elif friend.counted_at is not None and friend.counted_at <= deadline:
            await confirm_referral(friend.id)


async def hold_checker(bot: Bot) -> None:
    await asyncio.sleep(30)
    while True:
        try:
            await run_hold_check(bot)
        except Exception:
            log.exception("Ошибка при проверке отписок")
        await asyncio.sleep(HOLD_CHECK_INTERVAL)


# =====================================================================
# ЗАПУСК
# =====================================================================

DB_LOST_TEXT = (
    "⚠️ <b>База бота стирается при каждом обновлении!</b>\n\n"
    "Сейчас данные лежат в файле внутри Railway, а этот файл удаляется при каждом деплое: "
    "пропадают пользователи, балансы, задания и статистика.\n\n"
    "<b>Как починить:</b> в проекте Railway нажми «+ Create» → Database → PostgreSQL. "
    "Потом открой сервис бота → Variables и добавь переменную\n"
    "<code>DATABASE_URL</code> = <code>${{Postgres.DATABASE_URL}}</code>"
)


def on_railway() -> bool:
    return any(os.getenv(k) for k in ("RAILWAY_PROJECT_ID", "RAILWAY_ENVIRONMENT_NAME", "RAILWAY_ENVIRONMENT"))


def db_is_far() -> bool:
    """Postgres на Railway подключён по внешнему адресу (через интернет) — каждый запрос в разы дольше."""
    if not (on_railway() and DATABASE_URL.startswith("postgresql")):
        return False
    host = engine.url.host or ""
    return not host.endswith(".railway.internal")


DB_FAR_TEXT = (
    "🐢 <b>База подключена по внешнему адресу — бот из-за этого медленнее.</b>\n\n"
    "Открой сервис бота → Variables и поставь\n"
    "<code>DATABASE_URL</code> = <code>${{Postgres.DATABASE_URL}}</code>\n"
    "(внутренняя сеть Railway, без захода в интернет)."
)


async def health_watcher(bot: Bot) -> None:
    """Раз в минуту смотрит, не запущен ли бот где-то ещё с тем же токеном."""
    seen, windows, alerted_at = 0, 0, -1e9
    while True:
        await asyncio.sleep(60)
        fresh = _conflicts.count - seen
        seen = _conflicts.count
        windows = windows + 1 if fresh >= 2 else 0
        # при обновлении в Railway старая и новая копии пару секунд работают вместе — это не считаем
        if windows >= 2 and time.monotonic() - alerted_at > 6 * 3600:
            alerted_at = time.monotonic()
            log.error("Бот запущен в двух местах с одним токеном!")
            await notify_admins(bot, CONFLICT_TEXT)


async def measure_speed(bot: Bot) -> str:
    def median_ms(samples: list[float]) -> float:
        return sorted(samples)[len(samples) // 2] * 1000

    tg = []
    for _ in range(3):
        started = time.perf_counter()
        await bot.get_me()
        tg.append(time.perf_counter() - started)
    db = []
    for _ in range(3):
        started = time.perf_counter()
        async with Session() as session:
            await session.execute(text("SELECT 1"))
        db.append(time.perf_counter() - started)
    tg_ms, db_ms = median_ms(tg), median_ms(db)

    def mark(ms: float, good: float, bad: float) -> str:
        return "🟢" if ms < good else ("🔴" if ms >= bad else "🟡")

    db_kind = "SQLite" if DATABASE_URL.startswith("sqlite") else "PostgreSQL"
    region = os.getenv("RAILWAY_REPLICA_REGION", "")
    lines = [
        "⚡ <b>Скорость бота</b>\n",
        f"{mark(tg_ms, 60, 150)} Telegram отвечает за <b>{tg_ms:.0f} мс</b>",
        f"{mark(db_ms, 10, 40)} База ({db_kind}) отвечает за <b>{db_ms:.0f} мс</b>",
    ]
    if region:
        lines.append(f"🌍 Регион сервера: <code>{escape(region)}</code>")
    samples = list(_speed)
    if samples:
        average = sum(s for s, _ in samples) / len(samples)
        slowest = sorted(samples, reverse=True)[:3]
        lines.append(f"⏱ Ответ на нажатие: в среднем <b>{average:.2f} с</b> (последние {len(samples)})")
        lines.append("Дольше всего: " + ", ".join(f"«{escape(label)}» {spent:.1f} с" for spent, label in slowest))
    tips = []
    if tg_ms >= 150:
        tips.append("🐢 Сервер бота далеко от Telegram (его серверы для ботов — в Амстердаме). В Railway: сервис бота → "
                    "Settings → Region → <b>EU West (Amsterdam)</b>. Postgres переноси туда же, иначе станет медленнее база.")
    if db_ms >= 40:
        tips.append(DB_FAR_TEXT if db_is_far() else
                    "🐢 База отвечает медленно. Бот и база должны быть в одном регионе Railway.")
    if _conflicts.count:
        tips.append(f"⚠️ Были конфликты «бот запущен в двух местах»: {_conflicts.count}. "
                    f"Если число растёт — останови лишнюю копию бота с тем же токеном.")
    if not tips:
        tips.append("✅ Telegram и база отвечают быстро.")
    return "\n".join(lines) + "\n\n" + "\n\n".join(tips)


def db_will_be_lost() -> bool:
    """SQLite на Railway не на Volume — файл базы стирается при каждом деплое."""
    if not on_railway() or not DATABASE_URL.startswith("sqlite"):
        return False
    volume = os.getenv("RAILWAY_VOLUME_MOUNT_PATH", "").strip().rstrip("/")
    path = DATABASE_URL.split(":///", 1)[-1]
    return not (volume and path.startswith(volume + "/"))
