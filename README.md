# Coffee Machine

[![tests](https://github.com/baubek408/CoffeeMachine/actions/workflows/tests.yml/badge.svg)](https://github.com/baubek408/CoffeeMachine/actions/workflows/tests.yml)

A console coffee machine in Python: order a drink, pay in euros, get change in coins.
It started as my first OOP project; I later reworked it with a service PIN, saved state,
exact money handling and tests.

```text
What would you like? (latte/espresso/cappuccino): espresso
Espresso costs €1.50.
Insert coins or notes, e.g. '2 0.50'. Accepted: €10 €5 €2 €1 €0.50 €0.20 €0.10. Type 'cancel' to stop.
  Paid €0.00 of €1.50: 10
Your change: €8.50 (4 × €2, 1 × €0.50).
Here is your espresso. Enjoy!
```

## Run

Python 3.10 or newer, no dependencies.

```bash
python main.py
```

On the first start the machine asks you to choose a **service PIN** (4–8 digits).

| Who | What to type |
|---|---|
| Customer | `latte`, `espresso` or `cappuccino`, then the coins and notes, one or more per line. `cancel` or Ctrl+C while paying returns the money. |
| Service (asks for the PIN) | `report` shows ingredients, sales and the cash box; `refill` fills ingredients and change coins; `pin` changes the PIN; `off` turns the machine off. |

Three wrong PINs in a row lock the service commands for 60 seconds.

### Saved state

Ingredients, sales, the cash box and the PIN are saved in `machine_state.json` next to
`main.py` after every change, so they survive a restart. The file is readable only by your
user and is ignored by git.

- **Start over:** delete `machine_state.json`.
- **Forgot the PIN:** delete the `"pin"` entry from the file; the machine asks for a new
  PIN on the next start.

## Design

| File | Responsibility |
|---|---|
| `menu.py` | Drinks, prices and recipes |
| `coffee_maker.py` | Ingredient stock and brewing |
| `money_machine.py` | Euro coins and notes, payment, change, sales |
| `security.py` | Service PIN hashing and lockout |
| `storage.py` | Saving and loading the state file |
| `main.py` | Everything the user sees and types |

- Money is stored as whole cents, because sums like `0.1 + 0.2` are not exact in floats.
- Change is paid only with coins the machine actually has. If it cannot give exact change,
  it returns the customer's money instead of keeping it.
- The PIN is never saved: only a salted PBKDF2 hash. This keeps it from being read off the
  file, but anyone who can edit the file can still reset it.
- Only `main.py` reads input and prints, so the other modules are easy to test.

## Tests

```bash
pip install pytest
pytest
```
