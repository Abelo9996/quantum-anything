"""Check that a license file was issued by us.

New licenses are signed with the active profile's algorithm, through the same
path as releases.
"""

from . import release


def new_issuer(alg: str | None = None):
    return release.new_signer(alg)


def issue(customer: bytes, alg: str, issuer) -> bytes:
    return release.sign(b"license:" + customer, alg, issuer)


def check(customer: bytes, license_bytes: bytes, trusted: dict) -> bool:
    return release.verify(b"license:" + customer, license_bytes, trusted)
