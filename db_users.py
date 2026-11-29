"""База данных: пользователи, рефералы, топы, баны, бонус дня."""

from dataclasses import dataclass
from datetime import timedelta
from enum import Enum

from aiogram.types import User as TgUser
from sqlalchemy import func, or_, select, union_all, update
from sqlalchemy.exc import IntegrityError

from config import (
    ADMIN_IDS,
    BONUS_REWARD,
    HOLD_HOURS,
    MAX_REFS_PER_HOUR,
    ONLY_NEW_SUBSCRIBERS,
    REF_REWARD,
    REF_TASKS_REQUIRED,
    WITHDRAW_MIN_REFS,
    utcnow,
)
from db_models import (
    A_CONFIRMED,
    A_DONE,
    A_REVOKED,
    REF_FRAUD,
    REF_HOLD,
    REF_OK,
    REF_REVOKED,
    Session,
    TaskAction,
    User,
)


# =====================================================================
# БАЗА ДАННЫХ: пользователи и рефералы
# =====================================================================

class CreditResult(Enum):
    CREDITED = "credited"          # засчитан, награда начислена
    ALREADY = "already"            # уже был засчитан раньше
    NO_REFERRER = "no_referrer"    # пришёл без реф-ссылки
    OLD_MEMBER = "old_member"      # уже был подписан до перехода по ссылке
    REFERRER_BANNED = "banned"     # пригласивший забанен
    LIMIT = "limit"                # у пригласившего слишком много рефералов за час
    READY = "ready"                # (проверка без записи) всё готово, можно засчитывать
    FRAUD = "fraud"                # друг похож на накрутку
    NOT_YET = "not_yet"            # друг ещё не выполнил нужное число заданий


def _not_revoked():
    return or_(User.ref_status.is_(None), User.ref_status != REF_REVOKED)


async def get_user(user_id: int) -> User | None:
    async with Session() as session:
        return await session.get(User, user_id)


async def register_user(tg_user: TgUser, referrer_id: int | None, was_member: bool) -> tuple[User, bool]:
    """Регистрирует пользователя. Возвращает (пользователь, новый_ли).

    Пригласивший запоминается только для НОВЫХ пользователей и только если
    он есть в базе, не забанен и это не сам пользователь.
    """
    async with Session() as session:
        user = await session.get(User, tg_user.id)
        if user is not None:
            if user.username != tg_user.username or user.first_name != tg_user.first_name:
                user.username = tg_user.username
                user.first_name = tg_user.first_name
                await session.commit()
            return user, False

        if referrer_id is not None:
            referrer = await session.get(User, referrer_id)
            if referrer is None or referrer.is_banned or referrer_id == tg_user.id:
                referrer_id = None

        user = User(
            id=tg_user.id,
            username=tg_user.username,
            first_name=tg_user.first_name,
            referrer_id=referrer_id,
            was_member_before=was_member,
        )
        session.add(user)
        try:
            await session.commit()
        except IntegrityError:
            # Двойной быстрый /start: запись уже создана параллельным запросом
            await session.rollback()
            return await session.get(User, tg_user.id), False
        return user, True


async def _task_counts(session, user_id: int) -> tuple[int, int]:
    """(сколько заданий выполнено и не списано, сколько списано за отписку)."""
    rows = await session.execute(
        select(TaskAction.status, func.count()).where(
            TaskAction.user_id == user_id, TaskAction.status.in_((A_DONE, A_CONFIRMED, A_REVOKED))
        ).group_by(TaskAction.status)
    )
    counts = {status: int(n) for status, n in rows}
    return counts.get(A_DONE, 0) + counts.get(A_CONFIRMED, 0), counts.get(A_REVOKED, 0)


async def task_counts(user_id: int) -> tuple[int, int]:
    async with Session() as session:
        return await _task_counts(session, user_id)


async def credit_referral(user_id: int, dry_run: bool = False) -> tuple[CreditResult, int | None]:
    """Засчитывает пользователя пригласившему (только один раз). Возвращает (результат, id пригласившего).
    dry_run=True — только проверить условия, ничего не записывая."""
    async with Session() as session:
        user = await session.get(User, user_id)
        if user is None or user.referrer_id is None:
            return CreditResult.NO_REFERRER, None
        referrer_id = user.referrer_id
        if user.ref_counted:
            return CreditResult.ALREADY, referrer_id
        if user.ref_status == REF_FRAUD:
            return CreditResult.FRAUD, referrer_id
        if ONLY_NEW_SUBSCRIBERS and user.was_member_before:
            return CreditResult.OLD_MEMBER, referrer_id
        if REF_TASKS_REQUIRED > 0:
            valid, _ = await _task_counts(session, user_id)
            if valid < REF_TASKS_REQUIRED:
                return CreditResult.NOT_YET, referrer_id

        referrer = await session.get(User, referrer_id)
        if referrer is None or referrer.is_banned:
            return CreditResult.REFERRER_BANNED, referrer_id

        if MAX_REFS_PER_HOUR > 0:
            recent = await session.scalar(
                select(func.count()).select_from(User).where(
                    User.referrer_id == referrer_id,
                    User.ref_counted.is_(True),
                    User.counted_at >= utcnow() - timedelta(hours=1),
                )
            )
            if recent >= MAX_REFS_PER_HOUR:
                return CreditResult.LIMIT, referrer_id
        if dry_run:
            return CreditResult.READY, referrer_id

        # Атомарная отметка: даже при двух одновременных нажатиях награда начислится один раз
        result = await session.execute(
            update(User)
            .where(User.id == user_id, User.ref_counted.is_(False))
            .values(
                ref_counted=True,
                counted_at=utcnow(),
                ref_status=REF_HOLD if HOLD_HOURS > 0 else REF_OK,
                ref_reward=REF_REWARD,
            )
        )
        if result.rowcount != 1:
            await session.rollback()
            return CreditResult.ALREADY, referrer_id

        await session.execute(
            update(User).where(User.id == referrer_id).values(
                points=User.points + 1, balance=User.balance + REF_REWARD
            )
        )
        await session.commit()
        return CreditResult.CREDITED, referrer_id


