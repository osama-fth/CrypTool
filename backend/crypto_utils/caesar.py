"""
Modulo per il cifrario di Cesare (traslazione alfabetica ASCII + cifre 0-9).
"""


def _transform(text: str, shift: int, decrypt_mode: bool = False) -> str:
    if not (1 <= shift <= 25):
        raise ValueError("Lo shift deve essere compreso tra 1 e 25.")

    delta = -shift if decrypt_mode else shift
    out: list[str] = []
    for ch in text:
        code = ord(ch)
        if 97 <= code <= 122:  # 'a'..'z' ASCII
            out.append(chr((code - 97 + delta) % 26 + 97))
        elif 65 <= code <= 90:  # 'A'..'Z' ASCII
            out.append(chr((code - 65 + delta) % 26 + 65))
        elif 48 <= code <= 57:  # '0'..'9' ASCII
            out.append(chr((code - 48 + delta) % 10 + 48))
        else:
            out.append(ch)
    return "".join(out)


def encrypt(text: str, shift: int) -> str:
    """Cifra un testo con il cifrario di Cesare."""
    return _transform(text, shift, decrypt_mode=False)


def decrypt(text: str, shift: int) -> str:
    """Decifra un testo con il cifrario di Cesare."""
    return _transform(text, shift, decrypt_mode=True)
