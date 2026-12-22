"""Euro cash handling. All amounts are whole cents, because floats are not exact."""
import re
from collections import Counter

NOTES = (1000, 500)
COINS = (200, 100, 50, 20, 10)  # change is paid out only in coins
ACCEPTED = NOTES + COINS
START_COINS = {coin: 10 for coin in COINS}  # coins the machine keeps for change

_EUROS = re.compile(r"([0-9]{1,3})(?:\.([0-9]{1,2}))?")
_CENTS = re.compile(r"([0-9]{1,3})c")


def format_money(cents: int) -> str:
    return f"€{cents // 100}.{cents % 100:02d}"


def format_denomination(cents: int) -> str:
    """€2 for a whole euro amount, €0.50 otherwise."""
    return f"€{cents // 100}" if cents % 100 == 0 else format_money(cents)


def format_coins(values: list[int] | Counter) -> str:
    """Describe coins and notes like '2 × €2, 1 × €0.50', largest first."""
    counts = Counter(values)
    return ", ".join(
        f"{counts[value]} × {format_denomination(value)}"
        for value in sorted(counts, reverse=True)
        if counts[value] > 0
    )


def parse_money(text: str) -> list[int]:
    """Turn input like '2 0.50 10' into cents: [200, 50, 1000].

    Each word is one coin or note: 10, 5, 2, 1, 0.50, 0.20, 0.10 (or 50c, 20c, 10c).
    Raise ValueError with a message for the user if a word is not one of them.
    """
    values = []
    for word in text.replace(",", " ").split():
        amount = word.lower().strip("€")
        euros, cents = _EUROS.fullmatch(amount), _CENTS.fullmatch(amount)
        if euros:
            value = int(euros[1]) * 100 + int((euros[2] or "0").ljust(2, "0"))
        elif cents:
            value = int(cents[1])
        else:
            value = None
        if value not in ACCEPTED:
            raise ValueError(f"'{word}' is not a coin or note this machine accepts.")
        values.append(value)
    return values


def make_change(amount: int, available: Counter) -> list[int] | None:
    """Return the fewest coins that add up to amount, using only the coins available.

    Return None if exact change cannot be made. A simple "largest coin first" rule
    can fail when coins run low (60c from 50c + 3 × 20c), so this tries every total.
    """
    best: dict[int, list[int]] = {0: []}
    for coin in COINS:
        for _ in range(min(available[coin], amount // coin)):
            for total, coins in list(best.items()):
                new_total = total + coin
                if new_total <= amount and (
                    new_total not in best or len(coins) + 1 < len(best[new_total])
                ):
                    best[new_total] = coins + [coin]
    return best.get(amount)


class MoneyMachine:
    def __init__(self, profit: int = 0, cash: dict[int, int] | None = None) -> None:
        self.profit = profit
        self.cash = Counter(START_COINS if cash is None else cash)
        if any(value not in ACCEPTED or count < 0 for value, count in self.cash.items()):
            raise ValueError("unknown coin or negative count in the cash box")

    def pay(self, cost: int, inserted: list[int]) -> list[int] | None:
        """Take a payment and return the change in coins (empty list = exact money).

        Return None, and keep nothing, if the machine cannot give exact change.
        """
        total = sum(inserted)
        if total < cost:
            raise ValueError("not enough money inserted")
        with_payment = self.cash + Counter(inserted)
        change = make_change(total - cost, with_payment)
        if change is None:
            return None
        self.cash = with_payment - Counter(change)
        self.profit += cost
        return change

    def refill_coins(self) -> None:
        """Top up every coin used for change to its starting amount."""
        for coin, count in START_COINS.items():
            self.cash[coin] = max(self.cash[coin], count)

    def report(self) -> str:
        total = sum(value * count for value, count in self.cash.items())
        contents = format_coins(self.cash) or "empty"
        return f"Sales: {format_money(self.profit)}\nCash box: {format_money(total)} ({contents})"
