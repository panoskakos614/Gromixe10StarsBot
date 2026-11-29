"""Пользователь: выполнение заданий, свои задания заказчика, начало создания задания."""

from html import escape

from aiogram import Bot, F
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup

from config import ADMIN_IDS, BOT_TASK_PRICE, BOT_TASK_REWARD, SUB_TASK_PRICE, SUB_TASK_REWARD, fmt
from utils import safe_send
from db_models import TASK_EMOJI, TASK_STATUS_NAME, T_ACTIVE, T_MODERATION, T_PAUSED, Task
from db_tasks import (
    DoneResult,
    change_task_status,
    complete_task,
    create_task,
    get_task,
    list_user_tasks,
    skip_task,
    stop_task_with_refund,
)
from antifraud import task_speed_problem
from subscription import bot_is_admin, member_status
from keyboards import btn, cb_int, edit_or_send, kb, task_kind_name, BANNER_URL
from task_view import show_task
from admin_cards import send_moderation_card
from user_start import TaskForm, gate_callback, try_credit, user_router


# ---------- Задания: выполнение ----------


async def after_task_done(bot: Bot, task: Task, finished: bool) -> None:
    if finished:
        await safe_send(bot, task.owner_id,
                        f"✅ Задание #{task.id} «{escape(task.title)}» выполнено полностью: {task.quantity} из {task.quantity}.")


@user_router.callback_query(F.data.startswith("tdone:"))
async def task_confirm(call: CallbackQuery, bot: Bot) -> None:
    if not await gate_callback(call, bot):
        return
    task = await get_task(cb_int(call.data) or 0)
    if task is None or task.kind != "channel" or task.status != T_ACTIVE:
        await call.answer("Это задание уже недоступно")
        await show_task(bot, call.from_user.id, call)
        return
    problem = await task_speed_problem(call.from_user.id, task.id)
    if problem:
        await call.answer(problem, show_alert=True)
        return
    status = await member_status(bot, task.chat_id, call.from_user.id)
    if status is None:
        await call.answer("Не получилось проверить подписку. Попробуй позже.", show_alert=True)
        return
    if not status:
        await call.answer("Ты ещё не подписался на канал 🙁", show_alert=True)
        return
    result, task, finished = await complete_task(task.id, call.from_user.id)
    if result == DoneResult.OK:
        await call.answer(f"+{fmt(task.reward)}⭐")
        await after_task_done(bot, task, finished)
        await try_credit(bot, call.from_user)
        await show_task(bot, call.from_user.id, call, prefix=f"✅ Засчитано: <b>+{fmt(task.reward)}⭐</b>\n\n")
    elif result == DoneResult.ALREADY:
        await call.answer("Ты уже выполнял это задание")
        await show_task(bot, call.from_user.id, call)
    else:
        await call.answer("Задание уже закончилось")
        await show_task(bot, call.from_user.id, call)


@user_router.callback_query(F.data.startswith("tskip:"))
async def task_skip(call: CallbackQuery, bot: Bot) -> None:
    task_id = cb_int(call.data)
    if task_id:
        await skip_task(task_id, call.from_user.id)
    await call.answer()
    await show_task(bot, call.from_user.id, call)


# ---------- Задания: свои (заказчик) ----------

@user_router.callback_query(F.data == "mytasks")
async def my_tasks(call: CallbackQuery, bot: Bot) -> None:
    await call.answer()
    tasks = await list_user_tasks(call.from_user.id)
    legend = (
        "📋 <b>МОИ ЗАДАНИЯ</b>\n\n"
        "Статусы: ✅ готово · 🔥 идёт · ⏸ пауза · ⏳ проверка · ⛔ отменено · ⚠️ не прошло проверку\n\n"
    )
    if not tasks:
        await edit_or_send(call, bot, legend + "Заданий пока нет — создай первое!",
                           kb([btn("➕ Новое задание", "newtask", style="primary")], [btn("↩️ Назад", "cabinet")]),
                           photo_url=BANNER_URL)
        return
    rows = [[btn(f"{TASK_EMOJI.get(t.status, '•')} #{t.id} {t.title[:22]} — {t.done_count}/{t.quantity}",
                 f"mytask:{t.id}")] for t in tasks]
    await edit_or_send(call, bot, legend + "Выбери задание 👇", kb(*rows, [btn("↩️ Назад", "cabinet")]), photo_url=BANNER_URL)


