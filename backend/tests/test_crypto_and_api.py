import io
import os
import sys
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import app  # noqa: E402
from crypto_utils import aes_file, bb84, caesar, ml_dsa, ml_kem, rsa, shor, vigenere  # noqa: E402

client = TestClient(app)


def test_health_endpoint():
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert "pqc_native" in body


def test_caesar_preserves_accents_and_roundtrips():
    original = "Città è più sicura 2026!"
    enc = caesar.encrypt(original, 5)
    assert "à" in enc and "è" in enc and "ù" in enc
    assert caesar.decrypt(enc, 5) == original

    bad = client.post("/api/caesar", data={"text": "test", "shift": "30", "decode": "false"})
    assert bad.status_code == 400


def test_vigenere_preserves_accents_and_validates_key():
    original = "Sicurezza è priorità 99"
    enc = vigenere.encrypt(original, "CHIAVE")
    assert "è" in enc and "à" in enc
    assert vigenere.decrypt(enc, "CHIAVE") == original

    bad = client.post("/api/vigenere", data={"text": "ciao", "key": "1234", "decode": "false"})
    assert bad.status_code == 400


def test_hash_and_bcrypt_limits():
    res = client.post("/api/hash", data={"text": "password123", "algorithm": "sha256"})
    assert res.status_code == 200
    digest = res.json()["result"]

    # Case-insensitive lookup
    lookup = client.post(
        "/api/hash/dictionaryattack",
        data={"hash": digest.upper(), "algorithm": "sha256", "dictionary": "admin\npassword123\n"},
    )
    assert lookup.status_code == 200
    assert lookup.json()["results"][0]["text"] == "password123"
    assert lookup.json()["total_ms"] >= 0

    # Anti-DoS: reject rounds > 15
    dos = client.post(
        "/api/hash/bcrypt",
        data={"password": "test", "rounds1": "4", "rounds2": "4", "rounds3": "31"},
    )
    assert dos.status_code == 400

    # Valid bcrypt + verify
    ok_res = client.post(
        "/api/hash/bcrypt",
        data={"password": "MyPassword!", "rounds1": "4", "rounds2": "4", "rounds3": "4"},
    )
    assert ok_res.status_code == 200
    h = ok_res.json()["bcrypt"][0]["hash"]

    ver_ok = client.post("/api/hash/bcrypt-verify", data={"password": "MyPassword!", "hashedPassword": h})
    assert ver_ok.status_code == 200 and ver_ok.json()["verified"] is True

    ver_bad = client.post("/api/hash/bcrypt-verify", data={"password": "Wrong!", "hashedPassword": h})
    assert ver_bad.status_code == 200 and ver_bad.json()["verified"] is False

    # Reject > 72 bytes password
    too_long = client.post(
        "/api/hash/bcrypt",
        data={"password": "A" * 80, "rounds1": "4", "rounds2": "4", "rounds3": "4"},
    )
    assert too_long.status_code == 400


def test_aes_file_roundtrip_tampering_and_header_sanitization():
    payload = b"Dati confidenziali di test AES-256-GCM"
    enc = aes_file.encrypt_bytes(payload, "StrongPass!")
    assert aes_file.decrypt_bytes(enc, "StrongPass!") == payload

    # Flip 1 bit in ciphertext/tag
    tampered = bytearray(enc)
    tampered[-1] ^= 0x01
    with pytest.raises(ValueError):
        aes_file.decrypt_bytes(bytes(tampered), "StrongPass!")

    # API upload with malicious filename
    res_enc = client.post(
        "/api/aes/encrypt-file",
        files={"file": ('../../evil";\r\nX-Test:1.txt', io.BytesIO(payload), "text/plain")},
        data={"password": "Secret!"},
    )
    assert res_enc.status_code == 200
    disp = res_enc.headers["content-disposition"]
    assert "\r" not in disp and "\n" not in disp and ".." not in disp
    assert disp.startswith('attachment; filename="') and disp.endswith('.enc"')

    # Decrypt preserves internal .enc in filename
    res_dec = client.post(
        "/api/aes/decrypt-file",
        files={"file": ("report.enc.bak.enc", io.BytesIO(res_enc.content), "application/octet-stream")},
        data={"password": "Secret!"},
    )
    assert res_dec.status_code == 200
    assert res_dec.content == payload
    assert 'filename="report.enc.bak"' in res_dec.headers["content-disposition"]


