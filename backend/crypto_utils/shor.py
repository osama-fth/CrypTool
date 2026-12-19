"""
Modulo per la simulazione dell'Algoritmo di Shor per la fattorizzazione di interi e attacco ad RSA.
Supporta simulazione dell'order-finding e diagramma del circuito QPE con Qiskit.
"""
import math
import secrets
import time
from typing import Any

HAS_QISKIT = False
try:
    from qiskit import QuantumCircuit

    HAS_QISKIT = True
except ImportError:
    HAS_QISKIT = False

ALLOWED_RSA_BITS = {10, 12, 14, 16}

# Primi raggruppati in modo che N = p * q rispetti la dimensione in bit richiesta
PRIME_POOLS: dict[int, list[int]] = {
    10: [23, 29, 31, 37, 41],
    12: [47, 53, 59, 61, 67, 71, 73, 79],
    14: [97, 101, 103, 107, 109, 113, 127, 131, 137, 139],
    16: [191, 193, 197, 199, 211, 223, 227, 229, 233, 239, 241, 251],
}


def _find_period_classical(a: int, n: int) -> int:
    """Trova il minimo intero positivo r tale che a^r ≡ 1 (mod n)."""
    r = 1
    val = a % n
    while val != 1 and r <= n:
        val = (val * a) % n
        r += 1
    return r if val == 1 else -1


def _generate_small_rsa(bits: int = 14) -> tuple[int, int, int, int, int]:
    """Genera una piccola chiave RSA (p, q, n, e, d) a scopo didattico."""
    if bits not in ALLOWED_RSA_BITS:
        raise ValueError("Dimensione modulo RSA didattico non valida. Scegliere tra 10, 12, 14 o 16 bit.")

    primes_pool = PRIME_POOLS[bits]
    p = secrets.choice(primes_pool)
    q = secrets.choice([x for x in primes_pool if x != p])
    if p > q:
        p, q = q, p

    n = p * q
    phi = (p - 1) * (q - 1)

    e = 65537
    if e >= phi or math.gcd(e, phi) != 1:
        for candidate in (3, 5, 7, 17, 257):
            if candidate < phi and math.gcd(candidate, phi) == 1:
                e = candidate
                break

    d = pow(e, -1, phi)
    return p, q, n, e, d


def _create_shor_circuit_diagram(n: int, a: int) -> str:
    """Genera il diagramma testuale del circuito QPE didattico (Qiskit o fallback ASCII)."""
    if HAS_QISKIT:
        qc = QuantumCircuit(4, 2)
        qc.h([0, 1])
        qc.x(3)
        qc.cp(math.pi / 2, 0, 3)
        qc.cp(math.pi / 4, 1, 3)
        qc.h(0)
        qc.cp(-math.pi / 2, 0, 1)
        qc.h(1)
        qc.measure([0, 1], [0, 1])
        return str(qc.draw(output="text"))

    return (
        f"|0> ──[ H ]───────■───────────[ QFT† ]──[ Misura ] ──> Fase s/r\n"
        f"                  │\n"
        f"|0> ──[ H ]───────┼──────■────[ QFT† ]──[ Misura ] ──> Fase s/r\n"
        f"                  │      │\n"
        f"|1> ───────────[ U_a ]─[ U_a² ]─────────────────────\n"
        f"(Quantum Phase Estimation con U_a|y> = |{a}*y mod {n}>)"
    )


