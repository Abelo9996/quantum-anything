from vault import license, release, seal


def test_note_round_trip():
    recipient = seal.new_recipient()
    blob = seal.seal(b"meet at noon", recipient.public_key())
    assert seal.open_note(blob, recipient) == b"meet at noon"


def test_release_signature():
    signer = release.new_signer()
    signature = release.sign(b"vault-2.0.tar.gz sha256=abc", signer)
    assert release.verify(b"vault-2.0.tar.gz sha256=abc", signature, signer.public_key())
    assert not release.verify(b"vault-2.0.tar.gz sha256=evil", signature, signer.public_key())


def test_license():
    issuer = license.new_issuer()
    issued = license.issue(b"acme corp", issuer)
    assert license.check(b"acme corp", issued, issuer.public_key())
    assert not license.check(b"someone else", issued, issuer.public_key())
