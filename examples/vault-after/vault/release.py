"""Sign release manifests so clients can check where an update came from."""

from cryptography.exceptions import InvalidSignature

from . import suite


def new_signer(alg: str | None = None):
    """Return (algorithm id, private key) for the active profile, or for `alg`."""
    alg = alg or suite.signing_id()
    return alg, suite.SIGNING[alg]()


def sign(manifest: bytes, alg: str, signer) -> bytes:
    return alg.encode() + b":" + signer.sign(manifest)


def verify(manifest: bytes, signature: bytes, trusted: dict) -> bool:
    """`trusted` maps algorithm id to public key."""
    alg, _, body = signature.partition(b":")
    public = trusted.get(alg.decode())
    if public is None:
        return False
    try:
        public.verify(body, manifest)
        return True
    except InvalidSignature:
        return False
