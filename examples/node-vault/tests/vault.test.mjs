import assert from 'node:assert/strict';
import test from 'node:test';

import * as release from '../vault/release.mjs';
import * as seal from '../vault/seal.mjs';

test('a note makes the round trip', function noteRoundTrip() {
  const recipient = seal.newRecipient();
  const blob = seal.seal('meet at noon', recipient.alg, recipient.publicKey);
  assert.equal(seal.openNote(blob, { [recipient.alg]: recipient.privateKey }), 'meet at noon');
});

test('notes sealed before a swap still open', function oldNotesStillOpen() {
  const old = seal.newRecipient('x25519');
  const oldBlob = seal.seal('written last year', old.alg, old.publicKey);
  const current = seal.newRecipient();
  const keyring = { [current.alg]: current.privateKey, [old.alg]: old.privateKey };
  assert.equal(seal.openNote(oldBlob, keyring), 'written last year');
});

test('a release signature verifies and a forged manifest does not', function releaseSignature() {
  const signer = release.newSigner();
  const signature = release.sign('vault-2.0.tar.gz sha256=abc', signer.alg, signer.privateKey);
  const trusted = { [signer.alg]: signer.publicKey };
  assert.equal(release.verify('vault-2.0.tar.gz sha256=abc', signature, trusted), true);
  assert.equal(release.verify('vault-2.0.tar.gz sha256=evil', signature, trusted), false);
});
