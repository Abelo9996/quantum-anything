'use strict';
// Runtime probe injected by quantum-anything into traced Node.js processes
// (through NODE_OPTIONS=--require).
//
// It records which public-key algorithms a process really uses, and from which
// line of code. It never records keys, messages, signatures or any other data.
//
// No dependencies. Covers node:crypto (including WebCrypto) and TLS clients.

const DIR = process.env.QUANTUM_ANYTHING_TRACE_DIR;

// `npm test` starts npm first, and npm makes network calls of its own. Those are
// not the project's crypto, so the package manager itself is left alone. The
// scripts it starts are separate processes and are traced as usual.
function isPackageManager() {
  const main = String(process.argv[1] || '').replace(/\\/g, '/');
  return (
    /\/node_modules\/(npm|pnpm|yarn|corepack)\//.test(main) ||
    /\/\.yarn\/releases\/yarn-[^/]+\.c?js$/.test(main) ||
    /\/(npm|npx|pnpm|pnpx|yarn)(-cli)?\.c?js$/.test(main)
  );
}

// A script may have replaced NODE_OPTIONS before this process started. Put the
// probe back so the processes started from here are traced too.
if (DIR) {
  try {
    const current = process.env.NODE_OPTIONS || '';
    if (!current.includes(__filename) && !current.includes(JSON.stringify(__filename).slice(1, -1))) {
      process.env.NODE_OPTIONS = `--require ${JSON.stringify(__filename)} ${current}`.trim();
    }
  } catch (error) {
    /* the environment is read-only here */
  }
}

if (DIR && !globalThis.__quantumAnythingProbe && !isPackageManager()) {
  globalThis.__quantumAnythingProbe = true;
  try {
    install();
  } catch (error) {
    // The program under test must keep running even if the probe cannot start.
  }
}

