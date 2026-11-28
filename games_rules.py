"""Игры: таблицы выигрышей и правила (какие игры есть и сколько платят)."""

from dataclasses import dataclass


# =====================================================================
# ИГРЫ: таблицы выигрышей
# Кубик бросает сам Telegram (sendDice) — ни игрок, ни бот не могут подкрутить результат.
# Множитель ×1.5 = игроку возвращается ставка × 1.5 (ставка уже внутри).
# =====================================================================

SLOT_SYMBOLS = ("BAR", "🍇", "🍋", "7️⃣")
SLOT_SEVEN = 3


def slot_reels(value: int) -> tuple[int, int, int]:
    """Значение слота 1..64 -> три барабана слева направо (номера в SLOT_SYMBOLS)."""
    v = value - 1
    return v & 3, (v >> 2) & 3, (v >> 4) & 3


def slot_multiplier(value: int) -> int:
    left, mid, right = slot_reels(value)
    if left == mid == right == SLOT_SEVEN:
        return 700                     # 7️⃣7️⃣7️⃣
    if left == mid == right:
        return 300                     # три одинаковых
    return 0


@dataclass(frozen=True)
class Game:
    key: str
    emoji: str                 # какой кубик бросает Telegram
    title: str
    action: str                # текст кнопки: «Крутить» / «Бросить»
    intro: str
    rules: str
    values: int                # Telegram выдаёт число от 1 до values
    payouts: dict[int, int]    # выпавшее число -> множитель в сотых (150 = ×1.5)
    delay: float               # сколько секунд идёт анимация


GAMES: dict[str, Game] = {
    "slots": Game(
        "slots", "🎰", "Слоты", "Крутить", "🎰 Крути барабаны и собирай выигрышную комбинацию",
        "7️⃣7️⃣7️⃣ — ×7\nТри одинаковых — ×3",
        64, {v: slot_multiplier(v) for v in range(1, 65) if slot_multiplier(v)}, 2.2,
    ),
    "dice": Game(
        "dice", "🎲", "Кости", "Бросить", "🎲 Бросай кубик: выигрывают 4, 5 и 6",
        "6 — ×2\n5 — ×1.3\n4 — ×1.1", 6, {6: 200, 5: 130, 4: 110}, 3.5,
    ),
    "basket": Game(
        "basket", "🏀", "Баскетбол", "Бросить", "🏀 Попади мячом в кольцо чисто, без касания",
        "Чистое попадание — ×2.5", 5, {5: 250}, 4.0,
    ),
    "bowling": Game(
        "bowling", "🎳", "Боулинг", "Бросить", "🎳 Сбей все кегли одним броском",
        "Страйк — ×3", 6, {6: 300}, 3.5,
    ),
}
GAME_WAIT_FACTOR = 1.0   # 0 — не ждать анимацию (для тестов)


def game_rtp(game: Game) -> float:
    """Сколько процентов ставок в среднем возвращается игрокам."""
    return sum(game.payouts.values()) / game.values


GAME_MAX_RTP = 90   # игра не может возвращать игрокам больше 90% ставок — запас, чтобы бот был в плюсе

for _game in GAMES.values():
    if game_rtp(_game) > GAME_MAX_RTP:
        raise SystemExit(f"❌ Игра «{_game.title}» возвращает игрокам {game_rtp(_game):.1f}% ставок, "
                         f"а можно не больше {GAME_MAX_RTP}%. Уменьши множители.")