def attack_rsa_with_shor(bits: int = 14) -> dict[str, Any]:
    """
    Simula fedelmente l'algoritmo probabilistico di Shor contro una chiave RSA didattica:
    ripete la scelta casuale di 'a' coprimo con N finché r è pari, a^(r/2) != -1 (mod N)
    e gcd(a^(r/2) ± 1, N) restituisce effettivamente i fattori non banali p e q.
    """
    t0 = time.perf_counter()
    _, _, n, e, _ = _generate_small_rsa(bits)

    coprime_pool = [x for x in range(2, min(n, 200)) if math.gcd(x, n) == 1]
    tried: set[int] = set()
    attempts = 0
    a_chosen = 0
    r_found = 0
    p_found = 0
    q_found = 0

    while len(tried) < len(coprime_pool):
        remaining = [x for x in coprime_pool if x not in tried]
        a = secrets.choice(remaining)
        tried.add(a)
        attempts += 1

        r = _find_period_classical(a, n)
        if r <= 0 or r % 2 != 0:
            continue

        half_power = pow(a, r // 2, n)
        if half_power == 1 or half_power == n - 1:
            continue

        for candidate in (math.gcd(half_power - 1, n), math.gcd(half_power + 1, n)):
            if 1 < candidate < n and n % candidate == 0:
                f1, f2 = candidate, n // candidate
                p_found, q_found = (f1, f2) if f1 < f2 else (f2, f1)
                a_chosen = a
                r_found = r
                break
        if p_found:
            break

    if not p_found:
        raise RuntimeError("Impossibile completare la fattorizzazione di Shor nel pool di candidati.")

    phi = (p_found - 1) * (q_found - 1)
    recovered_d = pow(e, -1, phi)
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 3)
    elapsed_seconds = round(elapsed_ms / 1000, 6)
    half_val = pow(a_chosen, r_found // 2, n)

    circuit_diagram = _create_shor_circuit_diagram(n, a_chosen)

    steps = [
        {
            "step": 1,
            "title": "Generazione Chiave Bersaglio (RSA)",
            "details": f"Modulo pubblico N = {n} ({n.bit_length()} bit reali, profilo {bits} bit), esponente pubblico e = {e}.",
        },
        {
            "step": 2,
            "title": "Scelta elemento coprimo casuale",
            "details": f"Selezionato a = {a_chosen} tale che MCD({a_chosen}, {n}) = 1 (riuscito al tentativo #{attempts}).",
        },
        {
            "step": 3,
            "title": "Fase Quantistica: Quantum Phase Estimation & QFT",
            "details": f"Order-Finding rileva il periodo r = {r_found} tale che {a_chosen}^{r_found} ≡ 1 (mod {n}).",
        },
        {
            "step": 4,
            "title": "Calcolo Classico dei Fattori",
            "details": (
                f"r = {r_found} è pari e {a_chosen}^({r_found}/2) mod {n} = {half_val} ≢ -1 (mod {n}). "
                f"MCD({half_val} ± 1, {n}) -> p = {p_found}, q = {q_found}."
            ),
        },
        {
            "step": 5,
            "title": "Violazione Completa di RSA",
            "details": f"φ(N) = ({p_found} - 1)({q_found} - 1) = {phi}. Chiave privata recuperata: d = {recovered_d}.",
        },
    ]

    return {
        "n": n,
        "n_bit_length": n.bit_length(),
        "e": e,
        "true_p": p_found,
        "true_q": q_found,
        "recovered_private_key_d": recovered_d,
        "a_chosen": a_chosen,
        "period_r": r_found,
        "attempts": attempts,
        "elapsed_seconds": elapsed_seconds,
        "elapsed_ms": elapsed_ms,
        "qiskit_available": HAS_QISKIT,
        "circuit_diagram": circuit_diagram,
        "steps": steps,
        "quantum_vs_classical_comparison": {
            "rsa_bits": bits,
            "target_n": n,
            "shor_complexity": "O((log N)³) - Tempo polinomiale",
            "classical_gnfs_complexity": "O(exp(c · (log N)^(1/3) (log log N)^(2/3))) - Tempo sub-esponenziale",
            "rsa_2048_classical_time": "~100.000+ anni di supercomputer cluster",
            "rsa_2048_shor_quantum_time": "~1-8 ore con computer quantistico fault-tolerant (~4000-8000 qubit logici)",
            "verdict": "RSA, Diffie-Hellman ed ECC sono totalmente vulnerabili a Shor. È necessario migrare a standard NIST PQC (ML-KEM / ML-DSA).",
        },
    }
