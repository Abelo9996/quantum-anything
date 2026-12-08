"""Seal a note so only its recipient can read it."""

from cryptography.hazmat.primitives import hpke
from cryptography.hazmat.primitives.asymmetric import x25519

SUITE = hpke.Suite(hpke.KEM.X25519, hpke.KDF.HKDF_SHA256, hpke.AEAD.CHACHA20_POLY1305)
INFO = b"vault/note/v1"


def new_recipient():
    return x25519.X25519PrivateKey.generate()


def seal(note: bytes, recipient_public) -> bytes:
    return SUITE.encrypt(note, recipient_public, info=INFO)


def open_note(blob: bytes, recipient_private) -> bytes:
    return SUITE.decrypt(blob, recipient_private, info=INFO)
