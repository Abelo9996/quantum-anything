// Sign release manifests so clients can check where an update came from.

import crypto from 'node:crypto';
import { signingId } from './suite.mjs';

export function newSigner(alg = signingId()) {
  return { alg, ...crypto.generateKeyPairSync(alg) };
}

export function sign(manifest, alg, privateKey) {
  return Buffer.concat([Buffer.from(alg + ':'), crypto.sign(null, Buffer.from(manifest), privateKey)]);
}

// `trusted` maps algorithm id to public key.
export function verify(manifest, signature, trusted) {
  const split = signature.indexOf(0x3a);
  const publicKey = trusted[signature.subarray(0, split).toString()];
  if (!publicKey) return false;
  return crypto.verify(null, Buffer.from(manifest), publicKey, signature.subarray(split + 1));
}