def my_task_view(task: Task) -> tuple[str, InlineKeyboardMarkup]:
    text_ = (
        f"{TASK_EMOJI.get(task.status, '•')} <b>ЗАДАНИЕ #{task.id}</b>\n\n"
        f"Тип: {task_kind_name(task.kind)}\n"
        f"Цель: <a href=\"{escape(task.url)}\">{escape(task.title)}</a>\n"
        f"Выполнено: <b>{task.done_count} из {task.quantity}</b>\n"
        f"Цена: {fmt(task.price)}⭐ за одно выполнение\n"
        f"Статус: {TASK_STATUS_NAME.get(task.status, task.status)}"
    )
    rows = []
    if task.status == T_ACTIVE:
        rows.append([btn("⏸ Пауза", f"tpause:{task.id}")])
    if task.status == T_PAUSED:
        rows.append([btn("▶️ Продолжить", f"tresume:{task.id}", style="success")])
    if task.status in (T_MODERATION, T_ACTIVE, T_PAUSED):
        rows.append([btn("❌ Отменить и вернуть остаток", f"tcancel:{task.id}", style="danger")])
    rows.append([btn("↩️ К списку", "mytasks")])
    return text_, kb(*rows)


@user_router.callback_query(F.data.startswith("mytask:"))
async def my_task_details(call: CallbackQuery, bot: Bot) -> None:
    task = await get_task(cb_int(call.data) or 0)
    if task is None or task.owner_id != call.from_user.id:
        await call.answer("Задание не найдено")
        return
    await call.answer()
    await edit_or_send(call, bot, *my_task_view(task))


@user_router.callback_query(F.data.startswith("tpause:"))
async def my_task_pause(call: CallbackQuery, bot: Bot) -> None:
    task_id = cb_int(call.data) or 0
    ok = await change_task_status(task_id, T_PAUSED, (T_ACTIVE,), owner_id=call.from_user.id)
    await call.answer("Задание на паузе" if ok else "Не получилось")
    task = await get_task(task_id)
    if task and task.owner_id == call.from_user.id:
        await edit_or_send(call, bot, *my_task_view(task))


@user_router.callback_query(F.data.startswith("tresume:"))
async def my_task_resume(call: CallbackQuery, bot: Bot) -> None:
    task = await get_task(cb_int(call.data) or 0)
    if task is None or task.owner_id != call.from_user.id:
        await call.answer("Задание не найдено")
        return
    if task.kind == "channel" and not await bot_is_admin(bot, task.chat_id):
        await call.answer("Сначала верни бота в администраторы канала", show_alert=True)
        return
    ok = await change_task_status(task.id, T_ACTIVE, (T_PAUSED,), owner_id=call.from_user.id)
    await call.answer("Задание снова выполняется" if ok else "Не получилось")
    task = await get_task(task.id)
    await edit_or_send(call, bot, *my_task_view(task))


@user_router.callback_query(F.data.startswith("tcancel:"))
async def my_task_cancel_ask(call: CallbackQuery, bot: Bot) -> None:
    task = await get_task(cb_int(call.data) or 0)
    if task is None or task.owner_id != call.from_user.id:
        await call.answer("Задание не найдено")
        return
    await call.answer()
    refund = max(0, task.quantity - task.done_count) * task.price
    await edit_or_send(
        call, bot,
        f"Точно отменить задание #{task.id}?\nНа баланс вернётся <b>{fmt(refund)}⭐</b> за невыполненную часть.",
        kb([btn("❌ Да, отменить", f"tcancelok:{task.id}", style="danger")], [btn("↩️ Назад", f"mytask:{task.id}")]),
    )


@user_router.callback_query(F.data.startswith("tcancelok:"))
async def my_task_cancel(call: CallbackQuery, bot: Bot) -> None:
    result = await stop_task_with_refund(cb_int(call.data) or 0, reject=False, owner_id=call.from_user.id)
    if result is None:
        await call.answer("Это задание уже нельзя отменить")
        return
    task, refund = result
    await call.answer("Задание отменено")
    await edit_or_send(call, bot, f"⛔ Задание #{task.id} отменено. Вернули на баланс: <b>{fmt(refund)}⭐</b>",
                       kb([btn("↩️ К списку", "mytasks")]))


