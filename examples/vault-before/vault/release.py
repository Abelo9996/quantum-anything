"""Sign release manifests so clients can check where an update came from."""

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import ed25519


def new_signer():
    return ed25519.Ed25519PrivateKey.generate()


def sign(manifest: bytes, signer) -> bytes:
    return signer.sign(manifest)


def verify(manifest: bytes, signature: bytes, signer_public) -> bool:
    try:
        signer_public.verify(signature, manifest)
        return True
    except InvalidSignature:
        return False