def test_rsa_validation_and_roundtrip():
    bad_size = client.post("/api/rsa/generate", data={"key_size": "16384"})
    assert bad_size.status_code == 400

    priv, pub = rsa.generate(2048)
    ct = rsa.encrypt(pub, "Messaggio segreto RSA")
    assert rsa.decrypt(priv, ct) == "Messaggio segreto RSA"

    with pytest.raises(ValueError):
        rsa.encrypt(pub, "X" * 300)


def test_bb84_without_oracle():
    clean = bb84.simulate_bb84(num_bits=64, eve_present=False)
    assert clean["error_count"] == 0
    assert clean["eve_detected"] is False
    assert clean["shared_key_hex"] != "CHIAVE_COMPROMESSA_SCARTATA"

    # Detection depends strictly on QBER > 0.11
    with_eve = bb84.simulate_bb84(num_bits=128, eve_present=True)
    assert with_eve["eve_detected"] == (with_eve["error_rate"] > 0.11)


@pytest.mark.parametrize("bits", [12, 14, 16])
def test_shor_genuine_order_finding(bits: int):
    res = shor.attack_rsa_with_shor(bits)
    p, q, n, e, d = res["true_p"], res["true_q"], res["n"], res["e"], res["recovered_private_key_d"]
    a, r = res["a_chosen"], res["period_r"]

    assert p * q == n
    assert 1 < p < q < n
    assert r % 2 == 0
    assert pow(a, r, n) == 1
    assert (e * d) % ((p - 1) * (q - 1)) == 1


def test_grover_endpoint():
    res = client.get("/api/quantum/grover")
    assert res.status_code == 200
    assert len(res.json()["implications"]) >= 3


@pytest.mark.parametrize("level", [512, 768, 1024])
def test_ml_kem_roundtrip_and_implicit_rejection(level: int):
    kp = ml_kem.generate_keypair(level)
    enc = ml_kem.encapsulate(kp["public_key_hex"], level)
    dec = ml_kem.decapsulate(kp["secret_key_hex"], enc["ciphertext_hex"], level)
    assert dec["shared_secret_hex"] == enc["shared_secret_hex"]
    assert len(bytes.fromhex(dec["shared_secret_hex"])) == 32

    # Tamper last byte of ciphertext -> must NOT match Bob's shared secret
    ct_bytes = bytearray.fromhex(enc["ciphertext_hex"])
    ct_bytes[-1] ^= 0xFF
    dec_tampered = ml_kem.decapsulate(kp["secret_key_hex"], ct_bytes.hex(), level)
    assert dec_tampered["shared_secret_hex"] != enc["shared_secret_hex"]


@pytest.mark.parametrize("level", [44, 65, 87])
def test_ml_dsa_roundtrip_and_tamper_detection(level: int):
    kp = ml_dsa.generate_keypair(level)
    msg = "Autenticato con NIST FIPS 204."
    signed = ml_dsa.sign(kp["secret_key_hex"], msg, level)

    ok = ml_dsa.verify(kp["public_key_hex"], msg, signed["signature_hex"], level)
    assert ok["valid"] is True

    # Any 1-char change in message (without magic words) MUST fail
    bad_msg = ml_dsa.verify(kp["public_key_hex"], "Autenticato con NIST FIPS 205.", signed["signature_hex"], level)
    assert bad_msg["valid"] is False

    # Flip 1 byte in signature tail MUST fail
    sig_bytes = bytearray.fromhex(signed["signature_hex"])
    sig_bytes[-1] ^= 0x01
    bad_sig = ml_dsa.verify(kp["public_key_hex"], msg, sig_bytes.hex(), level)
    assert bad_sig["valid"] is False
