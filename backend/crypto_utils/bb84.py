"""
Modulo di simulazione del protocollo BB84 (Quantum Key Distribution).
Dimostra lo scambio quantistico di chiavi tra Alice e Bob con rilevazione di intercettazioni (Eve)
basato sul principio di indeterminazione di Heisenberg e sul teorema di no-cloning.
"""
import secrets
from typing import Any

QBER_THRESHOLD = 0.11  # Soglia teorica Shor-Preskill (~11%) per canale depolarizzante


def simulate_bb84(num_bits: int = 32, eve_present: bool = False) -> dict[str, Any]:
    if not (8 <= num_bits <= 128):
        raise ValueError("Il numero di bit deve essere compreso tra 8 e 128.")

    # 1. Alice sceglie bit e basi con CSPRNG ('+' = base Z, 'x' = base diagonale X)
    alice_bits = [secrets.randbelow(2) for _ in range(num_bits)]
    alice_bases = [secrets.choice(["+", "x"]) for _ in range(num_bits)]

    bob_bases = [secrets.choice(["+", "x"]) for _ in range(num_bits)]
    bob_measurements: list[int] = []
    eve_bases: list[str] = []
    eve_measurements: list[int] = []

    # 2. Trasmissione quantistica (singoli fotoni polarizzati)
    for i in range(num_bits):
        bit_sent = alice_bits[i]
        basis_sent = alice_bases[i]

        if eve_present:
            e_base = secrets.choice(["+", "x"])
            eve_bases.append(e_base)
            e_bit = bit_sent if e_base == basis_sent else secrets.randbelow(2)
            eve_measurements.append(e_bit)
            state_bit, state_base = e_bit, e_base
        else:
            state_bit, state_base = bit_sent, basis_sent

        if bob_bases[i] == state_base:
            bob_measurements.append(state_bit)
        else:
            bob_measurements.append(secrets.randbelow(2))

    # 3. Sifting su canale classico autenticato: si tengono solo i bit con basi coincidenti
    matching_indices = [i for i in range(num_bits) if alice_bases[i] == bob_bases[i]]
    alice_sifted = [alice_bits[i] for i in matching_indices]
    bob_sifted = [bob_measurements[i] for i in matching_indices]

    # 4. Calcolo del QBER (Quantum Bit Error Rate) — rilevazione basata SOLO sul QBER osservato
    errors = sum(1 for a, b in zip(alice_sifted, bob_sifted) if a != b)
    total_sifted = len(alice_sifted)
    error_rate = round((errors / total_sifted) if total_sifted > 0 else 0.0, 4)

    eve_detected = error_rate > QBER_THRESHOLD

    shared_key_bits = "".join(str(b) for a, b in zip(alice_sifted, bob_sifted) if a == b)
    if shared_key_bits:
        hex_digits = (len(shared_key_bits) + 3) // 4
        shared_key_hex = f"{int(shared_key_bits, 2):0{hex_digits}x}"
    else:
        shared_key_hex = ""

    if eve_detected:
        qber_msg = "ALLARME QBER > 11%: Intercettazione rilevata, chiave scartata!"
    elif eve_present:
        qber_msg = (
            "QBER <= 11%: Con sequenze molto brevi Eve può sfuggire statisticamente "
            "(nella pratica si usano migliaia di fotoni)."
        )
    else:
        qber_msg = "Nessuna anomalia rilevata: chiave negoziata valida."

    steps = [
        {
            "step": 1,
            "title": "Preparazione quantistica di Alice",
            "description": f"Alice genera {num_bits} bit casuali e sceglie una base di polarizzazione (+ o x) per ciascuno.",
        },
        {
            "step": 2,
            "title": "Canale quantistico" + (" (Intercettazione Eve attiva)" if eve_present else " (Canale pulito)"),
            "description": (
                "Eve intercetta, misura in una base casuale e ritrasmette i fotoni alterandone lo stato."
                if eve_present
                else "I fotoni viaggiano indisturbati fino al ricevitore di Bob."
            ),
        },
        {
            "step": 3,
            "title": "Misura di Bob",
            "description": "Bob misura ogni fotone scegliendo basi casuali in modo indipendente.",
        },
        {
            "step": 4,
            "title": "Sifting su canale classico",
            "description": f"Alice e Bob confrontano le basi: {total_sifted} su {num_bits} coincidono ({(total_sifted / num_bits * 100):.1f}%).",
        },
        {
            "step": 5,
            "title": "Stima del QBER (Quantum Bit Error Rate)",
            "description": f"QBER osservato: {(error_rate * 100):.1f}% (soglia di allarme: 11%). {qber_msg}",
        },
    ]

    return {
        "num_bits": num_bits,
        "eve_present": eve_present,
        "alice_bits": alice_bits,
        "alice_bases": alice_bases,
        "bob_bases": bob_bases,
        "bob_measurements": bob_measurements,
        "eve_bases": eve_bases if eve_present else [],
        "eve_measurements": eve_measurements if eve_present else [],
        "matching_indices": matching_indices,
        "alice_sifted": "".join(map(str, alice_sifted)),
        "bob_sifted": "".join(map(str, bob_sifted)),
        "error_count": errors,
        "error_rate": error_rate,
        "qber_threshold": QBER_THRESHOLD,
        "eve_detected": eve_detected,
        "shared_key_bits": shared_key_bits if not eve_detected else "",
        "shared_key_hex": shared_key_hex if not eve_detected else "CHIAVE_COMPROMESSA_SCARTATA",
        "steps": steps,
    }
