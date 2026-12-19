"""
Funzioni di hash (MD5, SHA-1, SHA-256) e password hashing adattivo (Bcrypt).
"""
import hashlib
import bcrypt

SUPPORTED_HASH_ALGORITHMS = {"md5", "sha1", "sha256"}
MIN_BCRYPT_ROUNDS = 4
MAX_BCRYPT_ROUNDS = 15  # Limite di sicurezza anti-DoS per ambiente web interattivo
MAX_BCRYPT_PASSWORD_BYTES = 72


def hash(text: str, algorithm: str = "sha256") -> str:
    """
    Calcola il digest esadecimale di un testo.
    Solleva ValueError se l'algoritmo non è supportato.
    """
    algo = algorithm.strip().lower()
    if algo not in SUPPORTED_HASH_ALGORITHMS:
        raise ValueError(f"Algoritmo non supportato: {algorithm}. Usa md5, sha1 o sha256.")

    return hashlib.new(algo, text.encode("utf-8")).hexdigest()


def _validate_bcrypt_password(password: str) -> bytes:
    if not password:
        raise ValueError("La password non può essere vuota.")
    pw_bytes = password.encode("utf-8")
    if len(pw_bytes) > MAX_BCRYPT_PASSWORD_BYTES:
        raise ValueError(
            f"Bcrypt supporta password fino a {MAX_BCRYPT_PASSWORD_BYTES} byte (limite strutturale di Blowfish)."
        )
    return pw_bytes


def bcrypt_hash(password: str, rounds: int = 12) -> str:
    """
    Genera un hash bcrypt con cost factor validato.
    """
    if not (MIN_BCRYPT_ROUNDS <= rounds <= MAX_BCRYPT_ROUNDS):
        raise ValueError(
            f"Il parametro rounds deve essere compreso tra {MIN_BCRYPT_ROUNDS} e {MAX_BCRYPT_ROUNDS}."
        )

    pw_bytes = _validate_bcrypt_password(password)
    salt = bcrypt.gensalt(rounds=rounds)
    return bcrypt.hashpw(pw_bytes, salt).decode("utf-8")


def bcrypt_verify(password: str, hashed_password: str) -> bool:
    """
    Verifica una password contro un hash bcrypt.
    Solleva ValueError se l'hash o la password non rispettano i vincoli di formato.
    """
    if not hashed_password or not isinstance(hashed_password, str):
        raise ValueError("Hash bcrypt non valido.")
    cleaned_hash = hashed_password.strip()
    if not cleaned_hash.startswith(("$2a$", "$2b$", "$2y$")) or len(cleaned_hash) != 60:
        raise ValueError(
            "Formato hash bcrypt non valido (deve avere 60 caratteri e iniziare con $2a$, $2b$ o $2y$)."
        )

    pw_bytes = _validate_bcrypt_password(password)
    try:
        return bcrypt.checkpw(pw_bytes, cleaned_hash.encode("utf-8"))
    except ValueError as exc:
        raise ValueError("Hash bcrypt malformato o corrotto.") from exc
