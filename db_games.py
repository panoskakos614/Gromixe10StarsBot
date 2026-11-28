"""База данных: ставки в играх, экономика бота и общая статистика."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, or_, select, update

from config import (
    BOT_START_DATE,
    BOT_TASK_PRICE,
    BOT_TASK_REWARD,
    GAME_MAX_BET,
    GAME_MIN_BET,
    ONLY_NEW_SUBSCRIBERS,
    REF_TASKS_REQUIRED,
    SUB_TASK_PRICE,
    SUB_TASK_REWARD,
    utcnow,
)
from db_models import (
    A_CONFIRMED,
    A_DONE,
    GameRound,
    Payment,
    REF_FRAUD,
    Session,
    T_ACTIVE,
    T_MODERATION,
    T_PAUSED,
    Task,
    TaskAction,
    User,
    W_PAID,
    W_PENDING,
    Withdrawal,
)
from db_users import _not_revoked
from db_wallet import _hold_amount


# =====================================================================
# БАЗА ДАННЫХ: игры и общая информация
# =====================================================================

def clamp_bet(bet: int | None) -> int:
    return min(max(bet or 100, GAME_MIN_BET), GAME_MAX_BET)


async def set_game_bet(user_id: int, bet: int) -> None:
    async with Session() as session:
        await session.execute(update(User).where(User.id == user_id).values(game_bet=bet))
        await session.commit()


async def place_bet(user_id: int, bet: int) -> bool:
    """Списывает ставку, если хватает доступных звёзд (те, что на проверке, ставить нельзя)."""
    async with Session() as session:
        need = bet + await _hold_amount(session, user_id)
        result = await session.execute(
            update(User).where(User.id == user_id, User.balance >= need).values(balance=User.balance - bet)
        )
        if result.rowcount != 1:
            await session.rollback()
            return False
        await session.commit()
        return True


async def finish_round(user_id: int, game: str, bet: int, value: int, payout: int) -> None:
    """Записывает игру и сразу начисляет выигрыш."""
    async with Session() as session:
        session.add(GameRound(user_id=user_id, game=game, bet=bet, value=value, payout=payout))
        if payout:
            await session.execute(update(User).where(User.id == user_id).values(balance=User.balance + payout))
        await session.commit()


async def get_bot_info() -> tuple[datetime | None, int, int]:
    """(дата старта, всего пользователей, всего выплачено в сотых ⭐)."""
    async with Session() as session:
        first = await session.scalar(select(func.min(User.created_at)))
        users = await session.scalar(select(func.count()).select_from(User))
        paid = await session.scalar(
            select(func.coalesce(func.sum(Withdrawal.amount), 0)).where(Withdrawal.status == W_PAID)
        )
    return BOT_START_DATE or first, int(users or 0), int(paid or 0)


@dataclass
class Economy:
    """Все суммы — в сотых ⭐."""
    topups: int          # пользователи купили звёзд (реальные Stars пришли боту)
    paid: int            # выплачено пользователям
    balances: int        # лежит на балансах (бот должен)
    pending: int         # заявки на вывод в обработке (бот должен)
    task_budgets: int    # оплачено заказчиками, но ещё не выполнено (бот должен исполнителям или вернёт)
    task_margin: int     # бот заработал на заданиях: цена − награда исполнителю
    games: int           # бот заработал на играх: ставки − выигрыши
    fees: int            # комиссия за вывод
    ref_rewards: int     # потрачено на награды за друзей
    bonuses: int         # потрачено на бонусы дня
    topup_bonus_spent: int = 0   # бонусные звёзды от пополнений, которые ушли в задания
    topup_bonus_given: int = 0   # всего выдано бонусных звёзд (справочно)

    @property
    def reserve(self) -> int:
        return self.topups - self.paid

    @property
    def debt(self) -> int:
        return self.balances + self.pending + self.task_budgets

    @property
    def profit(self) -> int:
        return self.reserve - self.debt

    @property
    def other(self) -> int:
        """Ручные начисления (/addbalance) и прочее — то, что не попало в строки выше."""
        return self.profit - (self.task_margin + self.games + self.fees - self.ref_rewards - self.bonuses
                              - self.topup_bonus_spent)


async def get_economy() -> Economy:
    async with Session() as session:
        async def total(column, *where) -> int:
            return int(await session.scalar(select(func.coalesce(func.sum(column), 0)).where(*where)) or 0)

        task_margin = int(await session.scalar(
            select(func.coalesce(func.sum(Task.price - TaskAction.reward), 0))
            .select_from(TaskAction).join(Task, Task.id == TaskAction.task_id)
            .where(TaskAction.status.in_((A_DONE, A_CONFIRMED)))
        ) or 0)
        return Economy(
            topups=await total(Payment.amount, Payment.refunded.is_(False)) * 100,
            paid=await total(Withdrawal.amount, Withdrawal.status == W_PAID),
            balances=await total(User.balance, User.balance > 0),
            pending=await total(Withdrawal.amount, Withdrawal.status == W_PENDING),
            task_budgets=await total((Task.quantity - Task.done_count) * Task.price,
                                     Task.status.in_((T_MODERATION, T_ACTIVE, T_PAUSED))),
            task_margin=task_margin,
            games=await total(GameRound.bet - GameRound.payout, GameRound.id.is_not(None)),
            fees=await total(Withdrawal.fee, Withdrawal.status.in_((W_PENDING, W_PAID))),
            ref_rewards=await total(User.ref_reward, User.ref_counted.is_(True), _not_revoked()),
            bonuses=await total(User.bonus_total, User.bonus_total > 0),
            topup_bonus_spent=await total(Task.bonus_left, Task.bonus_left > 0),
            topup_bonus_given=await total(Payment.bonus, Payment.refunded.is_(False)),
        )


def ref_margin() -> int:
    """Сколько бот минимум зарабатывает на заданиях одного друга (до награды за него)."""
    return REF_TASKS_REQUIRED * min(SUB_TASK_PRICE - SUB_TASK_REWARD, BOT_TASK_PRICE - BOT_TASK_REWARD)


@dataclass
class GlobalStats:
    users_total: int
    users_today: int
    referrals_counted: int
    referrals_pending: int
    banned: int
    balances: int
    pending_withdrawals: int
    paid_withdrawals: int
    topups: int
    active_tasks: int
    moderation_tasks: int
    games_rounds: int = 0
    games_bets: int = 0
    games_payouts: int = 0
    referrals_fraud: int = 0


async def get_global_stats() -> GlobalStats:
    async with Session() as session:
        async def count(model, *where) -> int:
            return int(await session.scalar(select(func.count()).select_from(model).where(*where)) or 0)

        async def total(column, *where) -> int:
            return int(await session.scalar(select(func.coalesce(func.sum(column), 0)).where(*where)) or 0)

        pending_where = [User.referrer_id.is_not(None), User.ref_counted.is_(False),
                         or_(User.ref_status.is_(None), User.ref_status != REF_FRAUD)]
        if ONLY_NEW_SUBSCRIBERS:
            pending_where.append(User.was_member_before.is_(False))

        return GlobalStats(
            users_total=await count(User, User.id.is_not(None)),
            users_today=await count(User, User.created_at >= utcnow() - timedelta(days=1)),
            referrals_counted=await count(User, User.ref_counted.is_(True), _not_revoked()),
            referrals_pending=await count(User, *pending_where),
            banned=await count(User, User.is_banned.is_(True)),
            balances=await total(User.balance, User.balance > 0),
            pending_withdrawals=await total(Withdrawal.amount, Withdrawal.status == W_PENDING),
            paid_withdrawals=await total(Withdrawal.amount, Withdrawal.status == W_PAID),
            topups=await total(Payment.amount, Payment.refunded.is_(False)),
            active_tasks=await count(Task, Task.status == T_ACTIVE),
            moderation_tasks=await count(Task, Task.status == T_MODERATION),
            games_rounds=await count(GameRound, GameRound.id.is_not(None)),
            games_bets=await total(GameRound.bet, GameRound.id.is_not(None)),
            games_payouts=await total(GameRound.payout, GameRound.id.is_not(None)),
            referrals_fraud=await count(User, User.ref_status == REF_FRAUD),
        )
