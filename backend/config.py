import hashlib
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://vastu@127.0.0.1:55432/vastuvidya")


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    derived = hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1).hex()
    return f"{salt.hex()}:{derived}"


def verify_password(password: str, stored: str) -> bool:
    import hmac
    return hmac.compare_digest(hash_password(password, bytes.fromhex(stored.split(":")[0])), stored)

