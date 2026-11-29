"""База данных: кошелёк, пополнения через Stars, заявки на вывод."""

from dataclasses import dataclass

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from config import WITHDRAW_FEE_PERCENT, topup_bonus, utcnow
from db_models import (
    A_DONE,
    Payment,
    REF_HOLD,
    Session,
    TaskAction,
    User,
    W_PAID,
    W_PENDING,
    W_REJECTED,
    Withdrawal,
)


# =====================================================================
# БАЗА ДАННЫХ: кошелёк, пополнения, выводы
# =====================================================================

@dataclass
class Wallet:
    balance: int          # всё, что на балансе
    hold: int             # награды, которые ещё могут списать (исполнитель/друг может отписаться)
    pending: int          # ждут выплаты
    withdrawn: int        # уже выплачено
    bonus: int = 0        # бонусные звёзды от пополнений — только на задания

    @property
    def available(self) -> int:
        return self.balance - self.hold


async def _hold_amount(session, user_id: int) -> int:
    tasks_hold = await session.scalar(
        select(func.coalesce(func.sum(TaskAction.reward), 0)).where(
            TaskAction.user_id == user_id, TaskAction.status == A_DONE
        )
    )
    refs_hold = await session.scalar(
        select(func.coalesce(func.sum(User.ref_reward), 0)).where(
            User.referrer_id == user_id, User.ref_status == REF_HOLD
        )
    )
    return int(tasks_hold or 0) + int(refs_hold or 0)


async def get_wallet(user_id: int) -> Wallet:
    async with Session() as session:
        user = await session.get(User, user_id)
        balance = user.balance if user else 0
        hold = min(max(balance, 0), await _hold_amount(session, user_id))

        async def wsum(status: str) -> int:
            value = await session.scalar(
                select(func.coalesce(func.sum(Withdrawal.amount), 0)).where(
                    Withdrawal.user_id == user_id, Withdrawal.status == status
                )
            )
            return int(value or 0)

        return Wallet(balance, hold, await wsum(W_PENDING), await wsum(W_PAID), user.bonus_balance if user else 0)


async def credit_payment(user_id: int, stars: int, charge_id: str) -> bool:
    """Зачисляет пополнение. Один и тот же платёж дважды не зачислится."""
    async with Session() as session:
        bonus = topup_bonus(stars)
        session.add(Payment(user_id=user_id, amount=stars, charge_id=charge_id, bonus=bonus))
        try:
            await session.flush()
        except IntegrityError:
            await session.rollback()
            return False
        await session.execute(update(User).where(User.id == user_id).values(
            balance=User.balance + stars * 100, bonus_balance=User.bonus_balance + bonus))
        await session.commit()
        return True


async def refund_payment_in_db(charge_id: str) -> Payment | None:
    async with Session() as session:
        result = await session.execute(
            update(Payment).where(Payment.charge_id == charge_id, Payment.refunded.is_(False)).values(refunded=True)
        )
        if result.rowcount != 1:
            await session.rollback()
            return None
        payment = await session.scalar(select(Payment).where(Payment.charge_id == charge_id))
        # забираем бонус этого платежа; если бонусные уже потрачены — недостающее списываем с баланса
        user = await session.get(User, payment.user_id)
        from_bonus = min(max(user.bonus_balance if user else 0, 0), payment.bonus)
        await session.execute(
            update(User).where(User.id == payment.user_id).values(
                balance=User.balance - payment.amount * 100 - (payment.bonus - from_bonus),
                bonus_balance=User.bonus_balance - from_bonus)
        )
        await session.commit()
        return payment


async def get_payment(charge_id: str) -> Payment | None:
    async with Session() as session:
        return await session.scalar(select(Payment).where(Payment.charge_id == charge_id))


def withdraw_fee(amount: int) -> int:
    """Комиссия за вывод в сотых ⭐ (округляем вверх до сотой)."""
    return (amount * WITHDRAW_FEE_PERCENT + 99) // 100


async def create_withdrawal(user_id: int, amount: int) -> tuple[Withdrawal | None, str]:
    """Создаёт заявку и сразу списывает сумму + комиссию с баланса. Возвращает (заявка, причина отказа)."""
    async with Session() as session:
        pending = await session.scalar(
            select(func.count()).select_from(Withdrawal).where(
                Withdrawal.user_id == user_id, Withdrawal.status == W_PENDING
            )
        )
        if pending:
            return None, "pending"
        fee = withdraw_fee(amount)
        need = amount + fee + await _hold_amount(session, user_id)
        result = await session.execute(
            update(User).where(User.id == user_id, User.balance >= need).values(balance=User.balance - amount - fee)
        )
        if result.rowcount != 1:
            await session.rollback()
            return None, "no_money"
        withdrawal = Withdrawal(user_id=user_id, amount=amount, fee=fee, status=W_PENDING)
        session.add(withdrawal)
        await session.commit()
        return withdrawal, ""


async def process_withdrawal(withdrawal_id: int, approve: bool) -> Withdrawal | None:
    """Админ подтвердил выплату или отклонил заявку (тогда звёзды возвращаются на баланс)."""
    async with Session() as session:
        result = await session.execute(
            update(Withdrawal)
            .where(Withdrawal.id == withdrawal_id, Withdrawal.status == W_PENDING)
            .values(status=W_PAID if approve else W_REJECTED, processed_at=utcnow())
        )
        if result.rowcount != 1:
            await session.rollback()
            return None
        withdrawal = await session.get(Withdrawal, withdrawal_id)
        if not approve:
            await session.execute(
                update(User).where(User.id == withdrawal.user_id)
                .values(balance=User.balance + withdrawal.amount + withdrawal.fee)
            )
        await session.commit()
        return withdrawal


async def pending_withdrawals(limit: int = 10) -> list[Withdrawal]:
    async with Session() as session:
        rows = await session.scalars(
            select(Withdrawal).where(Withdrawal.status == W_PENDING).order_by(Withdrawal.id).limit(limit)
        )
        return list(rows)
