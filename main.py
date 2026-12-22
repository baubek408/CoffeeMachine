"""Console interface of the coffee machine."""
import getpass
import sys
from pathlib import Path

import storage
from coffee_maker import CoffeeMaker
from menu import Menu, MenuItem
from money_machine import (
    ACCEPTED,
    MoneyMachine,
    format_coins,
    format_denomination,
    format_money,
    parse_money,
)
from security import Lockout, check_pin, hash_pin, is_valid_pin

SERVICE_COMMANDS = ("report", "refill", "pin", "off")


class CoffeeMachine:
    """Everything the machine owns, loaded from and saved to the state file."""

    def __init__(self, state_path: Path) -> None:
        self.path = state_path
        state = storage.load(state_path)
        try:
            self.maker = CoffeeMaker(state.get("ingredients"))
            cash = state.get("cash")
            if cash is not None:
                cash = {int(value): int(count) for value, count in cash.items()}
            self.bank = MoneyMachine(int(state.get("profit", 0)), cash)
        except (AttributeError, TypeError, ValueError) as error:
            raise storage.StateError(storage.damaged(state_path, error)) from None
        self.pin: dict | None = state.get("pin")
        self.menu = Menu()
        self.lockout = Lockout()

    def save(self) -> None:
        storage.save(
            self.path,
            {
                "ingredients": self.maker.resources,
                "profit": self.bank.profit,
                "cash": {str(value): count for value, count in sorted(self.bank.cash.items())},
                "pin": self.pin,
            },
        )


def give_back(money: list[int], reason: str) -> None:
    if money:
        print(f"{reason} Returned {format_money(sum(money))}: {format_coins(money)}.")
    else:
        print(reason)


def collect_payment(cost: int, inserted: list[int]) -> bool:
    """Read coins and notes into inserted until cost is paid. False if the buyer cancels."""
    accepted = " ".join(format_denomination(value) for value in ACCEPTED)
    print(f"Insert coins or notes, e.g. '2 0.50'. Accepted: {accepted}. Type 'cancel' to stop.")
    while (paid := sum(inserted)) < cost:
        answer = input(f"  Paid {format_money(paid)} of {format_money(cost)}: ").strip()
        if answer.lower() == "cancel":
            return False
        try:
            inserted += parse_money(answer)
        except ValueError as error:
            print(f"  {error}")
    return True


def serve(name: str, machine: CoffeeMachine) -> None:
    drink: MenuItem | None = machine.menu.find(name)
    if drink is None:
        print(f"Sorry, '{name}' is not on the menu.")
        return

    missing = machine.maker.missing_ingredients(drink)
    if missing:
        print(f"Sorry, there is not enough {', '.join(missing)}. Please call the service staff.")
        return

    print(f"{drink.name.capitalize()} costs {format_money(drink.cost)}.")
    inserted: list[int] = []
    try:
        paid = collect_payment(drink.cost, inserted)
    except KeyboardInterrupt:  # Ctrl+C cancels the order, not the whole machine
        print()
        paid = False
    except EOFError:
        give_back(inserted, "Order cancelled.")
        raise
    if not paid:
        give_back(inserted, "Order cancelled.")
        return

    change = machine.bank.pay(drink.cost, inserted)
    if change is None:
        give_back(inserted, "Sorry, the machine has no coins for your change.")
        return

    machine.maker.make(drink)
    machine.save()
    if change:
        print(f"Your change: {format_money(sum(change))} ({format_coins(change)}).")
    print(f"Here is your {drink.name}. Enjoy!")


def set_pin(machine: CoffeeMachine) -> bool:
    for _ in range(3):
        pin = getpass.getpass("  New service PIN (4-8 digits, hidden): ")
        if not is_valid_pin(pin):
            print("  The PIN must be 4 to 8 digits.")
        elif getpass.getpass("  Repeat the PIN: ") != pin:
            print("  The PINs do not match.")
        else:
            machine.pin = hash_pin(pin)
            machine.save()
            print("  PIN saved.")
            return True
    print("  PIN not changed.")
    return False


def authorize(machine: CoffeeMachine) -> bool:
    """Ask for the service PIN. Too many wrong PINs lock the service commands for a while."""
    wait = machine.lockout.seconds_left()
    if wait:
        print(f"Too many wrong PINs. Try again in {wait} s.")
        return False
    correct = machine.pin is not None and check_pin(getpass.getpass("Service PIN: "), machine.pin)
    machine.lockout.record(correct)
    if not correct:
        wait = machine.lockout.seconds_left()
        print(f"Wrong PIN. Locked for {wait} s." if wait else "Wrong PIN.")
    return correct


def service(command: str, machine: CoffeeMachine) -> bool:
    """Run a service command. Return True if the machine should turn off."""
    if command == "report":
        print(machine.maker.report())
        print(machine.bank.report())
    elif command == "refill":
        machine.maker.refill()
        machine.bank.refill_coins()
        machine.save()
        print("Ingredients and change coins refilled.")
    elif command == "pin":
        set_pin(machine)
    return command == "off"


def main(state_path: Path = storage.DEFAULT_PATH) -> int:
    try:
        machine = CoffeeMachine(state_path)
    except storage.StateError as error:
        print(error)
        return 1

    try:
        if machine.pin is None:
            print("First start: choose a service PIN. It protects report, refill, pin and off.")
            if not set_pin(machine):
                print("The machine cannot start without a service PIN.")
                return 1
        print(f"Service commands (need the PIN): {', '.join(SERVICE_COMMANDS)}")
        while True:
            choice = input(f"\nWhat would you like? ({'/'.join(machine.menu.names())}): ")
            choice = choice.strip().lower()
            if choice in SERVICE_COMMANDS:
                if authorize(machine) and service(choice, machine):
                    break
            elif choice:
                serve(choice, machine)
    except (EOFError, KeyboardInterrupt):
        print()
    print("Goodbye!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
