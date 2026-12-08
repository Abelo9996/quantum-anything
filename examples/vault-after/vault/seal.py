"""Seal a note so only its recipient can read it."""

from . import suite

INFO = b"vault/note/v2"


def new_recipient(alg: str | None = None):
    """Return (algorithm id, private key) for the active profile, or for `alg`."""
    chosen = suite.SEALING[alg] if alg else suite.sealing()
    return chosen.id, chosen.new_key()


def seal(note: bytes, alg: str, recipient_public) -> bytes:
    blob = suite.SEALING[alg].suite.encrypt(note, recipient_public, info=INFO)
    return alg.encode() + b"\n" + blob


def open_note(blob: bytes, keyring: dict) -> bytes:
    """`keyring` maps algorithm id to private key, so notes sealed before a swap still open."""
    alg, _, body = blob.partition(b"\n")
    alg = alg.decode()
    return suite.SEALING[alg].suite.decrypt(body, keyring[alg], info=INFO)
