"""Пользователь: игры на баланс (слоты, кости, баскетбол, боулинг)."""

import asyncio
import re

from aiogram import Bot, F
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from config import GAMES_ENABLED, GAME_MAX_BET, GAME_MIN_BET, _is_number, fmt
from utils import notify_admins
from games_rules import GAMES, GAME_WAIT_FACTOR, Game
from db_users import add_balance, get_user, register_user
from db_wallet import get_wallet
from db_games import clamp_bet, finish_round, place_bet, set_game_bet
from keyboards import BTN_GAMES, btn, edit_or_send, kb, menu_button, user_link
from user_start import gate_callback, gate_message, user_router


# ---------- Игры ----------

class GameForm(StatesGroup):
    bet = State()


BET_PRESETS = [50, 100, 200, 500, 1000, 2500]  # сотые ⭐
BIG_WIN_ALERT = 5000                           # о выигрышах от 50⭐ сообщаем админу
_playing: set[int] = set()                     # кто сейчас ждёт результат — второй раз нажать нельзя
GAMES_TEXT = "🎮 <b>Игры</b>\n\nСтавка — с баланса, выигрыш — сразу на баланс.\nВыбери игру 👇"


def games_menu_kb() -> InlineKeyboardMarkup:
    b = [btn(f"{g.emoji} {g.title}", f"game:{g.key}") for g in GAMES.values()]
    return kb(b[0:2], b[2:4])


def game_from(data: str | None) -> Game | None:
    parts = (data or "").split(":")
    return GAMES.get(parts[1]) if len(parts) > 1 else None


async def game_screen(user_id: int, game: Game, prefix: str = "") -> tuple[str, InlineKeyboardMarkup]:
    user = await get_user(user_id)
    wallet = await get_wallet(user_id)
    bet = clamp_bet(user.game_bet if user else None)
    hold = f" (ещё {fmt(wallet.hold)}⭐ на проверке)" if wallet.hold else ""
    text_ = (
        f"{prefix}{game.emoji} <b>{game.title}</b>\n"
        f"💰 Баланс: <b>{fmt(max(wallet.available, 0))}⭐</b>{hold}\n\n"
        f"{game.rules}"
    )
    markup = kb(
        [btn(f"⭐ {fmt(bet)} | Изменить ставку", f"gbet:{game.key}")],
        [btn(f"{game.emoji} {game.action}", f"gplay:{game.key}", style="success"), btn("↩️ Назад", "games")],
    )
    return text_, markup


def parse_stars(raw: str | None) -> int | None:
    """'1.5' / '1,5' / '2' -> сотые ⭐. Всё остальное — None."""
    value = (raw or "").strip().replace(",", ".")
    if not re.fullmatch(r"\d{1,6}(\.\d{1,2})?", value):
        return None
    return round(float(value) * 100)


