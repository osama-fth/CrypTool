import asyncio
import io
import logging
import os
import re
import time
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from crypto_utils import aes_file, bb84, caesar, grover, hashutils, ml_dsa, ml_kem, rsa, shor, vigenere

logger = logging.getLogger("cryptool")

MAX_TEXT_LEN = 100_000
MAX_DICT_WORDS = 10_000
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
READ_CHUNK_SIZE = 64 * 1024  # 64 KB
SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")

app = FastAPI(
    title="CrypTool API - Laboratorio di Crittografia Classica, Moderna, Quantistica e Post-Quantistica",
    description="API interattiva per l'esplorazione e l'analisi di cifrari storici, moderni e standard post-quantistici NIST FIPS 203/204.",
    version="2.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8080", "http://127.0.0.1:8080", "http://localhost:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


def _check_text_limit(value: str, field_name: str = "Input", max_len: int = MAX_TEXT_LEN) -> None:
    if len(value) > max_len:
        raise HTTPException(
            status_code=400,
            detail=f"{field_name} supera la lunghezza massima consentita ({max_len} caratteri).",
        )


def _parse_dictionary(dictionary: str) -> list[str]:
    _check_text_limit(dictionary, "Dizionario", max_len=500_000)
    words = list(dict.fromkeys(line.strip() for line in dictionary.splitlines() if line.strip()))
    if not words:
        raise ValueError("Dizionario vuoto.")
    if len(words) > MAX_DICT_WORDS:
        raise ValueError(f"Dizionario troppo grande (massimo {MAX_DICT_WORDS} parole uniche).")
    return words


def _safe_filename(raw_name: str | None, fallback: str = "file") -> str:
    base = os.path.basename((raw_name or "").replace("\\", "/")).strip()
    cleaned = SAFE_FILENAME_RE.sub("_", base).strip("._")
    if not cleaned:
        return fallback
    return cleaned[:120]


async def _read_upload_limited(upload: UploadFile, max_bytes: int = MAX_FILE_SIZE) -> bytes:
    chunks: list[bytes] = []
    total = 0
    try:
        while True:
            chunk = await upload.read(READ_CHUNK_SIZE)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise HTTPException(
                    status_code=413,
                    detail=f"Dimensione massima file superata (limite: {max_bytes // (1024 * 1024)} MB).",
                )
            chunks.append(chunk)
    finally:
        await upload.close()
    return b"".join(chunks)


# --- Healthcheck ---

@app.get("/api/health", tags=["Sistema"])
def health_check():
    return {
        "status": "ok",
        "version": app.version,
        "pqc_native": {
            "ml_kem": ml_kem.HAS_NATIVE_MLKEM,
            "ml_dsa": ml_dsa.HAS_NATIVE_MLDSA,
        },
        "qiskit": shor.HAS_QISKIT,
    }


# --- 1. Algoritmi Classici ---

@app.post("/api/caesar", tags=["Classici"])
def caesar_api(text: str = Form(...), shift: int = Form(...), decode: bool = Form(False)):
    _check_text_limit(text, "Testo")
    try:
        result = caesar.decrypt(text, shift) if decode else caesar.encrypt(text, shift)
        return {"result": result}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Errore in /api/caesar")
        raise HTTPException(status_code=500, detail="Errore interno durante l'elaborazione Cesare.") from exc


@app.post("/api/caesar/bruteforce", tags=["Classici"])
def caesar_bruteforce(ciphertext: str = Form(...)):
    _check_text_limit(ciphertext, "Testo cifrato", max_len=10_000)
    try:
        start = time.perf_counter()
        results = [{"shift": s, "plaintext": caesar.decrypt(ciphertext, s)} for s in range(1, 26)]
        elapsed = time.perf_counter() - start
        return {
            "total_seconds": round(elapsed, 6),
            "total_ms": round(elapsed * 1000, 3),
            "results": results,
        }
    except Exception as exc:
        logger.exception("Errore in /api/caesar/bruteforce")
        raise HTTPException(status_code=500, detail="Errore interno durante il brute force.") from exc


@app.post("/api/vigenere", tags=["Classici"])
def vigenere_api(text: str = Form(...), key: str = Form(...), decode: bool = Form(False)):
    _check_text_limit(text, "Testo")
    _check_text_limit(key, "Chiave", max_len=1_000)
    try:
        result = vigenere.decrypt(text, key) if decode else vigenere.encrypt(text, key)
        return {"result": result}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Errore in /api/vigenere")
        raise HTTPException(status_code=500, detail="Errore interno durante l'elaborazione Vigenère.") from exc


@app.post("/api/vigenere/dictionaryattack", tags=["Classici"])
def vigenere_dictionary_attack(text: str = Form(...), dictionary: str = Form(...)):
    _check_text_limit(text, "Testo cifrato", max_len=10_000)
    try:
        start = time.perf_counter()
        words = _parse_dictionary(dictionary)
        results = []
        for key in words:
            try:
                decrypted = vigenere.decrypt(text, key)
                results.append({"key": key, "plaintext": decrypted})
            except ValueError:
                continue
        elapsed = time.perf_counter() - start
        return {
            "total_seconds": round(elapsed, 6),
            "total_ms": round(elapsed * 1000, 3),
            "results": results,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Errore in /api/vigenere/dictionaryattack")
        raise HTTPException(status_code=500, detail="Errore interno durante l'attacco a dizionario.") from exc


# --- 2. Funzioni di Hash e Cifrari Moderni ---

@app.post("/api/hash", tags=["Hash"])
def hash_api(text: str = Form(...), algorithm: str = Form("sha256")):
    _check_text_limit(text, "Testo")
    try:
        result = hashutils.hash(text, algorithm)
        return {"result": result}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Errore in /api/hash")
        raise HTTPException(status_code=500, detail="Errore interno durante il calcolo dell'hash.") from exc


@app.post("/api/hash/dictionaryattack", tags=["Hash"])
def hash_dictionary_attack(
    hash: str = Form(...),
    algorithm: str = Form("sha256"),
    dictionary: str = Form(...),
):
    target_hash = hash.strip().lower()
    _check_text_limit(target_hash, "Hash", max_len=256)
    try:
        start = time.perf_counter()
        words = _parse_dictionary(dictionary)
        results = []
        for candidate in words:
            if hashutils.hash(candidate, algorithm) == target_hash:
                results.append({"text": candidate, "hash": target_hash})
                break
        elapsed = time.perf_counter() - start
        return {
            "total_seconds": round(elapsed, 6),
            "total_ms": round(elapsed * 1000, 3),
            "results": results,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Errore in /api/hash/dictionaryattack")
        raise HTTPException(status_code=500, detail="Errore interno durante il lookup dell'hash.") from exc


@app.post("/api/hash/bcrypt", tags=["Hash"])
def bcrypt_multi(
    password: str = Form(...),
    rounds1: int = Form(10),
    rounds2: int = Form(12),
    rounds3: int = Form(14),
):
    try:
        results = []
        for rounds in (rounds1, rounds2, rounds3):
            t0 = time.perf_counter()
            h = hashutils.bcrypt_hash(password, rounds)
            elapsed = time.perf_counter() - t0
            results.append(
                {
                    "rounds": rounds,
                    "hash": h,
                    "time_seconds": round(elapsed, 4),
                    "time_ms": round(elapsed * 1000, 2),
                }
            )
        return {"bcrypt": results}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Errore in /api/hash/bcrypt")
        raise HTTPException(status_code=500, detail="Errore interno durante il benchmark Bcrypt.") from exc


@app.post("/api/hash/bcrypt-verify", tags=["Hash"])
def bcrypt_verify_endpoint(password: str = Form(...), hashedPassword: str = Form(...)):
    try:
        ok = hashutils.bcrypt_verify(password, hashedPassword)
        return {"verified": ok}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Errore in /api/hash/bcrypt-verify")
        raise HTTPException(status_code=500, detail="Errore interno durante la verifica Bcrypt.") from exc


@app.post("/api/aes/encrypt-file", tags=["Moderni"])
async def encrypt_file(file: UploadFile = File(...), password: str = Form(...)):
    content = await _read_upload_limited(file)
    safe_name = _safe_filename(file.filename, fallback="document")
    try:
        encrypted_bytes = await asyncio.to_thread(aes_file.encrypt_bytes, content, password)
        return StreamingResponse(
            io.BytesIO(encrypted_bytes),
            media_type="application/octet-stream",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}.enc"'},
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Errore in /api/aes/encrypt-file")
        raise HTTPException(status_code=500, detail="Errore interno durante la cifratura del file.") from exc


@app.post("/api/aes/decrypt-file", tags=["Moderni"])
async def decrypt_file(file: UploadFile = File(...), password: str = Form(...)):
    content = await _read_upload_limited(file)
    safe_name = _safe_filename(file.filename, fallback="document.enc")
    if safe_name.endswith(".enc") and len(safe_name) > 4:
        original_name = safe_name.removesuffix(".enc")
    else:
        original_name = f"decrypted_{safe_name}"

    try:
        decrypted_bytes = await asyncio.to_thread(aes_file.decrypt_bytes, content, password)
        return StreamingResponse(
            io.BytesIO(decrypted_bytes),
            media_type="application/octet-stream",
            headers={"Content-Disposition": f'attachment; filename="{original_name}"'},
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Errore in /api/aes/decrypt-file")
        raise HTTPException(status_code=500, detail="Errore interno durante la decifratura del file.") from exc


@app.post("/api/rsa/generate", tags=["Moderni"])
def generate_keys(key_size: int = Form(2048)):
    try:
        private_key, public_key = rsa.generate(key_size)
        return {"private_key": private_key, "public_key": public_key, "key_size": key_size}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Errore in /api/rsa/generate")
        raise HTTPException(status_code=500, detail="Errore interno durante la generazione delle chiavi RSA.") from exc


@app.post("/api/rsa/encrypt", tags=["Moderni"])
def encrypt_text(public_key: str = Form(...), message: str = Form(...)):
    _check_text_limit(public_key, "Chiave pubblica", max_len=16_384)
    _check_text_limit(message, "Messaggio", max_len=2_048)
    try:
        ciphertext = rsa.encrypt(public_key, message)
        return {"ciphertext": ciphertext}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Errore in /api/rsa/encrypt")
        raise HTTPException(status_code=500, detail="Errore interno durante la cifratura RSA.") from exc


@app.post("/api/rsa/decrypt", tags=["Moderni"])
def decrypt_text(private_key: str = Form(...), ciphertext: str = Form(...)):
    _check_text_limit(private_key, "Chiave privata", max_len=16_384)
    _check_text_limit(ciphertext, "Ciphertext", max_len=8_192)
    try:
        plaintext = rsa.decrypt(private_key, ciphertext)
        return {"plaintext": plaintext}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Errore in /api/rsa/decrypt")
        raise HTTPException(status_code=500, detail="Errore interno durante la decifratura RSA.") from exc


# --- 3. Crittografia Quantistica e Attacchi ---

@app.post("/api/quantum/bb84", tags=["Quantistica"])
def bb84_endpoint(num_bits: int = Form(32), eve_present: bool = Form(False)):
    try:
        return bb84.simulate_bb84(num_bits, eve_present)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Errore in /api/quantum/bb84")
        raise HTTPException(status_code=500, detail="Errore interno durante la simulazione BB84.") from exc


@app.post("/api/quantum/shor", tags=["Quantistica"])
def shor_endpoint(rsa_bits: int = Form(14)):
    try:
        return shor.attack_rsa_with_shor(rsa_bits)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Errore in /api/quantum/shor")
        raise HTTPException(status_code=500, detail="Errore interno durante la simulazione Shor.") from exc


@app.get("/api/quantum/grover", tags=["Quantistica"])
def grover_endpoint():
    try:
        return grover.get_grover_impact_analysis()
    except Exception as exc:
        logger.exception("Errore in /api/quantum/grover")
        raise HTTPException(status_code=500, detail="Errore interno durante il recupero dell'analisi Grover.") from exc


# --- 4. Standard Post-Quantistici (NIST FIPS 203/204) ---

@app.post("/api/pqc/ml-kem/keygen", tags=["Post-Quantum"])
def mlkem_keygen(security_level: int = Form(768)):
    try:
        return ml_kem.generate_keypair(security_level)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Errore in /api/pqc/ml-kem/keygen")
        raise HTTPException(status_code=500, detail="Errore interno durante il keygen ML-KEM.") from exc


@app.post("/api/pqc/ml-kem/encapsulate", tags=["Post-Quantum"])
def mlkem_encapsulate(public_key_hex: str = Form(...), security_level: int = Form(768)):
    _check_text_limit(public_key_hex, "Chiave pubblica ML-KEM", max_len=20_000)
    try:
        return ml_kem.encapsulate(public_key_hex, security_level)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Errore in /api/pqc/ml-kem/encapsulate")
        raise HTTPException(status_code=500, detail="Errore interno durante l'incapsulamento ML-KEM.") from exc


@app.post("/api/pqc/ml-kem/decapsulate", tags=["Post-Quantum"])
def mlkem_decapsulate(
    secret_key_hex: str = Form(...),
    ciphertext_hex: str = Form(...),
    security_level: int = Form(768),
):
    _check_text_limit(secret_key_hex, "Chiave privata ML-KEM", max_len=20_000)
    _check_text_limit(ciphertext_hex, "Ciphertext ML-KEM", max_len=20_000)
    try:
        return ml_kem.decapsulate(secret_key_hex, ciphertext_hex, security_level)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Errore in /api/pqc/ml-kem/decapsulate")
        raise HTTPException(status_code=500, detail="Errore interno durante il decapsulamento ML-KEM.") from exc


@app.post("/api/pqc/ml-dsa/keygen", tags=["Post-Quantum"])
def mldsa_keygen(security_level: int = Form(65)):
    try:
        return ml_dsa.generate_keypair(security_level)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Errore in /api/pqc/ml-dsa/keygen")
        raise HTTPException(status_code=500, detail="Errore interno durante il keygen ML-DSA.") from exc


@app.post("/api/pqc/ml-dsa/sign", tags=["Post-Quantum"])
def mldsa_sign(
    secret_key_hex: str = Form(...),
    message: str = Form(...),
    security_level: int = Form(65),
):
    _check_text_limit(secret_key_hex, "Chiave segreta ML-DSA", max_len=25_000)
    _check_text_limit(message, "Messaggio")
    try:
        return ml_dsa.sign(secret_key_hex, message, security_level)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Errore in /api/pqc/ml-dsa/sign")
        raise HTTPException(status_code=500, detail="Errore interno durante la firma ML-DSA.") from exc


@app.post("/api/pqc/ml-dsa/verify", tags=["Post-Quantum"])
def mldsa_verify(
    public_key_hex: str = Form(...),
    message: str = Form(...),
    signature_hex: str = Form(...),
    security_level: int = Form(65),
):
    _check_text_limit(public_key_hex, "Chiave pubblica ML-DSA", max_len=20_000)
    _check_text_limit(signature_hex, "Firma ML-DSA", max_len=25_000)
    _check_text_limit(message, "Messaggio")
    try:
        return ml_dsa.verify(public_key_hex, message, signature_hex, security_level)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Errore in /api/pqc/ml-dsa/verify")
        raise HTTPException(status_code=500, detail="Errore interno durante la verifica ML-DSA.") from exc
