from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from vault import legacy, license, release, seal


def test_note_round_trip():
    alg, recipient = seal.new_recipient()
    blob = seal.seal(b"meet at noon", alg, recipient.public_key())
    assert seal.open_note(blob, {alg: recipient}) == b"meet at noon"


def test_notes_sealed_before_a_swap_still_open():
    old_alg, old_key = seal.new_recipient("x25519")
    old_blob = seal.seal(b"written last year", old_alg, old_key.public_key())
    alg, key = seal.new_recipient()
    assert seal.open_note(old_blob, {alg: key, old_alg: old_key}) == b"written last year"


def test_release_signature():
    alg, signer = release.new_signer()
    signature = release.sign(b"vault-2.0.tar.gz sha256=abc", alg, signer)
    trusted = {alg: signer.public_key()}
    assert release.verify(b"vault-2.0.tar.gz sha256=abc", signature, trusted)
    assert not release.verify(b"vault-2.0.tar.gz sha256=evil", signature, trusted)


def test_license():
    alg, issuer = license.new_issuer()
    issued = license.issue(b"acme corp", alg, issuer)
    assert license.check(b"acme corp", issued, {alg: issuer.public_key()})
    assert not license.check(b"someone else", issued, {alg: issuer.public_key()})


def test_old_rsa_license_still_verifies():
    old_issuer = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    old_license = old_issuer.sign(b"acme corp", padding.PKCS1v15(), hashes.SHA256())
    assert legacy.check_old_license(b"acme corp", old_license, old_issuer.public_key())