@user_router.message(menu_button(BTN_GAMES))
@user_router.message(Command("games"))
async def games_screen(message: Message, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    if not GAMES_ENABLED:
        await message.answer("🎮 Игры сейчас выключены.")
        return
    if not await gate_message(message, bot):
        return
    await register_user(message.from_user, None, was_member=True)
    await message.answer(GAMES_TEXT, reply_markup=games_menu_kb())


@user_router.callback_query(F.data == "games")
async def games_callback(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    await state.clear()
    await call.answer()
    await edit_or_send(call, bot, GAMES_TEXT, games_menu_kb())


@user_router.callback_query(F.data.startswith("game:"))
async def game_open(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    game = game_from(call.data)
    if game is None or not GAMES_ENABLED:
        await call.answer("Игра недоступна")
        return
    await state.clear()
    await call.answer()
    text_, markup = await game_screen(call.from_user.id, game)
    await edit_or_send(call, bot, text_, markup)


@user_router.callback_query(F.data.startswith("gbet:"))
async def game_bet_menu(call: CallbackQuery, bot: Bot) -> None:
    game = game_from(call.data)
    if game is None:
        await call.answer("Игра недоступна")
        return
    presets = sorted({GAME_MIN_BET, GAME_MAX_BET, *(b for b in BET_PRESETS if GAME_MIN_BET <= b <= GAME_MAX_BET)})
    buttons = [btn(f"{fmt(b)}⭐", f"gset:{game.key}:{b}") for b in presets]
    rows = [buttons[i:i + 3] for i in range(0, len(buttons), 3)]
    await call.answer()
    await edit_or_send(
        call, bot, f"⭐ Выбери ставку — от {fmt(GAME_MIN_BET)} до {fmt(GAME_MAX_BET)}⭐:",
        kb(*rows, [btn("✏️ Своя ставка", f"gcustom:{game.key}")], [btn("↩️ Назад", f"game:{game.key}")]),
    )


@user_router.callback_query(F.data.startswith("gset:"))
async def game_bet_set(call: CallbackQuery, bot: Bot) -> None:
    game = game_from(call.data)
    raw = (call.data or "").split(":")[-1]
    bet = int(raw) if _is_number(raw) and len(raw) <= 9 else 0
    if game is None or not GAME_MIN_BET <= bet <= GAME_MAX_BET:
        await call.answer("Такую ставку поставить нельзя")
        return
    await register_user(call.from_user, None, was_member=True)
    await set_game_bet(call.from_user.id, bet)
    await call.answer(f"Ставка: {fmt(bet)}⭐")
    text_, markup = await game_screen(call.from_user.id, game)
    await edit_or_send(call, bot, text_, markup)


@user_router.callback_query(F.data.startswith("gcustom:"))
async def game_bet_custom(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    game = game_from(call.data)
    if game is None:
        await call.answer("Игра недоступна")
        return
    await state.set_state(GameForm.bet)
    await state.update_data(game=game.key)
    await call.answer()
    await bot.send_message(call.from_user.id, f"✏️ Напиши ставку числом — от {fmt(GAME_MIN_BET)} до "
                                              f"{fmt(GAME_MAX_BET)}⭐. Например: 1.5\nОтмена: /cancel")


@user_router.message(StateFilter(GameForm.bet))
async def game_bet_input(message: Message, state: FSMContext) -> None:
    game = GAMES.get((await state.get_data()).get("game", ""), GAMES["slots"])
    bet = parse_stars(message.text)
    if bet is None or not GAME_MIN_BET <= bet <= GAME_MAX_BET:
        await message.answer(f"Нужно число от {fmt(GAME_MIN_BET)} до {fmt(GAME_MAX_BET)}, например 1.5. "
                             f"Отмена: /cancel")
        return
    await state.clear()
    await register_user(message.from_user, None, was_member=True)
    await set_game_bet(message.from_user.id, bet)
    text_, markup = await game_screen(message.from_user.id, game, prefix=f"✅ Ставка: <b>{fmt(bet)}⭐</b>\n\n")
    await message.answer(text_, reply_markup=markup)


@user_router.callback_query(F.data.startswith("gplay:"))
async def game_play(call: CallbackQuery, bot: Bot, state: FSMContext) -> None:
    game = game_from(call.data)
    if game is None or not GAMES_ENABLED:
        await call.answer("Игра недоступна", show_alert=True)
        return
    user_id = call.from_user.id
    if user_id in _playing:
        await call.answer("Подожди, прошлая игра ещё идёт ⏳")
        return
    _playing.add(user_id)
    try:
        if not await gate_callback(call, bot):
            return
        await state.clear()
        user = await get_user(user_id)
        bet = clamp_bet(user.game_bet if user else None)
        if user is None or not await place_bet(user_id, bet):
            wallet = await get_wallet(user_id)
            await call.answer(f"Не хватает звёзд: доступно {fmt(max(wallet.available, 0))}⭐, ставка {fmt(bet)}⭐.\n"
                              f"Уменьши ставку или пополни баланс.", show_alert=True)
            return
        await call.answer()
        try:
            dice_message = await bot.send_dice(user_id, emoji=game.emoji)
        except TelegramAPIError:
            await add_balance(user_id, bet)  # кубик не отправился — ставку возвращаем
            return
        value = dice_message.dice.value if dice_message.dice else 0
        multiplier = game.payouts.get(value, 0)
        payout = bet * multiplier // 100
        await finish_round(user_id, game.key, bet, value, payout)  # выигрыш начисляем сразу
        await asyncio.sleep(game.delay * GAME_WAIT_FACTOR)         # ждём, пока доиграет анимация
        if payout:
            prefix = f"🎉 <b>Выигрыш: +{fmt(payout)}⭐</b> (×{fmt(multiplier)})\n\n"
        else:
            prefix = f"😔 Ставка {fmt(bet)}⭐ не сыграла\n\n"
        text_, markup = await game_screen(user_id, game, prefix)
        await bot.send_message(user_id, text_, reply_markup=markup)
        if payout >= BIG_WIN_ALERT:
            await notify_admins(bot, f"🎮 Крупный выигрыш: {user_link(user, user_id)} — {game.title}, "
                                     f"ставка {fmt(bet)}⭐, выигрыш {fmt(payout)}⭐")
    finally:
        _playing.discard(user_id)