function install() {
  const fs = require('fs');
  const appendFileSync = fs.appendFileSync.bind(fs); // tests may stub fs later
  const realpathSync = fs.realpathSync.bind(fs);
  const path = require('path');
  const url = require('url');
  const util = require('util');
  const crypto = require('crypto');

  let root = process.env.QUANTUM_ANYTHING_ROOT || process.cwd();
  try {
    root = fs.realpathSync(root);
  } catch (error) {
    /* keep as given */
  }
  let threadId = 0;
  try {
    threadId = require('worker_threads').threadId;
  } catch (error) {
    /* no worker support */
  }
  const FILE = path.join(DIR, `node-${process.pid}-${threadId}.jsonl`);
  const HERE = __filename;
  const NOT_APP = new Set(['node_modules', '.venv', 'venv', 'dist-packages', 'site-packages']);
  const MAX_CHAIN = 16;

  const counts = new Map();
  const realPaths = new Map();
  let busy = false;
  let inside = 0;

  // ---- recording --------------------------------------------------------

  function describe(file) {
    let hit = realPaths.get(file);
    if (hit) return hit;
    let real = file;
    try {
      real = realpathSync(file);
    } catch (error) {
      /* keep */
    }
    let display = real;
    let isApp = false;
    if (real.startsWith(root + path.sep)) {
      const parts = path.relative(root, real).split(path.sep);
      display = parts.join('/');
      isApp = !parts.some((part) => NOT_APP.has(part));
    }
    hit = [display, isApp];
    realPaths.set(file, hit);
    return hit;
  }

  const FRAME = /^\s*at (?:(.*?) \()?((?:file:\/\/)?.+?):(\d+):\d+\)?$/;

  function callers() {
    const limit = Error.stackTraceLimit;
    const prepare = Error.prepareStackTrace;
    Error.stackTraceLimit = 80;
    Error.prepareStackTrace = undefined; // the program may have replaced it
    let stack = '';
    try {
      stack = String(new Error().stack || '');
    } finally {
      Error.stackTraceLimit = limit;
      Error.prepareStackTrace = prepare;
    }
    let site = null;
    const chain = [];
    for (const raw of stack.split('\n').slice(1)) {
      const match = FRAME.exec(raw);
      if (!match) continue;
      let file = match[2];
      if (file.startsWith('node:') || file.startsWith('internal/')) continue;
      if (file.startsWith('file://')) {
        try {
          file = url.fileURLToPath(file);
        } catch (error) {
          continue;
        }
      }
      if (file === HERE || !path.isAbsolute(file)) continue;
      const [display, isApp] = describe(file);
      const func = (match[1] || '<anonymous>').replace(/^async /, '').replace(/^Object\./, '');
      const here = [`${display}:${match[3]}`, func];
      if (!site) site = here;
      if (isApp && chain.length < MAX_CHAIN) chain.push(here);
    }
    return [site, chain];
  }

  function write(lines) {
    try {
      appendFileSync(FILE, lines.map((line) => JSON.stringify(line)).join('\n') + '\n');
    } catch (error) {
      /* tracing must never break the program */
    }
  }

  function line(kind, row, n) {
    return {
      t: kind,
      runtime: 'node',
      pid: process.pid,
      op: row.op,
      alg: row.alg,
      lib: row.lib,
      site: row.site ? row.site[0] : null,
      func: row.site ? row.site[1] : null,
      app: row.chain.length ? row.chain[0][0] : null,
      app_func: row.chain.length ? row.chain[0][1] : null,
      chain: row.chain,
      n,
    };
  }

  function recordAt(op, alg, lib, site, chain) {
    if (!alg) return;
    const key = JSON.stringify([op, alg, lib, site, chain]);
    const seen = counts.get(key);
    if (seen) {
      seen.n += 1;
      // Workers and killed processes skip the exit hook. Checkpoint at 2, 4, 8, ... calls.
      if ((seen.n & (seen.n - 1)) === 0) write([line('count', seen.row, seen.n)]);
      return;
    }
    const row = { op, alg, lib, site, chain };
    counts.set(key, { row, n: 1 });
    write([line('event', row, 1)]);
  }

  // Only the outermost traced call is reported, so internals are not counted twice.
  function record(op, alg, lib) {
    if (busy || inside > 0 || !alg) return;
    busy = true;
    try {
      const [site, chain] = callers();
      recordAt(op, alg, lib || 'node:crypto', site, chain);
    } catch (error) {
      /* ignore */
    } finally {
      busy = false;
    }
  }

  process.on('exit', () => {
    const lines = [];
    for (const { row, n } of counts.values()) lines.push(line('count', row, n));
    if (lines.length) write(lines);
  });

  // ---- algorithm names --------------------------------------------------

  const CURVES = {
    prime256v1: 'P-256', secp256r1: 'P-256', 'P-256': 'P-256',
    secp384r1: 'P-384', 'P-384': 'P-384',
    secp521r1: 'P-521', 'P-521': 'P-521',
  };

  function curve(name) {
    if (/^x(25519|448)$/i.test(String(name))) return String(name).toUpperCase();
    return CURVES[name] || name || '?';
  }

  function nameOf(type, details, op) {
    type = String(type || '').toLowerCase();
    details = details || {};
    if (type === 'rsa' || type === 'rsa-pss') return `RSA-${details.modulusLength || '?'}`;
    if (type === 'ec') {
      const prefix = op === 'sign' || op === 'verify' ? 'ECDSA-' : op === 'exchange' ? 'ECDH-' : 'EC-';
      return prefix + curve(details.namedCurve);
    }
    if (type === 'dh') return `DH-${details.primeLength || details.modulusLength || details.group || '?'}`;
    if (type === 'dsa') return `DSA-${details.modulusLength || '?'}`;
    if (type === 'ed25519') return 'Ed25519';
    if (type === 'ed448') return 'Ed448';
    if (type === 'x25519') return 'X25519';
    if (type === 'x448') return 'X448';
    let match = /^ml-(kem|dsa)-(\d+)$/.exec(type);
    if (match) return `ML-${match[1].toUpperCase()}-${match[2]}`;
    match = /^slh-dsa-(sha2|shake)-(.+)$/.exec(type);
    if (match) return `SLH-DSA-${match[1].toUpperCase()}-${match[2]}`;
    return type || null;
  }

  const SYMMETRIC = /^(aes|hmac|hkdf|pbkdf2|sha|chacha|argon|kmac|cshake)/i;

  function subtleName(algorithm, key, op) {
    const name = typeof algorithm === 'string' ? algorithm : (algorithm && algorithm.name) || '';
    const details = Object.assign({}, key && key.algorithm, typeof algorithm === 'object' ? algorithm : null);
    if (!name || SYMMETRIC.test(name)) return null;
    if (/^RSA/i.test(name)) return `RSA-${details.modulusLength || '?'}`;
    if (/^ECDSA$/i.test(name)) return (op === 'keygen' || op === 'load' ? 'EC-' : 'ECDSA-') + curve(details.namedCurve);
    if (/^ECDH$/i.test(name)) return (op === 'keygen' || op === 'load' ? 'EC-' : 'ECDH-') + curve(details.namedCurve);
    if (/^(Ed25519|Ed448|X25519|X448)$/i.test(name)) return name[0].toUpperCase() + name.slice(1).toLowerCase();
    if (/^ML-(KEM|DSA)-\d+$/i.test(name)) return name.toUpperCase();
    if (/^SLH-DSA/i.test(name)) return name.toUpperCase().replace(/-(\d+)([SF])$/, (all, bits, kind) => `-${bits}${kind.toLowerCase()}`);
    return name;
  }

  const original = {
    createPrivateKey: crypto.createPrivateKey,
    createPublicKey: crypto.createPublicKey,
  };

  function isCryptoKey(value) {
    return value && typeof value === 'object' && value.algorithm && typeof value.extractable === 'boolean';
  }

  function keyName(key, op) {
    try {
      let candidate = key;
      if (isCryptoKey(candidate)) return subtleName(candidate.algorithm, candidate, op);
      if (candidate && typeof candidate === 'object' && !(candidate instanceof crypto.KeyObject) && !ArrayBuffer.isView(candidate) && candidate.key !== undefined) {
        candidate = candidate.key;
        if (isCryptoKey(candidate)) return subtleName(candidate.algorithm, candidate, op);
      }
      if (!(candidate instanceof crypto.KeyObject)) {
        inside += 1;
        try {
          try {
            candidate = original.createPrivateKey(key);
          } catch (error) {
            candidate = original.createPublicKey(key);
          }
        } finally {
          inside -= 1;
        }
      }
      if (candidate.type === 'secret') return null;
      return nameOf(candidate.asymmetricKeyType, candidate.asymmetricKeyDetails, op);
    } catch (error) {
      return 'unknown-key';
    }
  }

  // ---- wrapping ---------------------------------------------------------

  const plan = (op, alg, lib) => (alg ? [op, alg, lib] : null);

  function wrap(target, name, before, after) {
    const fn = target && target[name];
    if (typeof fn !== 'function' || fn.__quantumAnything) return;
    const wrapped = function (...args) {
      // Name the operation first, but report it only once the call has returned.
      // A call that throws (an unsupported algorithm, say) never happened.
      let planned = null;
      if (before) {
        try {
          planned = before.call(this, args);
        } catch (error) {
          /* ignore */
        }
      }
      inside += 1;
      let result;
      try {
        result = fn.apply(this, args);
      } finally {
        inside -= 1;
      }
      if (planned) record(planned[0], planned[1], planned[2]);
      if (after) {
        try {
          after.call(this, result, args);
        } catch (error) {
          /* ignore */
        }
      }
      return result;
    };
    Object.defineProperty(wrapped, 'name', { value: name });
    Object.defineProperty(wrapped, 'length', { value: fn.length });
    wrapped.__quantumAnything = true;
    // Node marks some callbacks (generateKeyPair, for one) with internal symbols that tell
    // util.promisify how to shape the result. Carry every symbol over, or promisify breaks.
    for (const symbol of Object.getOwnPropertySymbols(fn)) {
      try {
        Object.defineProperty(wrapped, symbol, Object.getOwnPropertyDescriptor(fn, symbol));
      } catch (error) {
        /* ignore */
      }
    }
    const custom = fn[util.promisify.custom];
    if (custom) {
      wrapped[util.promisify.custom] = function (...args) {
        let planned = null;
        if (before) {
          try {
            planned = before.call(this, args);
          } catch (error) {
            /* ignore */
          }
        }
        const result = custom.apply(this, args);
        if (planned) record(planned[0], planned[1], planned[2]);
        return result;
      };
    }
    try {
      target[name] = wrapped;
    } catch (error) {
      try {
        Object.defineProperty(target, name, { value: wrapped, configurable: true, writable: true });
      } catch (inner) {
        /* leave it alone */
      }
    }
  }

  // Key generation and loading
  wrap(crypto, 'generateKeyPairSync', (args) => plan('keygen', nameOf(args[0], args[1], 'keygen')));
  wrap(crypto, 'generateKeyPair', (args) => plan('keygen', nameOf(args[0], args[1], 'keygen')));
  const loaded = (result) => {
    if (result && result.type !== 'secret') record('load', nameOf(result.asymmetricKeyType, result.asymmetricKeyDetails, 'load'));
  };
  wrap(crypto, 'createPrivateKey', null, loaded);
  wrap(crypto, 'createPublicKey', null, loaded);

  // Signatures
  wrap(crypto, 'sign', (args) => plan('sign', keyName(args[2], 'sign')));
  wrap(crypto, 'verify', (args) => plan('verify', keyName(args[2], 'verify')));
  if (crypto.Sign) wrap(crypto.Sign.prototype, 'sign', (args) => plan('sign', keyName(args[0], 'sign')));
  if (crypto.Verify) wrap(crypto.Verify.prototype, 'verify', (args) => plan('verify', keyName(args[0], 'verify')));
  wrap(crypto, 'privateEncrypt', (args) => plan('sign', keyName(args[0], 'sign')));
  wrap(crypto, 'publicDecrypt', (args) => plan('verify', keyName(args[0], 'verify')));

  // Encryption and key encapsulation
  wrap(crypto, 'publicEncrypt', (args) => plan('encrypt', keyName(args[0], 'encrypt')));
  wrap(crypto, 'privateDecrypt', (args) => plan('decrypt', keyName(args[0], 'decrypt')));
  wrap(crypto, 'encapsulate', (args) => plan('encapsulate', keyName(args[0], 'encapsulate')));
  wrap(crypto, 'decapsulate', (args) => plan('decapsulate', keyName(args[0], 'decapsulate')));

  // Key exchange
  wrap(crypto, 'diffieHellman', (args) => plan('exchange', keyName(args[0] && args[0].privateKey, 'exchange')));
  const curves = new WeakMap();
  wrap(crypto, 'createECDH', null, (result, args) => {
    if (result) curves.set(result, args[0]);
  });
  if (crypto.ECDH) {
    wrap(crypto.ECDH.prototype, 'generateKeys', function () {
      return plan('keygen', `EC-${curve(curves.get(this))}`);
    });
    wrap(crypto.ECDH.prototype, 'computeSecret', function () {
      return plan('exchange', `ECDH-${curve(curves.get(this))}`);
    });
  }
  for (const cls of [crypto.DiffieHellman, crypto.DiffieHellmanGroup]) {
    if (!cls) continue;
    wrap(cls.prototype, 'computeSecret', function () {
      let bits = '?';
      inside += 1;
      try {
        bits = this.getPrime().length * 8;
      } catch (error) {
        /* keep ? */
      } finally {
        inside -= 1;
      }
      return plan('exchange', `DH-${bits}`);
    });
  }

  if (crypto.X509Certificate) {
    wrap(crypto.X509Certificate.prototype, 'verify', (args) => plan('verify', keyName(args[0], 'verify')));
  }

  // WebCrypto
  const subtle = crypto.webcrypto && crypto.webcrypto.subtle;
  const proto = subtle && Object.getPrototypeOf(subtle);
  if (proto) {
    const lib = 'webcrypto';
    wrap(proto, 'generateKey', (args) => plan('keygen', subtleName(args[0], null, 'keygen'), lib));
    wrap(proto, 'importKey', (args) => plan('load', subtleName(args[2], null, 'load'), lib));
    wrap(proto, 'sign', (args) => plan('sign', subtleName(args[0], args[1], 'sign'), lib));
    wrap(proto, 'verify', (args) => plan('verify', subtleName(args[0], args[1], 'verify'), lib));
    wrap(proto, 'deriveBits', (args) => plan('exchange', subtleName(args[0], args[1], 'exchange'), lib));
    wrap(proto, 'deriveKey', (args) => plan('exchange', subtleName(args[0], args[1], 'exchange'), lib));
    wrap(proto, 'encrypt', (args) => plan('encrypt', subtleName(args[0], args[1], 'encrypt'), lib));
    wrap(proto, 'decrypt', (args) => plan('decrypt', subtleName(args[0], args[1], 'decrypt'), lib));
    wrap(proto, 'wrapKey', (args) => plan('encrypt', subtleName(args[3], args[2], 'encrypt'), lib));
    wrap(proto, 'unwrapKey', (args) => plan('decrypt', subtleName(args[3], args[2], 'decrypt'), lib));
    for (const name of ['encapsulateBits', 'encapsulateKey']) {
      wrap(proto, name, (args) => plan('encapsulate', subtleName(args[0], args[1], 'encapsulate'), lib));
    }
    for (const name of ['decapsulateBits', 'decapsulateKey']) {
      wrap(proto, name, (args) => plan('decapsulate', subtleName(args[0], args[1], 'decapsulate'), lib));
    }
  }

  // TLS clients: the key exchange is known once the handshake is done, but the
  // line to report is the one that opened the connection.
  try {
    const tls = require('tls');
    const connect = tls.connect;
    if (typeof connect === 'function' && !connect.__quantumAnything) {
      const traced = function (...args) {
        let where = null;
        if (!busy && inside === 0) {
          busy = true;
          try {
            where = callers();
          } catch (error) {
            /* ignore */
          } finally {
            busy = false;
          }
        }
        const socket = connect.apply(this, args);
        if (where && socket && typeof socket.once === 'function') {
          socket.once('secureConnect', () => {
            let info = null;
            try {
              info = socket.getEphemeralKeyInfo();
            } catch (error) {
              /* not available */
            }
            let group = 'group-unknown';
            if (info && info.name) group = curve(info.name);
            else if (info && info.type === 'DH' && info.size) group = `DH-${info.size}`;
            recordAt('tls-handshake', `TLS-${group}`, 'node:tls', where[0], where[1]);
          });
        }
        return socket;
      };
      traced.__quantumAnything = true;
      tls.connect = traced;
    }
  } catch (error) {
    /* no tls */
  }

  // Make `import { sign } from 'node:crypto'` see the wrapped functions too.
  try {
    require('module').syncBuiltinESMExports();
  } catch (error) {
    /* older Node */
  }
}
