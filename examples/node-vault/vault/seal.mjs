// Seal a note so only its recipient can read it.

import { SEALING, sealingId } from './suite.mjs';

export function newRecipient(alg = sealingId()) {
  return { alg, ...SEALING[alg].newKey() };
}

export function seal(note, alg, recipientPublic) {
  return Buffer.concat([Buffer.from(alg + '\n'), SEALING[alg].seal(Buffer.from(note), recipientPublic)]);
}

// `keyring` maps algorithm id to private key, so notes sealed before a swap still open.
export function openNote(blob, keyring) {
  const split = blob.indexOf(0x0a);
  const alg = blob.subarray(0, split).toString();
  return SEALING[alg].open(blob.subarray(split + 1), keyring[alg]).toString();
}
