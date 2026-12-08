"""Licenses issued before the migration were signed with RSA and are still out there.

This module only verifies them. Nothing new is ever signed here, which is why
quantum-anything.toml lists it under [[allow]].
"""

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding


def check_old_license(customer: bytes, license_bytes: bytes, old_issuer_public) -> bool:
    try:
        old_issuer_public.verify(license_bytes, customer, padding.PKCS1v15(), hashes.SHA256())
        return True
    except InvalidSignature:
        return False