async def referrals_in_hold(limit: int = 2000) -> list[User]:
    async with Session() as session:
        rows = await session.scalars(
            select(User).where(User.ref_status == REF_HOLD).order_by(User.counted_at).limit(limit)
        )
        return list(rows)


async def confirm_referral(user_id: int) -> None:
    async with Session() as session:
        await session.execute(
            update(User).where(User.id == user_id, User.ref_status == REF_HOLD).values(ref_status=REF_OK)
        )
        await session.commit()


async def revoke_referral(user_id: int) -> User | None:
    """Друг отписался раньше срока: забираем награду у пригласившего."""
    async with Session() as session:
        result = await session.execute(
            update(User).where(User.id == user_id, User.ref_status == REF_HOLD).values(ref_status=REF_REVOKED)
        )
        if result.rowcount != 1:
            await session.rollback()
            return None
        user = await session.get(User, user_id)
        await session.execute(
            update(User).where(User.id == user.referrer_id).values(
                points=User.points - 1, balance=User.balance - user.ref_reward
            )
        )
        await session.commit()
        return user


@dataclass
class UserStats:
    points: int
    invited_total: int
    invited_counted: int
    tasks_done: int
    rank: int | None
    invited_waiting: int = 0   # пришли по ссылке, но ещё не выполнили условия
    invited_fraud: int = 0     # отсеяны как накрутка


async def get_user_stats(user_id: int) -> UserStats | None:
    async with Session() as session:
        user = await session.get(User, user_id)
        if user is None:
            return None
        invited_total = await session.scalar(
            select(func.count()).select_from(User).where(User.referrer_id == user_id)
        )
        invited_counted = await session.scalar(
            select(func.count()).select_from(User).where(
                User.referrer_id == user_id, User.ref_counted.is_(True), _not_revoked()
            )
        )
        tasks_done = await session.scalar(
            select(func.count()).select_from(TaskAction).where(
                TaskAction.user_id == user_id, TaskAction.status.in_((A_DONE, A_CONFIRMED))
            )
        )
        waiting_where = [User.referrer_id == user_id, User.ref_counted.is_(False), User.is_banned.is_(False),
                         or_(User.ref_status.is_(None), User.ref_status != REF_FRAUD)]
        if ONLY_NEW_SUBSCRIBERS:
            waiting_where.append(User.was_member_before.is_(False))
        invited_waiting = await session.scalar(select(func.count()).select_from(User).where(*waiting_where))
        rank = None
        if user.points > 0 and not user.is_banned:
            higher = await session.scalar(
                select(func.count()).select_from(User).where(User.points > user.points, User.is_banned.is_(False))
            )
            rank = higher + 1
        invited_fraud = await session.scalar(select(func.count()).select_from(User).where(
            User.referrer_id == user_id, User.ref_status == REF_FRAUD))
        return UserStats(user.points, invited_total, invited_counted, tasks_done, rank, invited_waiting,
                         int(invited_fraud or 0))


def _not_admin():
    return User.id.not_in(list(ADMIN_IDS))


async def get_top(limit: int = 10) -> list[User]:
    """Топ по засчитанным друзьям."""
    async with Session() as session:
        rows = await session.scalars(
            select(User)
            .where(User.points > 0, User.is_banned.is_(False), _not_admin())
            .order_by(User.points.desc(), User.created_at.asc())
            .limit(limit)
        )
        return list(rows)


async def get_top_balance(limit: int = 10) -> list[User]:
    async with Session() as session:
        rows = await session.scalars(
            select(User)
            .where(User.balance > 0, User.is_banned.is_(False), _not_admin())
            .order_by(User.balance.desc(), User.created_at.asc())
            .limit(limit)
        )
        return list(rows)


