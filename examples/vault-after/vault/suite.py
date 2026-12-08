"""Every public-key choice in the app is made here, from one setting.

VAULT_CRYPTO picks a profile. A profile names one sealing algorithm and one
signing algorithm. Everything the app stores carries the id of the algorithm
that made it, so old data stays readable after the profile changes.
"""

import os
from dataclasses import dataclass
from typing import Callable

from cryptography.hazmat.primitives import hpke
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, mldsa, mlkem, x25519


@dataclass(frozen=True)
class Sealing:
    id: str
    suite: hpke.Suite
    new_key: Callable


def _mlkem768_x25519():
    return hpke.MLKEM768X25519PrivateKey(mlkem.MLKEM768PrivateKey.generate(), x25519.X25519PrivateKey.generate())


def _mlkem1024_p384():
    return hpke.MLKEM1024P384PrivateKey(mlkem.MLKEM1024PrivateKey.generate(), ec.generate_private_key(ec.SECP384R1()))


SEALING = {
    "x25519": Sealing(
        "x25519",
        hpke.Suite(hpke.KEM.X25519, hpke.KDF.HKDF_SHA256, hpke.AEAD.CHACHA20_POLY1305),
        x25519.X25519PrivateKey.generate,
    ),
    "mlkem768-x25519": Sealing(
        "mlkem768-x25519",
        hpke.Suite(hpke.KEM.MLKEM768_X25519, hpke.KDF.HKDF_SHA256, hpke.AEAD.CHACHA20_POLY1305),
        _mlkem768_x25519,
    ),
    "mlkem1024-p384": Sealing(
        "mlkem1024-p384",
        hpke.Suite(hpke.KEM.MLKEM1024_P384, hpke.KDF.HKDF_SHA384, hpke.AEAD.AES_256_GCM),
        _mlkem1024_p384,
    ),
}

SIGNING = {
    "ed25519": ed25519.Ed25519PrivateKey.generate,
    "ml-dsa-65": mldsa.MLDSA65PrivateKey.generate,
    "ml-dsa-87": mldsa.MLDSA87PrivateKey.generate,
}

PROFILES = {
    "classical": ("x25519", "ed25519"),
    "hybrid": ("mlkem768-x25519", "ml-dsa-65"),
    "high": ("mlkem1024-p384", "ml-dsa-87"),
}


def profile() -> str:
    name = os.environ.get("VAULT_CRYPTO", "classical")
    if name not in PROFILES:
        raise ValueError(f"unknown VAULT_CRYPTO profile: {name!r}")
    return name


def sealing() -> Sealing:
    return SEALING[PROFILES[profile()][0]]


def signing_id() -> str:
    return PROFILES[profile()][1]
