"""Check that a license file was issued by us."""

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa


def new_issuer():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def issue(customer: bytes, issuer) -> bytes:
    return issuer.sign(customer, padding.PKCS1v15(), hashes.SHA256())


def check(customer: bytes, license_bytes: bytes, issuer_public) -> bool:
    try:
        issuer_public.verify(license_bytes, customer, padding.PKCS1v15(), hashes.SHA256())
        return True
    except InvalidSignature:
        return False
