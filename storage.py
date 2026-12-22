"""Keeps the machine's state (ingredients, money, PIN hash) in a JSON file between runs."""
import json
import os
from pathlib import Path

DEFAULT_PATH = Path(__file__).with_name("machine_state.json")


class StateError(Exception):
    """The state file exists but cannot be used."""


def load(path: Path) -> dict:
    """Return the saved state, or an empty dict if nothing was saved yet."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise StateError(damaged(path, error)) from None
    if not isinstance(data, dict):
        raise StateError(damaged(path, "expected a JSON object"))
    return data


def save(path: Path, data: dict) -> None:
    """Write the whole state at once, so a crash never leaves a half-written file."""
    temporary = path.with_name(path.name + ".tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2)
        file.write("\n")
    os.replace(temporary, path)


def damaged(path: Path, reason: object) -> str:
    return f"The state file {path} is damaged ({reason}). Fix it, or delete it to start over."
