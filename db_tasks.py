"""База данных: задания (подписка на канал / запуск бота) и каналы спонсоров."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError

from config import HOLD_HOURS
from db_models import (
    A_CONFIRMED,
    A_DONE,
    A_REVOKED,
    A_SKIPPED,
    Session,
    Sponsor,
    SponsorSub,
    T_ACTIVE,
    T_CANCELLED,
    T_COMPLETED,
    T_MODERATION,
    T_PAUSED,
    T_REJECTED,
    Task,
    TaskAction,
    User,
)
from db_wallet import _hold_amount


# =====================================================================
# БАЗА ДАННЫХ: задания
# =====================================================================

class DoneResult(Enum):
    OK = "ok"
    ALREADY = "already"   # уже выполнял или пропустил
    CLOSED = "closed"     # задание закончилось или остановлено


async def create_task(owner_id: int, kind: str, chat_id: int | None, target: str, title: str, url: str,
                      quantity: int, price: int, reward: int, auto_approve: bool) -> Task | None:
    """Списывает стоимость с баланса заказчика и создаёт задание. None — не хватило звёзд."""
    async with Session() as session:
        cost = quantity * price
        owner = await session.get(User, owner_id)
        from_bonus = min(max(owner.bonus_balance if owner else 0, 0), cost)  # сначала тратим бонусные
        rest = cost - from_bonus
        need = rest + await _hold_amount(session, owner_id)
        where = [User.id == owner_id, User.balance >= need]
        if from_bonus:
            where.append(User.bonus_balance >= from_bonus)
        result = await session.execute(
            update(User).where(*where).values(balance=User.balance - rest, bonus_balance=User.bonus_balance - from_bonus)
        )
        if result.rowcount != 1:
            await session.rollback()
            return None
        task = Task(
            owner_id=owner_id, kind=kind, chat_id=chat_id, target=target, title=title[:128], url=url,
            quantity=quantity, done_count=0, price=price, reward=reward, bonus_left=from_bonus,
            status=T_ACTIVE if auto_approve else T_MODERATION,
        )
        session.add(task)
        await session.commit()
        return task


async def get_task(task_id: int) -> Task | None:
    async with Session() as session:
        return await session.get(Task, task_id)


async def list_user_tasks(owner_id: int, limit: int = 10) -> list[Task]:
    async with Session() as session:
        rows = await session.scalars(
            select(Task).where(Task.owner_id == owner_id).order_by(Task.id.desc()).limit(limit)
        )
        return list(rows)


async def tasks_on_moderation(limit: int = 10) -> list[Task]:
    async with Session() as session:
        rows = await session.scalars(select(Task).where(Task.status == T_MODERATION).order_by(Task.id).limit(limit))
        return list(rows)


async def change_task_status(task_id: int, new_status: str, allowed_from: tuple[str, ...],
                             owner_id: int | None = None) -> bool:
    async with Session() as session:
        query = update(Task).where(Task.id == task_id, Task.status.in_(allowed_from))
        if owner_id is not None:
            query = query.where(Task.owner_id == owner_id)
        result = await session.execute(query.values(status=new_status))
        await session.commit()
        return result.rowcount == 1


async def _refund_to_owner(session, task: Task, amount: int) -> None:
    """Возврат заказчику: что было оплачено бонусными звёздами, возвращается бонусными (их нельзя вывести)."""
    to_bonus = min(amount, max(task.bonus_left, 0))
    if to_bonus:
        await session.execute(update(Task).where(Task.id == task.id).values(bonus_left=Task.bonus_left - to_bonus))
    await session.execute(update(User).where(User.id == task.owner_id).values(
        balance=User.balance + amount - to_bonus, bonus_balance=User.bonus_balance + to_bonus))


async def stop_task_with_refund(task_id: int, reject: bool, owner_id: int | None = None) -> tuple[Task, int] | None:
    """Отмена заказчиком или отклонение модератором. Возвращает (задание, сколько вернули)."""
    async with Session() as session:
        new_status = T_REJECTED if reject else T_CANCELLED
        allowed = (T_MODERATION,) if reject else (T_MODERATION, T_ACTIVE, T_PAUSED)
        query = update(Task).where(Task.id == task_id, Task.status.in_(allowed))
        if owner_id is not None:
            query = query.where(Task.owner_id == owner_id)
        result = await session.execute(query.values(status=new_status))
        if result.rowcount != 1:
            await session.rollback()
            return None
        task = await session.get(Task, task_id)
        refund = max(0, task.quantity - task.done_count) * task.price
        await _refund_to_owner(session, task, refund)
        await session.commit()
        return task, refund


def _available_tasks_query(user_id: int):
    acted = select(TaskAction.task_id).where(TaskAction.user_id == user_id)
    return select(Task).where(
        Task.status == T_ACTIVE,
        Task.done_count < Task.quantity,
        Task.owner_id != user_id,
        Task.id.not_in(acted),
    )


async def next_task_for(user_id: int) -> Task | None:
    async with Session() as session:
        return await session.scalar(_available_tasks_query(user_id).order_by(Task.id).limit(1))


async def find_bot_task(bot_username: str, user_id: int) -> Task | None:
    async with Session() as session:
        return await session.scalar(
            _available_tasks_query(user_id)
            .where(Task.kind == "bot", Task.target == bot_username.lower())
            .order_by(Task.id)
            .limit(1)
        )


async def skip_task(task_id: int, user_id: int) -> None:
    async with Session() as session:
        session.add(TaskAction(task_id=task_id, user_id=user_id, status=A_SKIPPED, reward=0))
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()


async def complete_task(task_id: int, user_id: int) -> tuple[DoneResult, Task | None, bool]:
    """Засчитывает выполнение. Возвращает (результат, задание, задание_закончилось)."""
    async with Session() as session:
        task = await session.get(Task, task_id)
        if task is None or task.owner_id == user_id:
            return DoneResult.CLOSED, task, False
        in_hold = task.kind == "channel" and HOLD_HOURS > 0
        session.add(TaskAction(task_id=task_id, user_id=user_id,
                               status=A_DONE if in_hold else A_CONFIRMED, reward=task.reward))
        try:
            await session.flush()
        except IntegrityError:
            await session.rollback()
            return DoneResult.ALREADY, task, False

        result = await session.execute(
            update(Task)
            .where(Task.id == task_id, Task.status == T_ACTIVE, Task.done_count < Task.quantity)
            .values(done_count=Task.done_count + 1)
        )
        if result.rowcount != 1:
            await session.rollback()
            return DoneResult.CLOSED, task, False

        await session.execute(update(User).where(User.id == user_id).values(balance=User.balance + task.reward))
        finished = await session.execute(
            update(Task)
            .where(Task.id == task_id, Task.status == T_ACTIVE, Task.done_count >= Task.quantity)
            .values(status=T_COMPLETED)
        )
        await session.commit()
        return DoneResult.OK, task, finished.rowcount == 1


@dataclass
class HeldAction:
    id: int
    user_id: int
    reward: int
    created_at: datetime
    chat_id: int
    title: str


async def actions_in_hold(limit: int = 2000) -> list[HeldAction]:
    async with Session() as session:
        rows = await session.execute(
            select(TaskAction.id, TaskAction.user_id, TaskAction.reward, TaskAction.created_at, Task.chat_id, Task.title)
            .join(Task, Task.id == TaskAction.task_id)
            .where(TaskAction.status == A_DONE, Task.kind == "channel")
            .order_by(TaskAction.id)
            .limit(limit)
        )
        return [HeldAction(*row) for row in rows]


async def confirm_action(action_id: int) -> None:
    async with Session() as session:
        await session.execute(
            update(TaskAction).where(TaskAction.id == action_id, TaskAction.status == A_DONE).values(status=A_CONFIRMED)
        )
        await session.commit()


async def revoke_action(action_id: int) -> TaskAction | None:
    """Исполнитель отписался раньше срока: списываем награду, заказчику возвращаем место."""
    async with Session() as session:
        result = await session.execute(
            update(TaskAction).where(TaskAction.id == action_id, TaskAction.status == A_DONE).values(status=A_REVOKED)
        )
        if result.rowcount != 1:
            await session.rollback()
            return None
        action = await session.get(TaskAction, action_id)
        task = await session.get(Task, action.task_id)
        await session.execute(update(User).where(User.id == action.user_id).values(balance=User.balance - action.reward))
        if task.status in (T_CANCELLED, T_REJECTED):
            # задание уже отменено — возвращаем заказчику стоимость этого места
            await _refund_to_owner(session, task, task.price)
        else:
            await session.execute(update(Task).where(Task.id == task.id).values(done_count=Task.done_count - 1))
            await session.execute(
                update(Task).where(Task.id == task.id, Task.status == T_COMPLETED).values(status=T_ACTIVE)
            )
        await session.commit()
        return action


# =====================================================================
# БАЗА ДАННЫХ: каналы ОП и общая статистика
# =====================================================================

async def list_sponsors() -> list[Sponsor]:
    async with Session() as session:
        return list(await session.scalars(select(Sponsor).order_by(Sponsor.id)))


async def add_sponsor(chat_id: int, title: str, url: str, quantity: int = 0) -> bool:
    async with Session() as session:
        session.add(Sponsor(chat_id=chat_id, title=title[:128], url=url, quantity=max(quantity, 0)))
        try:
            await session.commit()
            return True
        except IntegrityError:
            await session.rollback()
            return False


async def delete_sponsor(chat_id: int) -> bool:
    async with Session() as session:
        result = await session.execute(delete(Sponsor).where(Sponsor.chat_id == chat_id))
        await session.commit()
        return result.rowcount > 0


async def try_count_sponsor_sub(sponsor_id: int, user_id: int) -> bool:
    """Записывает нового подписчика канала-спонсора.

    Возвращает True, если спонсор набрал лимит и был удалён из ОП.
    Повторный вызов для того же пользователя ничего не делает.
    """
    async with Session() as session:
        session.add(SponsorSub(sponsor_id=sponsor_id, user_id=user_id))
        try:
            await session.flush()
        except IntegrityError:
            await session.rollback()
            return False
        sponsor = await session.get(Sponsor, sponsor_id)
        if sponsor is None:
            await session.rollback()
            return False
        sponsor.done_count += 1
        reached = sponsor.quantity > 0 and sponsor.done_count >= sponsor.quantity
        if reached:
            await session.delete(sponsor)
        await session.commit()
        return reached