def _earnings():
    """Заработок = награды за задания + награды за друзей + бонусы дня (игры не считаем)."""
    parts = union_all(
        select(TaskAction.user_id.label("uid"), TaskAction.reward.label("amount"))
        .where(TaskAction.status.in_((A_DONE, A_CONFIRMED))),
        select(User.referrer_id.label("uid"), User.ref_reward.label("amount"))
        .where(User.referrer_id.is_not(None), User.ref_counted.is_(True), _not_revoked()),
        select(User.id.label("uid"), User.bonus_total.label("amount")).where(User.bonus_total > 0),
    ).subquery()
    return parts, func.sum(parts.c.amount).label("total")


async def get_top_earnings(limit: int = 10) -> list[tuple[User, int]]:
    parts, total = _earnings()
    async with Session() as session:
        rows = (await session.execute(
            select(parts.c.uid, total).group_by(parts.c.uid).having(total > 0).order_by(total.desc()).limit(limit * 3)
        )).all()
        if not rows:
            return []
        users = {u.id: u for u in await session.scalars(
            select(User).where(User.id.in_([uid for uid, _ in rows]), User.is_banned.is_(False), _not_admin()))}
    return [(users[uid], int(amount)) for uid, amount in rows if uid in users][:limit]


async def get_earned(user_id: int) -> int:
    parts, total = _earnings()
    async with Session() as session:
        return int(await session.scalar(select(total).where(parts.c.uid == user_id)) or 0)


async def counted_friends(user_id: int) -> int:
    async with Session() as session:
        return int(await session.scalar(select(func.count()).select_from(User).where(
            User.referrer_id == user_id, User.ref_counted.is_(True), _not_revoked())) or 0)


async def counted_friends_for_withdraw(user_id: int) -> int:
    """Считает друзей для разблокировки вывода: все приглашённые, кроме забаненных и отсеянных как накрутка/отписавшиеся."""
    async with Session() as session:
        return int(await session.scalar(select(func.count()).select_from(User).where(
            User.referrer_id == user_id,
            User.is_banned.is_(False),
            or_(User.ref_status.is_(None), User.ref_status.notin_((REF_FRAUD, REF_REVOKED)))
        )) or 0)


async def withdraw_refs_missing(user_id: int) -> tuple[int, int]:
    """(сколько друзей засчитано для вывода, сколько ещё нужно для вывода)."""
    if WITHDRAW_MIN_REFS <= 0:
        return 0, 0
    have = await counted_friends_for_withdraw(user_id)
    return have, max(0, WITHDRAW_MIN_REFS - have)


async def withdraw_refs_tasks_status(user_id: int) -> tuple[int, int, list[tuple[str, int]]]:
    """Возвращает (сколько друзей выполнили задания, всего друзей, список не выполнивших)."""
    async with Session() as session:
        friends = await session.scalars(
            select(User).where(
                User.referrer_id == user_id,
                User.ref_counted.is_(True),
                _not_revoked(),
                User.is_banned.is_(False)
            )
        )
        friends = list(friends)
        total = len(friends)
        ready = 0
        missing = []
        for friend in friends:
            valid, _ = await _task_counts(session, friend.id)
            if valid >= REF_TASKS_REQUIRED:
                ready += 1
            else:
                name = f"@{friend.username}" if friend.username else friend.first_name or f"ID {friend.id}"
                missing.append((name, valid))
        return ready, total, missing


async def get_active_user_ids() -> list[int]:
    async with Session() as session:
        return list(await session.scalars(select(User.id).where(User.is_banned.is_(False))))


async def get_all_users() -> list[User]:
    async with Session() as session:
        return list(await session.scalars(select(User).order_by(User.created_at.asc())))


_banned_ids: set[int] | None = None   # забаненные — в памяти, чтобы не ходить в базу на каждое нажатие


async def is_banned(user_id: int) -> bool:
    global _banned_ids
    if _banned_ids is None:
        async with Session() as session:
            _banned_ids = set(await session.scalars(select(User.id).where(User.is_banned.is_(True))))
    return user_id in _banned_ids


async def set_ban(user_id: int, banned: bool) -> bool:
    async with Session() as session:
        result = await session.execute(update(User).where(User.id == user_id).values(is_banned=banned))
        await session.commit()
    if _banned_ids is not None and result.rowcount == 1:
        if banned:
            _banned_ids.add(user_id)
        else:
            _banned_ids.discard(user_id)
    return result.rowcount == 1


async def add_balance(user_id: int, cents: int) -> bool:
    async with Session() as session:
        result = await session.execute(
            update(User).where(User.id == user_id).values(balance=User.balance + cents)
        )
        await session.commit()
        return result.rowcount == 1


async def claim_bonus(user_id: int) -> bool:
    """Атомарно начисляет бонус, если с прошлого прошло 24 часа."""
    async with Session() as session:
        now = utcnow()
        result = await session.execute(
            update(User)
            .where(User.id == user_id, or_(User.bonus_at.is_(None), User.bonus_at <= now - timedelta(hours=24)))
            .values(bonus_at=now, balance=User.balance + BONUS_REWARD, bonus_total=User.bonus_total + BONUS_REWARD)
        )
        await session.commit()
        return result.rowcount == 1