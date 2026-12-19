"""
Modulo per il cifrario di Vigenère (sostituzione polialfabetica ASCII + cifre 0-9).
"""


def _validate_key(key: str) -> str:
    if not key:
        raise ValueError("La chiave non può essere vuota.")
    stripped = key.replace(" ", "")
    if not stripped or not all(("a" <= ch.lower() <= "z") or ch == " " for ch in key):
        raise ValueError("La chiave deve contenere solo lettere ASCII (A-Z) e spazi.")
    return key.lower()


def _char_to_shift(ch: str) -> int:
    code = ord(ch)
    if 97 <= code <= 122:
        return code - 97
    return 0


def _transform(text: str, key: str, decrypt_mode: bool = False) -> str:
    normalized_key = _validate_key(key)
    key_len = len(normalized_key)
    sign = -1 if decrypt_mode else 1

    out: list[str] = []
    ki = 0
    for ch in text:
        code = ord(ch)
        if 97 <= code <= 122:  # 'a'..'z' ASCII
            shift = _char_to_shift(normalized_key[ki % key_len])
            out.append(chr((code - 97 + sign * shift) % 26 + 97))
            ki += 1
        elif 65 <= code <= 90:  # 'A'..'Z' ASCII
            shift = _char_to_shift(normalized_key[ki % key_len])
            out.append(chr((code - 65 + sign * shift) % 26 + 65))
            ki += 1
        elif 48 <= code <= 57:  # '0'..'9' ASCII
            shift = _char_to_shift(normalized_key[ki % key_len]) % 10
            out.append(chr((code - 48 + sign * shift) % 10 + 48))
            ki += 1
        else:
            out.append(ch)
    return "".join(out)


def encrypt(text: str, key: str) -> str:
    """Cifra un testo con il cifrario di Vigenère."""
    return _transform(text, key, decrypt_mode=False)


def decrypt(text: str, key: str) -> str:
    """Decifra un testo con il cifrario di Vigenère."""
    return _transform(text, key, decrypt_mode=True)
