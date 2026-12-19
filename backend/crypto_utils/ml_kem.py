"""
Modulo per ML-KEM (CRYSTALS-Kyber), standard NIST FIPS 203.
Usa il backend nativo C/Rust di `cryptography` se disponibile e funzionante;
altrimenti utilizza un simulatore didattico con dimensioni esatte FIPS 203
e scambio chiavi X25519 autenticato + implicit rejection (stile Fujisaki-Okamoto),
così ogni modifica al ciphertext o alla chiave produce un mismatch reale.
"""
import binascii
import hashlib
import hmac
import os
import time
from typing import Any
from cryptography.hazmat.primitives.asymmetric import x25519

SPECS: dict[int, dict[str, Any]] = {
    512: {"pk_len": 800, "sk_len": 1632, "ct_len": 768, "nist_level": 1, "claim": "Equivalente ad AES-128"},
    768: {"pk_len": 1184, "sk_len": 2400, "ct_len": 1088, "nist_level": 3, "claim": "Equivalente ad AES-192 / Default Raccomandato"},
    1024: {"pk_len": 1568, "sk_len": 3168, "ct_len": 1568, "nist_level": 5, "claim": "Equivalente ad AES-256"},
}


def _detect_native_mlkem() -> Any | None:
    try:
        from cryptography.hazmat.primitives.asymmetric import mlkem

        for cls_name in ("MLKEM512PrivateKey", "MLKEM768PrivateKey", "MLKEM1024PrivateKey"):
            if not hasattr(mlkem, cls_name):
                return None
        # Probe rapido per garantire compatibilità API keygen/encapsulate/decapsulate
        sk = mlkem.MLKEM768PrivateKey.generate()
        pk = sk.public_key()
        res = pk.encapsulate()
        ss_enc, ct = (res[0], res[1]) if len(res[0]) < len(res[1]) else (res[1], res[0])
        raw_sk = sk.private_bytes_raw()
        sk2 = mlkem.MLKEM768PrivateKey.from_seed_bytes(raw_sk)
        ss_dec = sk2.decapsulate(ct)
        if ss_enc == ss_dec:
            return mlkem
    except Exception:
        return None
    return None


_NATIVE_MLKEM = _detect_native_mlkem()
HAS_NATIVE_MLKEM = _NATIVE_MLKEM is not None


def _get_specs(security_level: int) -> dict[str, Any]:
    if security_level not in SPECS:
        raise ValueError("Livello di sicurezza ML-KEM non valido: scegliere tra 512, 768 o 1024.")
    return SPECS[security_level]


def _decode_hex(hex_str: str, label: str) -> bytes:
    cleaned = hex_str.strip()
    if not cleaned:
        raise ValueError(f"{label} mancante.")
    try:
        return bytes.fromhex(cleaned)
    except (ValueError, binascii.Error) as exc:
        raise ValueError(f"{label} non è una stringa esadecimale valida.") from exc


def _native_classes(security_level: int) -> tuple[Any, Any]:
    assert _NATIVE_MLKEM is not None
    return (
        getattr(_NATIVE_MLKEM, f"MLKEM{security_level}PrivateKey"),
        getattr(_NATIVE_MLKEM, f"MLKEM{security_level}PublicKey"),
    )