# ---------- Задания: создание ----------

@user_router.callback_query(F.data == "newtask")
async def new_task_menu(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    await call.answer()
    
    text = (
        "➕ <b>НОВАЯ ЗАДАЧА</b>\n\n"
        "Пользователи системы выполнят твоё задание за награду, а ты платишь только за результат.\n\n"
        f"🤖 <b>Запуски бота</b> — {fmt(BOT_TASK_PRICE)}⭐ за каждого нового пользователя\n"
        f"👥 <b>Подписчики канала</b> — {fmt(SUB_TASK_PRICE)}⭐ за каждого подписчика\n\n"
        "Что продвигаем? 👇"
    )
    markup = kb(
        [btn("🤖 Запуски бота", "newtask:bot", style="primary")],
        [btn("👥 Подписчики канала", "newtask:channel", style="primary")],
        [btn("↩️ Назад", "cabinet")],
    )
    await edit_or_send(call, bot, text, markup, photo_url=BANNER_URL)


@user_router.callback_query(F.data == "newtask:channel")
async def new_task_channel(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    await state.set_state(TaskForm.channel)
    await call.answer()
    me = await bot.me()
    await bot.send_message(
        call.from_user.id,
        "👥 <b>ПОДПИСЧИКИ КАНАЛА</b>\n\n"
        f"1️⃣ Добавь бота @{me.username} в администраторы своего канала. Права можно минимальные; "
        "если канал приватный — включи «Пригласительные ссылки».\n"
        "2️⃣ Перешли сюда любой пост из канала или пришли его @username.\n\n"
        "Отмена: /cancel",
    )


@user_router.callback_query(F.data == "newtask:bot")
async def new_task_bot(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    await state.set_state(TaskForm.bot)
    await call.answer()
    await bot.send_message(
        call.from_user.id,
        "🤖 <b>ЗАПУСКИ БОТА</b>\n\n"
        "Пришли ссылку на своего бота (например https://t.me/my_bot или https://t.me/my_bot?start=promo) "
        "или его @username.\n\n"
        "Исполнитель запустит бота и перешлёт сюда сообщение от него — так бот проверит, что запуск был.\n\n"
        "Отмена: /cancel",
    )


@user_router.callback_query(F.data == "newtask_pay", StateFilter(TaskForm.confirm))
async def new_task_pay(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    data = await state.get_data()
    await state.clear()
    is_admin = call.from_user.id in ADMIN_IDS
    price = SUB_TASK_PRICE if data["kind"] == "channel" else BOT_TASK_PRICE
    reward = SUB_TASK_REWARD if data["kind"] == "channel" else BOT_TASK_REWARD
    task = await create_task(
        owner_id=call.from_user.id, kind=data["kind"], chat_id=data.get("chat_id"), target=data["target"],
        title=data["title"], url=data["url"], quantity=data["quantity"], price=price, reward=reward,
        auto_approve=is_admin,
    )
    if task is None:
        await call.answer("Не хватает звёзд на балансе", show_alert=True)
        await edit_or_send(call, bot, "Не хватает звёзд на балансе 🙁", kb([btn("➕ Пополнить баланс", "topup", style="success")]))
        return
    await call.answer("Готово ✅")
    if is_admin:
        await edit_or_send(call, bot, f"🔥 Задание #{task.id} запущено (ты админ — без модерации).",
                           kb([btn("📋 Мои задания", "mytasks")]))
        return
    await edit_or_send(call, bot, f"⏳ Задание #{task.id} оплачено и отправлено на модерацию. "
                                  f"Сообщу, когда его проверят.", kb([btn("📋 Мои задания", "mytasks")]))
    await send_moderation_card(bot, task)


@user_router.callback_query(F.data.in_({"newtask_pay", "newtask_cancel"}))
async def new_task_cancel(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    await call.answer("Отменено" if call.data == "newtask_cancel" else "Создай задание заново")
    await edit_or_send(call, bot, "Создание задания отменено.", kb([btn("↩️ В кабинет", "cabinet")]))