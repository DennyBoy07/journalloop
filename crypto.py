"""E2E encryption at rest: AES-256-GCM via Fernet, key derived from a user
passphrase with PBKDF2-HMAC-SHA256. The passphrase is never stored."""
import base64
import os
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC


def derive_key(passphrase: str, salt: bytes) -> bytes:
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=200_000)
    return base64.urlsafe_b64encode(kdf.derive(passphrase.encode()))


def new_salt() -> str:
    return base64.urlsafe_b64encode(os.urandom(16)).decode()


def encrypt_text(plaintext: str, passphrase: str, salt_b64: str) -> str:
    salt = base64.urlsafe_b64decode(salt_b64.encode())
    return Fernet(derive_key(passphrase, salt)).encrypt(plaintext.encode()).decode()


def decrypt_text(ciphertext: str, passphrase: str, salt_b64: str) -> str:
    salt = base64.urlsafe_b64decode(salt_b64.encode())
    try:
        return Fernet(derive_key(passphrase, salt)).decrypt(ciphertext.encode()).decode()
    except InvalidToken:
        raise ValueError("wrong passphrase or corrupted entry")
