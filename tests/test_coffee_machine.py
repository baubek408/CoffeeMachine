import builtins
import getpass
import os
from collections import Counter

import pytest

import main
import security
import storage
from coffee_maker import CoffeeMaker
from menu import Menu
from money_machine import MoneyMachine, format_coins, format_money, make_change, parse_money
from security import Lockout, check_pin, hash_pin, is_valid_pin

PIN = "2468"


@pytest.fixture(autouse=True)
def fast_pin_hashing(monkeypatch):
    """The real hash is slow on purpose; tests do not need that."""
    monkeypatch.setattr(security, "ITERATIONS", 1000)


def scripted(answers):
    """Stand-in for input(): returns the answers in order, raises exceptions given as answers."""
    script = iter(answers)

    def answer(prompt=""):
        value = next(script, EOFError())
        if isinstance(value, BaseException):
            raise value
        return value

    return answer


def run(monkeypatch, capsys, path, *answers, pins=()):
    """Run the whole program with scripted typing and hidden PIN input; return its output."""
    monkeypatch.setattr(builtins, "input", scripted(answers))
    monkeypatch.setattr(getpass, "getpass", scripted(pins))
    main.main(path)
    return capsys.readouterr().out


@pytest.fixture
def state(tmp_path):
    """A state file for a machine that already has the PIN set."""
    path = tmp_path / "state.json"
    storage.save(path, {"pin": hash_pin(PIN)})
    return path


# --- Menu and ingredients ---------------------------------------------------------------


def test_menu_lookup_ignores_case_and_spaces():
    assert Menu().find(" Latte ").name == "latte"
    assert Menu().find("tea") is None


def test_brewing_uses_ingredients_until_they_run_out():
    maker, latte = CoffeeMaker(), Menu().find("latte")
    maker.make(latte)
    assert maker.resources == {"water": 100, "milk": 50, "coffee": 76}
    assert maker.missing_ingredients(latte) == ["water", "milk"]
    with pytest.raises(ValueError):
        maker.make(latte)
    maker.refill()
    assert maker.missing_ingredients(latte) == []


# --- Money ------------------------------------------------------------------------------


def test_money_input_is_read_as_coins_and_notes():
    assert parse_money("2 0.50 10 €1 20c 0.1") == [200, 50, 1000, 100, 20, 10]
    assert parse_money("  ") == []
    for wrong in ("3", "0.05", "abc", "-2", "2.555", "0,50"):
        with pytest.raises(ValueError):
            parse_money(wrong)


def test_money_is_shown_in_euros():
    assert format_money(1005) == "€10.05"
    assert format_coins([200, 50, 200, 1000]) == "1 × €10, 2 × €2, 1 × €0.50"


def test_change_uses_fewest_coins_the_machine_has():
    plenty = Counter({200: 9, 100: 9, 50: 9, 20: 9, 10: 9})
    assert make_change(850, plenty) == [200, 200, 200, 200, 50]
    assert make_change(0, plenty) == []
    # Largest-coin-first would take 50c and get stuck; three 20c coins work.
    assert sorted(make_change(60, Counter({50: 1, 20: 3}))) == [20, 20, 20]
    assert make_change(30, Counter({50: 5})) is None


def test_payment_gives_change_and_keeps_the_money():
    bank = MoneyMachine(cash={})
    assert bank.pay(150, [200]) is None  # no coins for 50c change: nothing is kept
    assert bank.profit == 0 and bank.cash == Counter()
    assert bank.pay(150, [100, 50]) == []
    assert bank.pay(150, [200]) == [50]  # change comes from the earlier customer's coin
    assert bank.profit == 300
    assert bank.cash == Counter({100: 1, 200: 1})
    with pytest.raises(ValueError):
        bank.pay(150, [100])


# --- PIN --------------------------------------------------------------------------------


