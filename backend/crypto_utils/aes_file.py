"""
Cifratura autenticata di file con AES-256-GCM e derivazione chiave PBKDF2-HMAC-SHA256.
Formato binario: salt (16 byte) || nonce (12 byte) || ciphertext || tag GCM (16 byte).
"""
import os
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

SALT_SIZE = 16
NONCE_SIZE = 12
TAG_SIZE = 16
MIN_ENCRYPTED_SIZE = SALT_SIZE + NONCE_SIZE + TAG_SIZE
PBKDF2_ITERATIONS = 600_000  # Raccomandazione OWASP per PBKDF2-HMAC-SHA256


def _derive_key(password: str, salt: bytes) -> bytes:
    if not password:
        raise ValueError("La password di cifratura non può essere vuota.")
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=PBKDF2_ITERATIONS,
    )
    return kdf.derive(password.encode("utf-8"))


def encrypt_bytes(data: bytes, password: str) -> bytes:
    salt = os.urandom(SALT_SIZE)
    key = _derive_key(password, salt)
    nonce = os.urandom(NONCE_SIZE)
    aesgcm = AESGCM(key)
    ciphertext_and_tag = aesgcm.encrypt(nonce, data, None)
    return salt + nonce + ciphertext_and_tag


def decrypt_bytes(data: bytes, password: str) -> bytes:
    if len(data) < MIN_ENCRYPTED_SIZE:
        raise ValueError("File cifrato corrotto o formato non valido.")
    salt = data[:SALT_SIZE]
    nonce = data[SALT_SIZE : SALT_SIZE + NONCE_SIZE]
    ciphertext_and_tag = data[SALT_SIZE + NONCE_SIZE :]
    key = _derive_key(password, salt)
    aesgcm = AESGCM(key)
    try:
        return aesgcm.decrypt(nonce, ciphertext_and_tag, None)
    except InvalidTag as exc:
        raise ValueError(
            "Decifratura fallita: password errata o file manomesso/corrotto (tag GCM non valido)."
        ) from exc
