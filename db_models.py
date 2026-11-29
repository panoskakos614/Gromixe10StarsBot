"""База данных: таблицы, подключение к базе, создание и обновление таблиц при запуске."""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Integer,
    String,
    UniqueConstraint,
    event as sa_event,
    inspect,
    text,
)
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from config import DATABASE_URL, log, utcnow


# =====================================================================
# БАЗА ДАННЫХ: таблицы
# =====================================================================

class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)  # Telegram ID
    username: Mapped[str | None] = mapped_column(String(64), nullable=True)
    first_name: Mapped[str | None] = mapped_column(String(128), nullable=True)

    referrer_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, index=True)  # кто пригласил
    was_member_before: Mapped[bool] = mapped_column(Boolean, default=False)  # был подписан до бота
    ref_counted: Mapped[bool] = mapped_column(Boolean, default=False)  # засчитан пригласившему
    counted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    ref_status: Mapped[str | None] = mapped_column(String(16), nullable=True)  # hold / ok / revoked
    ref_reward: Mapped[int] = mapped_column(Integer, default=0)  # сколько получил пригласивший

    points: Mapped[int] = mapped_column(Integer, default=0, index=True)  # засчитанные друзья (для топа)
    balance: Mapped[int] = mapped_column(Integer, default=0)  # баланс в сотых долях ⭐
    bonus_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # когда брал бонус
    game_bet: Mapped[int] = mapped_column(Integer, default=100)  # ставка в играх, сотые ⭐
    bonus_total: Mapped[int] = mapped_column(Integer, default=0)  # сколько всего получил бонусов дня
    bonus_balance: Mapped[int] = mapped_column(Integer, default=0)  # бонусные ⭐ от пополнений — только на задания
    risk: Mapped[int] = mapped_column(Integer, default=0)  # риск накрутки 0..100, -1 — админ проверил вручную
    risk_notes: Mapped[str | None] = mapped_column(String(255), nullable=True)
    risk_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    is_banned: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Sponsor(Base):
    """Дополнительные каналы обязательной подписки (основной задаётся в CHANNEL_ID)."""
    __tablename__ = "sponsors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    title: Mapped[str] = mapped_column(String(128))
    url: Mapped[str] = mapped_column(String(256))
    quantity: Mapped[int] = mapped_column(Integer, default=0)  # сколько подписчиков нужно, 0 — без лимита
    done_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class SponsorSub(Base):
    """Кто уже засчитан подписчиком канала-спонсора (чтобы не считать одного дважды)."""
    __tablename__ = "sponsor_subs"
    __table_args__ = (UniqueConstraint("sponsor_id", "user_id", name="uq_sponsor_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sponsor_id: Mapped[int] = mapped_column(Integer, index=True)
    user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class PromoCode(Base):
    """Чек на звёзды и активации."""
    __tablename__ = "promo_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    stars: Mapped[int] = mapped_column(Integer, default=0)  # сотые ⭐ на баланс
    bonus: Mapped[int] = mapped_column(Integer, default=0)  # сотые ⭐ активаций (бонусные, только на задания)
    max_uses: Mapped[int] = mapped_column(Integer, default=1)
    used_count: Mapped[int] = mapped_column(Integer, default=0)
    created_by: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Task(Base):
    """Задание: подписаться на канал или запустить бота."""
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(BigInteger, index=True)
    kind: Mapped[str] = mapped_column(String(16))  # channel / bot
    chat_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)  # для канала
    target: Mapped[str] = mapped_column(String(64), index=True)  # username бота маленькими буквами
    title: Mapped[str] = mapped_column(String(128))
    url: Mapped[str] = mapped_column(String(256))
    quantity: Mapped[int] = mapped_column(Integer)
    done_count: Mapped[int] = mapped_column(Integer, default=0)
    price: Mapped[int] = mapped_column(Integer)  # сколько заплатил заказчик за 1 выполнение (сотые ⭐)
    reward: Mapped[int] = mapped_column(Integer)  # сколько получает исполнитель (сотые ⭐)
    status: Mapped[str] = mapped_column(String(16), index=True)
    bonus_left: Mapped[int] = mapped_column(Integer, default=0)  # бонусные ⭐ внутри задания (вернутся бонусными)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class TaskAction(Base):
    """Что пользователь сделал с заданием: выполнил, пропустил, награду списали."""
    __tablename__ = "task_actions"
    __table_args__ = (UniqueConstraint("task_id", "user_id", name="uq_task_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(Integer, index=True)
    user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    status: Mapped[str] = mapped_column(String(16), index=True)  # done / confirmed / revoked / skipped
    reward: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Payment(Base):
    """Пополнения через Telegram Stars."""
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    amount: Mapped[int] = mapped_column(Integer)  # в целых звёздах
    charge_id: Mapped[str] = mapped_column(String(128), unique=True)
    refunded: Mapped[bool] = mapped_column(Boolean, default=False)
    bonus: Mapped[int] = mapped_column(Integer, default=0)  # бонус к пополнению, сотые ⭐
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Withdrawal(Base):
    """Заявки на вывод звёзд."""
    __tablename__ = "withdrawals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    amount: Mapped[int] = mapped_column(Integer)  # сотые ⭐
    fee: Mapped[int] = mapped_column(Integer, default=0)  # комиссия за вывод, сотые ⭐
    status: Mapped[str] = mapped_column(String(16), index=True)  # pending / paid / rejected
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class GameRound(Base):
    """Сыгранные игры: ставка, что выпало, сколько выиграно."""
    __tablename__ = "game_rounds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    game: Mapped[str] = mapped_column(String(16))
    bet: Mapped[int] = mapped_column(Integer)      # сотые ⭐
    value: Mapped[int] = mapped_column(Integer)    # что выпало
    payout: Mapped[int] = mapped_column(Integer)   # сколько вернули игроку (0 — проигрыш)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class CustomEmoji(Base):
    """Премиум-эмодзи, заданные в админке (/emoji). Пустой emoji_id — смайл выключен."""
    __tablename__ = "custom_emoji"

    emoji: Mapped[str] = mapped_column(String(32), primary_key=True)  # обычный смайл, например ⭐
    emoji_id: Mapped[str] = mapped_column(String(32), default="")     # ID премиум-эмодзи


# Статусы
T_MODERATION, T_ACTIVE, T_PAUSED = "moderation", "active", "paused"
T_COMPLETED, T_CANCELLED, T_REJECTED = "completed", "cancelled", "rejected"
A_DONE, A_CONFIRMED, A_REVOKED, A_SKIPPED = "done", "confirmed", "revoked", "skipped"
W_PENDING, W_PAID, W_REJECTED = "pending", "paid", "rejected"
REF_HOLD, REF_OK, REF_REVOKED = "hold", "ok", "revoked"
REF_FRAUD = "fraud"  # друг похож на накрутку — не засчитывается (админ может снять: /trust)
REF_STATUS_NAMES = {REF_HOLD: "на проверке", REF_OK: "проверен", REF_REVOKED: "списан за отписку",
                    REF_FRAUD: "похож на накрутку — /trust, если это ошибка"}

TASK_EMOJI = {T_COMPLETED: "✅", T_ACTIVE: "🔥", T_CANCELLED: "⛔", T_PAUSED: "⏸", T_MODERATION: "⏳", T_REJECTED: "⚠️"}
TASK_STATUS_NAME = {
    T_COMPLETED: "завершено", T_ACTIVE: "выполняется", T_CANCELLED: "отменено",
    T_PAUSED: "на паузе", T_MODERATION: "на модерации", T_REJECTED: "отклонено модерацией",
}

_pool_options = {"pool_size": 10, "max_overflow": 20, "pool_recycle": 1800} if DATABASE_URL.startswith("postgresql") else {}
engine = create_async_engine(DATABASE_URL, echo=False, pool_pre_ping=True, **_pool_options)
Session = async_sessionmaker(engine, expire_on_commit=False)

if DATABASE_URL.startswith("sqlite"):
    @sa_event.listens_for(engine.sync_engine, "connect")
    def _sqlite_speedup(dbapi_connection, _record) -> None:
        """WAL — чтение не ждёт запись, synchronous=NORMAL — запись в разы быстрее и всё ещё надёжно."""
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()

# Колонки, добавленные после первой версии бота: при запуске они сами добавятся
# в уже существующую базу. Значение — DEFAULT для старых строк.
NEW_USER_COLUMNS = {
    "was_member_before": "FALSE",
    "ref_status": None,
    "ref_reward": "0",
    "balance": "0",
    "bonus_at": None,
    "game_bet": "100",
    "bonus_total": "0",
    "bonus_balance": "0",
    "risk": "0",
    "risk_notes": None,
    "risk_at": None,
}
NEW_COLUMNS = {
    "users": (User, NEW_USER_COLUMNS),
    "withdrawals": (Withdrawal, {"fee": "0"}),
    "tasks": (Task, {"bonus_left": "0"}),
    "payments": (Payment, {"bonus": "0"}),
    "sponsors": (Sponsor, {"quantity": "0", "done_count": "0"}),
}


async def init_db() -> None:
    def _migrate(sync_conn) -> list[str]:
        Base.metadata.create_all(sync_conn)
        added = []
        for table, (model, columns) in NEW_COLUMNS.items():
            existing = {col["name"] for col in inspect(sync_conn).get_columns(table)}
            for name, default in columns.items():
                if name in existing:
                    continue
                col_type = model.__table__.c[name].type.compile(dialect=sync_conn.dialect)
                ddl = f"ALTER TABLE {table} ADD COLUMN {name} {col_type}"
                if default is not None:
                    ddl += f" NOT NULL DEFAULT {default}"
                sync_conn.execute(text(ddl))
                added.append(f"{table}.{name}")
        return added

    async with engine.begin() as conn:
        added = await conn.run_sync(_migrate)
    for name in added:
        log.info("В базу добавлена колонка %s", name)