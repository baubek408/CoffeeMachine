"""Service PIN. Only a salted hash of the PIN is saved, never the PIN itself."""
import hashlib
import hmac
import math
import secrets
import time
from collections.abc import Callable

ITERATIONS = 200_000  # makes each guess slow for someone who copies the state file


def is_valid_pin(pin: str) -> bool:
    return pin.isascii() and pin.isdigit() and 4 <= len(pin) <= 8


def _digest(pin: str, salt: bytes, iterations: int) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, iterations)


def hash_pin(pin: str) -> dict:
    salt = secrets.token_bytes(16)
    return {
        "salt": salt.hex(),
        "iterations": ITERATIONS,
        "hash": _digest(pin, salt, ITERATIONS).hex(),
    }


def check_pin(pin: str, stored: dict) -> bool:
    try:
        salt, expected = bytes.fromhex(stored["salt"]), bytes.fromhex(stored["hash"])
        iterations = int(stored["iterations"])
    except (KeyError, TypeError, ValueError):
        return False
    return hmac.compare_digest(_digest(pin, salt, iterations), expected)


class Lockout:
    """After MAX_ATTEMPTS wrong PINs in a row, refuse new attempts for LOCK_SECONDS."""

    MAX_ATTEMPTS = 3
    LOCK_SECONDS = 60

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self.clock = clock
        self.failures = 0
        self.locked_until = 0.0

    def seconds_left(self) -> int:
        return max(0, math.ceil(self.locked_until - self.clock()))

    def record(self, success: bool) -> None:
        if success:
            self.failures = 0
            return
        self.failures += 1
        if self.failures >= self.MAX_ATTEMPTS:
            self.failures = 0
            self.locked_until = self.clock() + self.LOCK_SECONDS
