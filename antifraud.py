"""Защита от накрутки: оценка риска фейка, фермы аккаунтов, слишком быстрые задания."""

import re
import time
from dataclasses import dataclass
from datetime import timedelta

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import User as TgUser
from sqlalchemy import func, select, update

from config import TASKS_PER_10_MIN, TASK_MIN_SECONDS, utcnow
from db_models import A_CONFIRMED, A_DONE, A_REVOKED, REF_FRAUD, Session, TaskAction, User
from db_users import get_user


# =====================================================================
# ЗАЩИТА ОТ НАКРУТКИ
# Бот не платит явным фейкам: аккаунтам без аватарки/username со странными именами,
# «пачкам» аккаунтов от одного человека (созданы почти одновременно — у них близкие ID),
# и скриптам, которые выполняют задания быстрее человека.
# Живые люди, даже «мотивированные», проходят — их владельцы каналов принимают как есть.
# =====================================================================

FARM_ID_GAP = 2_000_000        # аккаунты, созданные почти одновременно, получают близкие ID
FARM_WINDOW_MINUTES = 30       # ...и приходят по одной ссылке почти одновременно
FARM_ALERT_COUNT = 5           # столько отсеянных друзей за сутки — сообщаем админу
_task_shown: dict[int, tuple[int, float]] = {}   # кому какое задание и когда показали
_farm_alerts: dict[int, float] = {}


@dataclass
class Risk:
    score: int
    notes: list[str]

    @property
    def text(self) -> str:
        return ", ".join(self.notes) or "признаков нет"


def looks_random_name(name: str | None) -> bool:
    """Имя похоже на сгенерированное: нет букв, много цифр, «ааааа», набор согласных."""
    name = (name or "").strip()
    letters = sum(ch.isalpha() for ch in name)
    digits = sum(ch.isdigit() for ch in name)
    if letters == 0 or digits >= 3 or re.search(r"(.)\1{3,}", name):
        return True
    word = re.sub(r"\s+", "", name.lower())
    if len(word) >= 6 and re.fullmatch(r"[a-zа-яё]+", word) and not re.search(r"[aeiouyаеёиоуыэюя]", word):
        return True
    return False


async def has_profile_photo(bot: Bot, user_id: int) -> bool | None:
    try:
        photos = await bot.get_user_profile_photos(user_id, limit=1)
        return photos.total_count > 0
    except TelegramAPIError:
        return None


async def referral_twins(user: User) -> tuple[int, int]:
    """(сколько других друзей того же человека пришли почти одновременно с близким ID,
        сколько других его друзей за сутки с точно таким же именем)."""
    window = timedelta(minutes=FARM_WINDOW_MINUTES)
    created = user.created_at or utcnow()
    async with Session() as session:
        twins = await session.scalar(select(func.count()).select_from(User).where(
            User.referrer_id == user.referrer_id, User.id != user.id,
            User.created_at.between(created - window, created + window),
            User.id.between(user.id - FARM_ID_GAP, user.id + FARM_ID_GAP),
        ))
        namesakes = 0
        if user.first_name:
            namesakes = await session.scalar(select(func.count()).select_from(User).where(
                User.referrer_id == user.referrer_id, User.id != user.id, User.first_name == user.first_name,
                User.created_at >= created - timedelta(days=1),
            ))
    return int(twins or 0), int(namesakes or 0)


async def assess_user(bot: Bot, user_id: int, tg_user: TgUser | None = None) -> Risk:
    """Считает риск накрутки 0..100 и запоминает его в базе."""
    user = await get_user(user_id)
    if user is None:
        return Risk(0, [])
    if user.risk < 0:
        return Risk(0, ["проверен админом"])
    score, notes = 0, []
    if tg_user is not None and tg_user.is_premium:
        score -= 40
        notes.append("есть Telegram Premium")
    if tg_user is not None and not tg_user.language_code:
        score += 10
        notes.append("не указан язык")
    if not user.username:
        score += 15
        notes.append("нет username")
    if looks_random_name(user.first_name):
        score += 20
        notes.append("странное имя")
    if await has_profile_photo(bot, user_id) is False:
        score += 30
        notes.append("нет аватарки")
    if user.referrer_id:
        twins, namesakes = await referral_twins(user)
        if twins >= 2:
            score += 35
            notes.append(f"пришёл пачкой: ещё {twins} аккаунтов, созданных в то же время, от того же человека")
        if namesakes >= 2:
            score += 20
            notes.append(f"у пригласившего ещё {namesakes} друзей с таким же именем")
    score = max(0, min(100, score))
    async with Session() as session:
        await session.execute(update(User).where(User.id == user_id, User.risk >= 0).values(
            risk=score, risk_notes=", ".join(notes)[:255], risk_at=utcnow()))
        await session.commit()
    return Risk(score, notes)


async def current_risk(bot: Bot, tg_user: TgUser) -> int:
    """Риск из базы, если считали меньше суток назад, иначе считаем заново."""
    user = await get_user(tg_user.id)
    if user is None:
        return 0
    if user.risk < 0:
        return 0
    if user.risk_at and user.risk_at > utcnow() - timedelta(days=1):
        return user.risk
    return (await assess_user(bot, tg_user.id, tg_user)).score


async def mark_referral_fraud(user_id: int) -> None:
    async with Session() as session:
        await session.execute(update(User).where(User.id == user_id, User.ref_counted.is_(False))
                              .values(ref_status=REF_FRAUD))
        await session.commit()


async def trust_user(user_id: int) -> bool:
    """Админ проверил вручную: снимаем подозрения и больше не проверяем."""
    async with Session() as session:
        result = await session.execute(update(User).where(User.id == user_id).values(
            risk=-1, risk_notes="проверен админом", risk_at=utcnow()))
        await session.execute(update(User).where(User.id == user_id, User.ref_status == REF_FRAUD)
                              .values(ref_status=None))
        await session.commit()
        return result.rowcount == 1


async def fraud_referrals(referrer_id: int, hours: int | None = None) -> int:
    where = [User.referrer_id == referrer_id, User.ref_status == REF_FRAUD]
    if hours:
        where.append(User.created_at >= utcnow() - timedelta(hours=hours))
    async with Session() as session:
        return int(await session.scalar(select(func.count()).select_from(User).where(*where)) or 0)


async def task_speed_problem(user_id: int, task_id: int | None) -> str | None:
    """Скрипты выполняют задания быстрее человека — такие выполнения не засчитываем."""
    if task_id is not None and TASK_MIN_SECONDS:
        shown = _task_shown.get(user_id)
        if shown and shown[0] == task_id and time.monotonic() - shown[1] < TASK_MIN_SECONDS:
            return "Слишком быстро 🙂 Открой канал, подпишись и только потом жми «Проверить»."
    if TASKS_PER_10_MIN:
        async with Session() as session:
            recent = await session.scalar(select(func.count()).select_from(TaskAction).where(
                TaskAction.user_id == user_id, TaskAction.status.in_((A_DONE, A_CONFIRMED, A_REVOKED)),
                TaskAction.created_at >= utcnow() - timedelta(minutes=10),
            ))
        if (recent or 0) >= TASKS_PER_10_MIN:
            return "Ты выполняешь задания слишком быстро. Сделай перерыв минут на 10 ⏳"
    return None