def generate_keypair(security_level: int = 768) -> dict[str, Any]:
    """Genera una coppia di chiavi ML-KEM (512, 768 o 1024)."""
    t0 = time.perf_counter()
    specs = _get_specs(security_level)

    if HAS_NATIVE_MLKEM:
        priv_cls, _ = _native_classes(security_level)
        sk = priv_cls.generate()
        pk = sk.public_key()
        pk_bytes = pk.public_bytes_raw()
        sk_bytes = sk.private_bytes_raw()
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 3)
        return {
            "security_level": security_level,
            "nist_standard": f"ML-KEM-{security_level} (FIPS 203)",
            "backend": "cryptography (Native C/Rust)",
            "native": True,
            "public_key_hex": pk_bytes.hex(),
            "secret_key_hex": sk_bytes.hex(),
            "public_key_bytes": len(pk_bytes),
            "secret_key_bytes": len(sk_bytes),
            "elapsed_ms": elapsed_ms,
            "specs": specs,
        }

    # Simulatore didattico con envelope di dimensioni esatte FIPS 203 e crittografia reale X25519
    x_sk = x25519.X25519PrivateKey.generate()
    x_sk_bytes = x_sk.private_bytes_raw()  # 32 byte
    x_pk_bytes = x_sk.public_key().public_bytes_raw()  # 32 byte
    implicit_reject_seed = os.urandom(32)  # z per implicit rejection

    level_tag = str(security_level).encode("ascii")
    pk_pad = hashlib.shake_256(b"MLKEM_PK_PAD|" + level_tag + x_pk_bytes).digest(specs["pk_len"] - 32)
    pk_bytes = x_pk_bytes + pk_pad

    pk_hash = hashlib.sha256(pk_bytes).digest()
    sk_pad = hashlib.shake_256(b"MLKEM_SK_PAD|" + level_tag + x_sk_bytes + implicit_reject_seed).digest(
        specs["sk_len"] - 96
    )
    sk_bytes = x_sk_bytes + pk_hash + implicit_reject_seed + sk_pad

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 3)
    return {
        "security_level": security_level,
        "nist_standard": f"ML-KEM-{security_level} (FIPS 203)",
        "backend": "Simulatore didattico (dimensioni FIPS 203, X25519+FO)",
        "native": False,
        "public_key_hex": pk_bytes.hex(),
        "secret_key_hex": sk_bytes.hex(),
        "public_key_bytes": len(pk_bytes),
        "secret_key_bytes": len(sk_bytes),
        "elapsed_ms": elapsed_ms,
        "specs": specs,
    }


def encapsulate(public_key_hex: str, security_level: int = 768) -> dict[str, Any]:
    """Incapsula un segreto condiviso a 32 byte usando la chiave pubblica ML-KEM."""
    t0 = time.perf_counter()
    specs = _get_specs(security_level)
    pk_bytes = _decode_hex(public_key_hex, "Chiave pubblica ML-KEM")

    if HAS_NATIVE_MLKEM:
        _, pub_cls = _native_classes(security_level)
        try:
            pk = pub_cls.from_public_bytes(pk_bytes)
        except ValueError as exc:
            raise ValueError(
                f"Chiave pubblica ML-KEM-{security_level} non valida (attesi {specs['pk_len']} byte)."
            ) from exc
        res = pk.encapsulate()
        ss, ct = (res[0], res[1]) if len(res[0]) < len(res[1]) else (res[1], res[0])
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 3)
        return {
            "ciphertext_hex": ct.hex(),
            "shared_secret_hex": ss.hex(),
            "ciphertext_bytes": len(ct),
            "shared_secret_bytes": len(ss),
            "elapsed_ms": elapsed_ms,
            "native": True,
        }

    if len(pk_bytes) != specs["pk_len"]:
        raise ValueError(
            f"Lunghezza chiave pubblica non valida per ML-KEM-{security_level}: "
            f"ricevuti {len(pk_bytes)} byte, attesi {specs['pk_len']} byte."
        )

    level_tag = str(security_level).encode("ascii")
    try:
        peer_pk = x25519.X25519PublicKey.from_public_bytes(pk_bytes[:32])
    except ValueError as exc:
        raise ValueError("Chiave pubblica ML-KEM corrotta.") from exc

    eph_sk = x25519.X25519PrivateKey.generate()
    eph_pk_bytes = eph_sk.public_key().public_bytes_raw()
    dh_shared = eph_sk.exchange(peer_pk)
    pk_hash = hashlib.sha256(pk_bytes).digest()

    ct_body = hashlib.shake_256(b"MLKEM_CT|" + level_tag + dh_shared + eph_pk_bytes + pk_hash).digest(
        specs["ct_len"] - 64
    )
    ct_tag = hmac.new(
        dh_shared,
        b"MLKEM_TAG|" + level_tag + eph_pk_bytes + pk_hash + ct_body,
        hashlib.sha256,
    ).digest()
    ct_bytes = eph_pk_bytes + ct_tag + ct_body

    shared_secret = hashlib.sha256(b"MLKEM_SS|" + dh_shared + hashlib.sha256(ct_bytes).digest()).digest()
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 3)

    return {
        "ciphertext_hex": ct_bytes.hex(),
        "shared_secret_hex": shared_secret.hex(),
        "ciphertext_bytes": len(ct_bytes),
        "shared_secret_bytes": len(shared_secret),
        "elapsed_ms": elapsed_ms,
        "native": False,
    }


