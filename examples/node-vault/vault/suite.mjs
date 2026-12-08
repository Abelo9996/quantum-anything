// Every public-key choice in the app is made here, from one setting.
//
// VAULT_CRYPTO picks a profile. A profile names one sealing algorithm and one
// signing algorithm. Everything the app stores carries the id of the algorithm
// that made it, so old data stays readable after the profile changes.

import crypto from 'node:crypto';

const INFO = Buffer.from('vault/note/v2');

function aesSeal(key, note) {
  const iv = crypto.randomBytes(12);
  const cipher = crypto.createCipheriv('aes-256-gcm', key, iv);
  const body = Buffer.concat([cipher.update(note), cipher.final()]);
  return Buffer.concat([iv, cipher.getAuthTag(), body]);
}

function aesOpen(key, blob) {
  const decipher = crypto.createDecipheriv('aes-256-gcm', key, blob.subarray(0, 12));
  decipher.setAuthTag(blob.subarray(12, 28));
  return Buffer.concat([decipher.update(blob.subarray(28)), decipher.final()]);
}

function derive(secret, context) {
  return Buffer.from(crypto.hkdfSync('sha256', secret, context, INFO, 32));
}

// Classic sealing: a one-time X25519 key agrees a secret with the recipient's key.
const x25519 = {
  id: 'x25519',
  newKey: () => crypto.generateKeyPairSync('x25519'),
  seal(note, recipientPublic) {
    const once = crypto.generateKeyPairSync('x25519');
    const secret = crypto.diffieHellman({ privateKey: once.privateKey, publicKey: recipientPublic });
    const oncePublic = once.publicKey.export({ type: 'spki', format: 'der' });
    const head = Buffer.alloc(2);
    head.writeUInt16BE(oncePublic.length);
    return Buffer.concat([head, oncePublic, aesSeal(derive(secret, oncePublic), note)]);
  },
  open(blob, recipientPrivate) {
    const size = blob.readUInt16BE(0);
    const oncePublic = blob.subarray(2, 2 + size);
    const secret = crypto.diffieHellman({
      privateKey: recipientPrivate,
      publicKey: crypto.createPublicKey({ key: oncePublic, type: 'spki', format: 'der' }),
    });
    return aesOpen(derive(secret, oncePublic), blob.subarray(2 + size));
  },
};

// Post-quantum sealing: ML-KEM hands both sides the same secret.
function mlkem(bits) {
  return {
    id: `ml-kem-${bits}`,
    newKey: () => crypto.generateKeyPairSync(`ml-kem-${bits}`),
    seal(note, recipientPublic) {
      const { sharedKey, ciphertext } = crypto.encapsulate(recipientPublic);
      const head = Buffer.alloc(2);
      head.writeUInt16BE(ciphertext.length);
      return Buffer.concat([head, ciphertext, aesSeal(derive(sharedKey, ciphertext), note)]);
    },
    open(blob, recipientPrivate) {
      const size = blob.readUInt16BE(0);
      const ciphertext = blob.subarray(2, 2 + size);
      const sharedKey = crypto.decapsulate(recipientPrivate, ciphertext);
      return aesOpen(derive(sharedKey, ciphertext), blob.subarray(2 + size));
    },
  };
}

export const SEALING = Object.fromEntries([x25519, mlkem(768), mlkem(1024)].map((s) => [s.id, s]));
export const SIGNING = ['ed25519', 'ml-dsa-65', 'ml-dsa-87'];

const PROFILES = {
  classical: ['x25519', 'ed25519'],
  pq: ['ml-kem-768', 'ml-dsa-65'],
  high: ['ml-kem-1024', 'ml-dsa-87'],
};

export function profile() {
  const name = process.env.VAULT_CRYPTO || 'classical';
  if (!PROFILES[name]) throw new Error(`unknown VAULT_CRYPTO profile: ${name}`);
  return name;
}

export const sealingId = () => PROFILES[profile()][0];
export const signingId = () => PROFILES[profile()][1];
