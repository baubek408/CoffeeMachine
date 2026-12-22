"""Drinks the machine can make. Prices are stored in cents to avoid float errors."""
from dataclasses import dataclass


@dataclass(frozen=True)
class MenuItem:
    name: str
    cost: int  # cents
    ingredients: dict[str, int]


class Menu:
    def __init__(self) -> None:
        self.items = [
            MenuItem("latte", 250, {"water": 200, "milk": 150, "coffee": 24}),
            MenuItem("espresso", 150, {"water": 50, "coffee": 18}),
            MenuItem("cappuccino", 300, {"water": 250, "milk": 50, "coffee": 24}),
        ]

    def names(self) -> list[str]:
        return [item.name for item in self.items]

    def find(self, name: str) -> MenuItem | None:
        """Return the drink with this name, or None if it is not on the menu."""
        wanted = name.strip().lower()
        return next((item for item in self.items if item.name == wanted), None)