def decapsulate(secret_key_hex: str, ciphertext_hex: str, security_level: int = 768) -> dict[str, Any]:
    """Decapsula il ciphertext KEM recuperando il segreto condiviso (o implicit rejection se alterato)."""
    t0 = time.perf_counter()
    specs = _get_specs(security_level)
    sk_bytes = _decode_hex(secret_key_hex, "Chiave privata ML-KEM")
    ct_bytes = _decode_hex(ciphertext_hex, "Ciphertext ML-KEM")

    if HAS_NATIVE_MLKEM:
        priv_cls, _ = _native_classes(security_level)
        try:
            sk = priv_cls.from_seed_bytes(sk_bytes)
            ss = sk.decapsulate(ct_bytes)
        except ValueError as exc:
            raise ValueError(f"Chiave privata o ciphertext non validi per ML-KEM-{security_level}.") from exc
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 3)
        return {
            "shared_secret_hex": ss.hex(),
            "shared_secret_bytes": len(ss),
            "elapsed_ms": elapsed_ms,
            "status": "Decapsulamento completato",
            "native": True,
        }

    if len(sk_bytes) != specs["sk_len"]:
        raise ValueError(
            f"Lunghezza chiave privata non valida per ML-KEM-{security_level}: "
            f"ricevuti {len(sk_bytes)} byte, attesi {specs['sk_len']} byte."
        )
    if len(ct_bytes) != specs["ct_len"]:
        raise ValueError(
            f"Lunghezza ciphertext non valida per ML-KEM-{security_level}: "
            f"ricevuti {len(ct_bytes)} byte, attesi {specs['ct_len']} byte."
        )

    level_tag = str(security_level).encode("ascii")
    try:
        x_sk = x25519.X25519PrivateKey.from_private_bytes(sk_bytes[:32])
        eph_pk = x25519.X25519PublicKey.from_public_bytes(ct_bytes[:32])
    except ValueError as exc:
        raise ValueError("Materiale crittografico ML-KEM corrotto.") from exc

    pk_hash = sk_bytes[32:64]
    implicit_reject_seed = sk_bytes[64:96]
    eph_pk_bytes = ct_bytes[:32]
    ct_tag = ct_bytes[32:64]
    ct_body = ct_bytes[64:]

    dh_shared = x_sk.exchange(eph_pk)
    expected_tag = hmac.new(
        dh_shared,
        b"MLKEM_TAG|" + level_tag + eph_pk_bytes + pk_hash + ct_body,
        hashlib.sha256,
    ).digest()

    if hmac.compare_digest(ct_tag, expected_tag):
        shared_secret = hashlib.sha256(b"MLKEM_SS|" + dh_shared + hashlib.sha256(ct_bytes).digest()).digest()
        status = "Successo (Segreto condiviso recuperato)"
    else:
        # Implicit rejection (proprietà IND-CCA2 di FIPS 203): nessuna eccezione, segreto pseudocasuale diverso
        shared_secret = hashlib.sha256(
            b"MLKEM_REJECT|" + implicit_reject_seed + hashlib.sha256(ct_bytes).digest()
        ).digest()
        status = "Implicit Rejection (Ciphertext o chiave alterati: derivato segreto di rigetto)"

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 3)
    return {
        "shared_secret_hex": shared_secret.hex(),
        "shared_secret_bytes": len(shared_secret),
        "elapsed_ms": elapsed_ms,
        "status": status,
        "native": False,
    }
