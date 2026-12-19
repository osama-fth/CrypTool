# CrypTool v2.1

[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)](https://docs.docker.com)
[![Nginx](https://img.shields.io/badge/Nginx-009639?logo=nginx&logoColor=white)](https://nginx.org)
[![NIST PQC](https://img.shields.io/badge/NIST-FIPS%20203%20%2F%20204-blue)](https://csrc.nist.gov/pqc)

**Laboratorio interattivo di crittografia classica, moderna, quantistica e post-quantistica.**
Progettato per sperimentare cifrari storici, standard moderni autenticati, attacchi quantistici (Shor e Grover) e standard NIST Post-Quantum (FIPS 203 / FIPS 204).

---

## Architettura Multi-Container Hardened (1 processo = 1 container)

Lo stack separa nettamente edge/reverse-proxy e API applicativa tramite Docker Compose (nessun `supervisord`):

- **`frontend` (`nginxinc/nginx-unprivileged:1.27-alpine`)**:
  - Utente non-root (UID `101`), porta `8080` esposta solo su `127.0.0.1:8080`.
  - Serve gli asset statici con CSP stretta (senza `'unsafe-inline'`) e inoltra `/api/*`, `/docs`, `/openapi.json` verso `http://backend:8000` sulla rete bridge interna.
- **`backend` (`python:3.12-slim-bookworm`, build multi-stage)**:
  - Utente non-root `appuser` (UID `10001`), nessuna porta esposta sull'host (`expose: 8000` solo su rete interna).
  - Esegue esclusivamente Uvicorn (2 worker) con threadpool per i carichi CPU-bound e limiti anti-DoS.
- **Hardening runtime su entrambi i container**: `read_only: true`, `tmpfs` (`noexec,nosuid,nodev`), `cap_drop: ALL`, `no-new-privileges:true`, healthcheck nativi e `depends_on: service_healthy`.

---

## Avvio Rapido

### Prerequisiti
- **Docker** e **Docker Compose**
- Porta locale `127.0.0.1:8080` libera

### Esecuzione

```bash
docker compose up -d --build
```

- **Interfaccia Web**: [http://localhost:8080](http://localhost:8080)
- **Swagger OpenAPI**: [http://localhost:8080/docs](http://localhost:8080/docs)
- **Healthcheck**: [http://localhost:8080/api/health](http://localhost:8080/api/health)

### Arresto

```bash
docker compose down
```

### Esecuzione Test (`pytest`)

```bash
docker run --rm --entrypoint "" cryptool-backend sh -c \
  "pip install --no-cache-dir --target /tmp/testdeps -r /app/requirements-dev.txt && \
   PYTHONPATH=/tmp/testdeps:/app python -m pytest -v /app/tests/test_crypto_and_api.py"
```

---

## I 10 Tool del Laboratorio

| # | Area | Strumento | Funzionalità Principali | Verifica / Attacco |
|---|------|-----------|-------------------------|--------------------|
| 1 | **Storica** | Cifrario di Cesare | Cifratura/Decifratura ASCII con preservazione accenti | Brute Force (25 shift) |
| 2 | **Storica** | Cifrario di Vigenère | Sostituzione polialfabetica | Dictionary Attack |
| 3 | **Storica / Hash** | MD5, SHA-1, SHA-256 | Calcolo digest | Dictionary Preimage Lookup |
| 4 | **Moderna** | Bcrypt | Password hashing adattivo (cost 4–15, limite 72 byte) | Benchmark Cost Factor & Verify |
| 5 | **Moderna** | AES-256-GCM | Cifratura file AEAD + PBKDF2-HMAC-SHA256 (600.000 iterazioni) | Rilevazione tampering / tag GCM |
| 6 | **Moderna** | RSA (1024–4096 bit) | Generazione chiavi effimere PEM, OAEP-SHA256 | Vulnerabilità teorica a Shor |
| 7 | **Quantistica** | BB84 QKD | Trasmissione fotoni con CSPRNG (`secrets`) | Intercettazione Eve rilevata solo via QBER (&gt; 11%) |
| 8 | **Quantistica** | Shor &amp; Grover | Order-finding probabilistico reale + circuito Qiskit QPE | Fattorizzazione RSA didattica &amp; matrice Grover live |
| 9 | **Post-Quantum** | ML-KEM (FIPS 203) | Key Encapsulation (512 / 768 / 1024) | Test Implicit Rejection con bit-flip |
| 10 | **Post-Quantum** | ML-DSA (FIPS 204) | Firme digitali (44 / 65 / 87) | Verifica crittografica anti-manomissione |
