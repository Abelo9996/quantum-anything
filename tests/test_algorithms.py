import pytest

from quantum_anything import algorithms as a


@pytest.mark.parametrize(
    "alg, family",
    [
        ("RSA-2048", a.CLASSICAL),
        ("ECDSA-P-256", a.CLASSICAL),
        ("ECDH-P-384", a.CLASSICAL),
        ("EC-P-256", a.CLASSICAL),
        ("X25519", a.CLASSICAL),
        ("Ed25519", a.CLASSICAL),
        ("DH-2048", a.CLASSICAL),
        ("DSA-2048", a.CLASSICAL),
        ("HPKE-X25519", a.CLASSICAL),
        ("HPKE-P-256", a.CLASSICAL),
        ("TLS-X25519", a.CLASSICAL),
        ("ML-KEM-768", a.LATTICE),
        ("ML-DSA-65", a.LATTICE),
        ("HPKE-ML-KEM-768", a.LATTICE),
        ("SLH-DSA-SHA2-128s", a.HASH),
        ("HQC-128", a.CODE),
        ("HPKE-MLKEM768-X25519", a.HYBRID),
        ("HPKE-MLKEM1024-P-384", a.HYBRID),
        ("MLKEM768-X25519", a.HYBRID),
        ("TLS-X25519MLKEM768", a.HYBRID),
        ("TLS-SecP256r1MLKEM768", a.HYBRID),
        ("sntrup761x25519-sha512", a.HYBRID),
        ("TLS-group-unknown", a.UNKNOWN),
    ],
)
def test_family(alg, family):
    assert a.family(alg) == family


def test_quantum_vulnerable_and_post_quantum_are_opposites_for_known_names():
    assert a.quantum_vulnerable("RSA-3072") and not a.post_quantum("RSA-3072")
    assert a.post_quantum("ML-DSA-87") and not a.quantum_vulnerable("ML-DSA-87")
    assert a.post_quantum("TLS-X25519MLKEM768")


@pytest.mark.parametrize("alg", ["TLS-P-256", "TLS-prime256v1", "P256", "brainpoolP256r1", "curve25519", "ES256K", "ECDSA-secp256k1", "RSA-PSS", "Ed448", "X448"])
def test_more_classical_spellings(alg):
    assert a.family(alg) == a.CLASSICAL


@pytest.mark.parametrize("alg, family", [("ML_KEM_768", a.LATTICE), ("FN-DSA-512", a.LATTICE), ("SLH-DSA-SHAKE-256f", a.HASH), ("SecP384r1MLKEM1024", a.HYBRID), ("curveSM2MLKEM768", a.HYBRID)])
def test_more_post_quantum_spellings(alg, family):
    assert a.family(alg) == family
