"""Tracks ingredients and brews drinks."""
from typing import ClassVar

from menu import MenuItem

UNITS = {"water": "ml", "milk": "ml", "coffee": "g"}


class CoffeeMaker:
    CAPACITY: ClassVar[dict[str, int]] = {"water": 300, "milk": 200, "coffee": 100}

    def __init__(self, resources: dict[str, int] | None = None) -> None:
        """Start full, or with the amounts saved from an earlier run."""
        self.resources = dict(self.CAPACITY if resources is None else resources)
        if set(self.resources) != set(self.CAPACITY) or not all(
            isinstance(amount, int) and amount >= 0 for amount in self.resources.values()
        ):
            raise ValueError(f"ingredients must be whole amounts of {', '.join(self.CAPACITY)}")

    def report(self) -> str:
        return "\n".join(
            f"{name.capitalize()}: {amount}{UNITS[name]}"
            for name, amount in self.resources.items()
        )

    def missing_ingredients(self, drink: MenuItem) -> list[str]:
        """Return the ingredients there is not enough of (empty list = can brew)."""
        return [
            name
            for name, amount in drink.ingredients.items()
            if amount > self.resources[name]
        ]

    def make(self, drink: MenuItem) -> None:
        """Deduct the ingredients of one drink."""
        missing = self.missing_ingredients(drink)
        if missing:
            raise ValueError(f"not enough {', '.join(missing)}")
        for name, amount in drink.ingredients.items():
            self.resources[name] -= amount

    def refill(self) -> None:
        self.resources = dict(self.CAPACITY)