def test_pin_is_stored_only_as_a_hash():
    stored = hash_pin(PIN)
    assert PIN not in str(stored)
    assert check_pin(PIN, stored)
    assert not check_pin("0000", stored)
    assert not check_pin(PIN, {"hash": "broken"})
    assert hash_pin(PIN)["hash"] != stored["hash"]  # a new salt every time
    assert is_valid_pin("1234") and not is_valid_pin("123") and not is_valid_pin("12ab")


def test_wrong_pins_lock_service_for_a_minute():
    now = [100.0]
    lockout = Lockout(clock=lambda: now[0])
    lockout.record(False)
    lockout.record(False)
    assert lockout.seconds_left() == 0
    lockout.record(False)
    assert lockout.seconds_left() == 60
    now[0] += 60
    assert lockout.seconds_left() == 0


# --- State file -------------------------------------------------------------------------


def test_state_file_is_private_and_survives_restart(tmp_path):
    path = tmp_path / "state.json"
    storage.save(path, {"profit": 150})
    assert storage.load(path) == {"profit": 150}
    assert os.stat(path).st_mode & 0o777 == 0o600
    assert storage.load(tmp_path / "missing.json") == {}


def test_damaged_state_file_is_reported_not_overwritten(monkeypatch, capsys, tmp_path):
    path = tmp_path / "state.json"
    path.write_text("{ not json")
    assert "is damaged" in run(monkeypatch, capsys, path)
    assert path.read_text() == "{ not json"


# --- The whole program ------------------------------------------------------------------


def test_first_start_asks_for_a_pin(monkeypatch, capsys, tmp_path):
    path = tmp_path / "state.json"
    out = run(monkeypatch, capsys, path, "off", pins=["12", "1357", "1357", "1357"])
    assert "must be 4 to 8 digits" in out
    assert "PIN saved" in out and "Goodbye" in out
    assert check_pin("1357", storage.load(path)["pin"])


def test_order_with_change_is_saved_for_next_run(monkeypatch, capsys, state):
    out = run(monkeypatch, capsys, state, "espresso", "1", "abc", "2", "off", pins=[PIN])
    assert "'abc' is not a coin or note" in out
    assert "Your change: €1.50 (1 × €1, 1 × €0.50)" in out
    assert "Here is your espresso" in out

    out = run(monkeypatch, capsys, state, "report", "off", pins=[PIN, PIN])
    assert "Water: 250ml" in out
    assert "Sales: €1.50" in out


def test_service_commands_need_the_pin(monkeypatch, capsys, state):
    out = run(
        monkeypatch, capsys, state,
        "report", "off", "off", "refill", "latte", "cancel",
        pins=["1111", "2222", "3333"],
    )
    assert out.count("Wrong PIN") == 3
    assert "Locked for 60 s" in out
    assert "Try again in" in out
    assert "Sales:" not in out
    assert "Latte costs" in out  # customers can still order while service is locked


def test_cancel_returns_the_money(monkeypatch, capsys, state):
    out = run(monkeypatch, capsys, state, "latte", "2", "cancel", "report", "off", pins=[PIN, PIN])
    assert "Order cancelled. Returned €2.00: 1 × €2." in out
    assert "Sales: €0.00" in out


def test_ctrl_c_while_paying_cancels_only_the_order(monkeypatch, capsys, state):
    out = run(monkeypatch, capsys, state, "latte", "0.50", KeyboardInterrupt(), "off", pins=[PIN])
    assert "Order cancelled. Returned €0.50" in out
    assert "Goodbye" in out


def test_no_coins_for_change_returns_the_money(monkeypatch, capsys, state):
    storage.save(state, {**storage.load(state), "cash": {}})
    out = run(monkeypatch, capsys, state, "espresso", "2", "off", pins=[PIN])
    assert "no coins for your change. Returned €2.00" in out
    assert "Here is your" not in out


def test_unknown_drink_and_empty_machine(monkeypatch, capsys, state):
    out = run(monkeypatch, capsys, state, "tea", "latte", "2", "0.50", "latte", "off", pins=[PIN])
    assert "'tea' is not on the menu" in out
    assert "not enough water, milk" in out
