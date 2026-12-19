"""
Crittografia asimmetrica RSA con padding OAEP-SHA256.
"""
import base64
import binascii
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

ALLOWED_KEY_SIZES = {1024, 2048, 4096}
OAEP_SHA256_OVERHEAD = 2 * 32 + 2  # 66 byte


def generate(key_size: int) -> tuple[str, str]:
    if key_size not in ALLOWED_KEY_SIZES:
        raise ValueError("Dimensione chiave RSA non valida. Scegliere tra 1024, 2048 o 4096 bit.")

    private_key = rsa.generate_private_key(public_exponent=65537, key_size=key_size)
    public_key = private_key.public_key()

    priv_pem = private_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode("utf-8")

    pub_pem = public_key.public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")

    return priv_pem, pub_pem


def encrypt(pub_pem: str, message: str) -> str:
    cleaned_pem = pub_pem.replace("\\n", "\n").strip()
    if not cleaned_pem:
        raise ValueError("Chiave pubblica PEM mancante.")
    try:
        public_key = serialization.load_pem_public_key(cleaned_pem.encode("utf-8"))
    except ValueError as exc:
        raise ValueError("Chiave pubblica PEM non valida.") from exc

    if not isinstance(public_key, rsa.RSAPublicKey):
        raise ValueError("La chiave fornita non è una chiave pubblica RSA.")

    msg_bytes = message.encode("utf-8")
    max_plaintext_bytes = (public_key.key_size // 8) - OAEP_SHA256_OVERHEAD
    if len(msg_bytes) > max_plaintext_bytes:
        raise ValueError(
            f"Messaggio troppo lungo per RSA-{public_key.key_size} OAEP-SHA256 "
            f"(massimo {max_plaintext_bytes} byte; usa cifratura ibrida con AES-GCM per dati più lunghi)."
        )

    ciphertext = public_key.encrypt(
        msg_bytes,
        padding.OAEP(
            mgf=padding.MGF1(hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None,
        ),
    )
    return base64.b64encode(ciphertext).decode("ascii")


def decrypt(priv_pem: str, ciphertext_b64: str) -> str:
    cleaned_pem = priv_pem.replace("\\n", "\n").strip()
    if not cleaned_pem:
        raise ValueError("Chiave privata PEM mancante.")
    try:
        private_key = serialization.load_pem_private_key(cleaned_pem.encode("utf-8"), password=None)
    except (ValueError, TypeError) as exc:
        raise ValueError("Chiave privata PEM non valida.") from exc

    if not isinstance(private_key, rsa.RSAPrivateKey):
        raise ValueError("La chiave fornita non è una chiave privata RSA.")

    try:
        ciphertext = base64.b64decode(ciphertext_b64.strip().encode("ascii"), validate=True)
    except (binascii.Error, UnicodeEncodeError) as exc:
        raise ValueError("Ciphertext Base64 non valido.") from exc

    try:
        plaintext = private_key.decrypt(
            ciphertext,
            padding.OAEP(
                mgf=padding.MGF1(hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None,
            ),
        )
    except ValueError as exc:
        raise ValueError("Decifratura RSA fallita: chiave errata o ciphertext corrotto.") from exc

    try:
        return plaintext.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("Il testo decifrato non è UTF-8 valido.") from exc
