"""Sort algorithm names into families.

Families:
    classical  public-key algorithms a large quantum computer breaks (RSA, ECC, DH)
    lattice    post-quantum, lattice based (ML-KEM, ML-DSA, FN-DSA)
    hash       post-quantum, hash based signatures (SLH-DSA, LMS, XMSS)
    code       post-quantum, code based (HQC, Classic McEliece)
    hybrid     a classical and a post-quantum algorithm combined
    unknown    could not be determined (for example a TLS handshake whose group
               the runtime does not expose)
"""

from __future__ import annotations

import re

CLASSICAL = "classical"
LATTICE = "lattice"
HASH = "hash"
CODE = "code"
HYBRID = "hybrid"
UNKNOWN = "unknown"

_CLASSICAL_PART = r"(x25519|x448|secp\d+[rk]1|p-?\d{3}|ecdh|ecdsa|rsa|curvesm2)"
_PQ_PART = r"(ml[-_]?kem|ml[-_]?dsa|kyber|dilithium|sntrup|frodo|hqc|mceliece|slh[-_]?dsa|sphincs)"

_RULES = [
    (HYBRID, re.compile(_CLASSICAL_PART + r".*" + _PQ_PART + r"|" + _PQ_PART + r".*" + _CLASSICAL_PART, re.I)),
    (UNKNOWN, re.compile(r"unknown", re.I)),
    (LATTICE, re.compile(r"ml[-_]?kem|ml[-_]?dsa|kyber|dilithium|falcon|fn[-_]?dsa|frodo|ntru", re.I)),
    (HASH, re.compile(r"slh[-_]?dsa|sphincs|\blms\b|\bhss\b|xmss", re.I)),
    (CODE, re.compile(r"hqc|mceliece|bike", re.I)),
    (
        CLASSICAL,
        re.compile(
            r"rsa|ecdsa|ecdh|\bec-|x25519|x448|ed25519|ed448|eddsa|\bdh-|\bdsa-|ffdhe|secp|p-\d{3}|"
            r"\b[rpe]s(256|384|512)k?\b|diffie|prime\d+v\d|brainpool|curve25519|curve448|\bp(256|384|521)\b",
            re.I,
        ),
    ),
]


def family(alg: str) -> str:
    for name, pattern in _RULES:
        if pattern.search(alg):
            return name
    return UNKNOWN


def quantum_vulnerable(alg: str) -> bool:
    return family(alg) == CLASSICAL


def post_quantum(alg: str) -> bool:
    return family(alg) in (LATTICE, HASH, CODE, HYBRID)


# What an operation is for. Used to group call sites in reports.
ROLES = {
    "sign": "signature",
    "verify": "signature",
    "exchange": "key exchange",
    "encapsulate": "key exchange",
    "decapsulate": "key exchange",
    "encrypt": "encryption",
    "decrypt": "encryption",
    "tls-handshake": "key exchange",
    "keygen": "key generation",
    "load": "key loading",
}


def role(op: str) -> str:
    return ROLES.get(op, op)
