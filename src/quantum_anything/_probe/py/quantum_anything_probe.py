"""Runtime probe injected by quantum-anything into traced Python processes.

It records which public-key algorithms a process really uses, and from which
line of code. It never records keys, plaintexts, signatures or any other data.

Standard library only. Runs on Python 3.8+ because it executes inside the
project under test, not inside quantum-anything itself.
"""

import atexit
import importlib.abc
import json
import os
import re
import sys
import threading

_TRACE_DIR = os.environ.get("QUANTUM_ANYTHING_TRACE_DIR") or ""
_ROOT = os.path.realpath(os.environ.get("QUANTUM_ANYTHING_ROOT") or os.getcwd())
_HERE = os.path.dirname(os.path.abspath(__file__))

_NOT_APP_PARTS = frozenset(
    ["site-packages", "dist-packages", "node_modules", ".venv", "venv", ".tox", ".nox", ".eggs"]
)

_lock = threading.Lock()
_counts = {}
_skip_prefixes = [_HERE + os.sep]
_path_cache = {}
_busy = threading.local()


# --------------------------------------------------------------------------
# recording
# --------------------------------------------------------------------------

def _describe(filename):
    """Return (display_path, is_app) for a frame's file name."""
    hit = _path_cache.get(filename)
    if hit is not None:
        return hit
    real = os.path.realpath(filename)
    display, is_app = real, False
    if real == _ROOT or real.startswith(_ROOT + os.sep):
        rel = os.path.relpath(real, _ROOT)
        display = rel.replace(os.sep, "/")
        is_app = not (_NOT_APP_PARTS & set(rel.split(os.sep)))
    hit = (display, is_app)
    _path_cache[filename] = hit
    return hit


def _skipped(filename):
    if not filename or filename.startswith("<"):
        return True
    for prefix in _skip_prefixes:
        if filename.startswith(prefix):
            return True
    return False


_MAX_CHAIN = 16


def _callers():
    """Find the nearest caller outside the crypto library, and the chain of app frames.

    The chain runs from the innermost app frame outwards. It tells two paths
    through the same line apart, for example a product path and a test that
    builds old data on purpose.
    """
    site = None
    chain = []
    frame = sys._getframe(3)
    while frame is not None:
        code = frame.f_code
        filename = code.co_filename
        if not _skipped(filename):
            display, is_app = _describe(filename)
            here = ("%s:%d" % (display, frame.f_lineno), code.co_name)
            if site is None:
                site = here
            if is_app and len(chain) < _MAX_CHAIN:
                chain.append(here)
        frame = frame.f_back
    return site, tuple(chain)


class _Inside(object):
    """Marks the span of one traced call so that its internals are not double counted.

    A hybrid HPKE seal, for example, runs an X25519 exchange and an ML-KEM
    encapsulation internally. Only the outer operation is reported.
    """

    def __enter__(self):
        _busy.depth = getattr(_busy, "depth", 0) + 1

    def __exit__(self, *exc):
        _busy.depth -= 1
        return False


_inside = _Inside()


def record(op, alg, lib):
    if getattr(_busy, "on", False) or getattr(_busy, "depth", 0) > 0:
        return
    _busy.on = True
    try:
        site, chain = _callers()
        key = (op, alg, lib, site, chain)
        with _lock:
            seen = _counts.get(key)
            total = _counts[key] = (seen or 0) + 1
        if seen is None:
            _write(_line("event", key, 1))
        elif total & (total - 1) == 0:
            # Forked children and killed processes skip the exit hook. Checkpoint at 2, 4, 8, ... calls.
            _write(_line("count", key, total))
    except Exception:
        pass
    finally:
        _busy.on = False


def _line(kind, key, n):
    op, alg, lib, site, chain = key
    app = chain[0] if chain else None
    return {
        "t": kind,
        "runtime": "python",
        "pid": os.getpid(),
        "op": op,
        "alg": alg,
        "lib": lib,
        "site": site[0] if site else None,
        "func": site[1] if site else None,
        "app": app[0] if app else None,
        "app_func": app[1] if app else None,
        "chain": [list(frame) for frame in chain],
        "n": n,
    }


def _write(*lines):
    if not _TRACE_DIR:
        return
    try:
        path = os.path.join(_TRACE_DIR, "py-%d.jsonl" % os.getpid())
        with open(path, "a", encoding="utf-8") as handle:
            for line in lines:
                handle.write(json.dumps(line) + "\n")
    except Exception:
        pass


def _flush():
    with _lock:
        items = list(_counts.items())
    if items:
        _write(*[_line("count", key, n) for key, n in items])


def _after_fork():
    global _lock
    _lock = threading.Lock()
    _counts.clear()


# --------------------------------------------------------------------------
# algorithm names
# --------------------------------------------------------------------------

_CURVES = {"secp256r1": "P-256", "secp384r1": "P-384", "secp521r1": "P-521", "prime256v1": "P-256"}
_SUFFIX = re.compile(r"(PrivateKey|PublicKey)$")
_HYBRID = re.compile(r"^(MLKEM\d+)(X25519|X448|P\d{3})$")
_PQ = re.compile(r"^(MLKEM|MLDSA)(\d+)$")
_SLH = re.compile(r"^SLHDSA(.+)$")


def alg_of(key, op):
    """Name the algorithm of a `cryptography` key object without touching key material."""
    name = _SUFFIX.sub("", type(key).__name__)
    if name == "RSA":
        return "RSA-%d" % key.key_size
    if name in ("EC", "EllipticCurve"):
        curve = _CURVES.get(key.curve.name, key.curve.name)
        if op in ("sign", "verify"):
            return "ECDSA-" + curve
        if op == "exchange":
            return "ECDH-" + curve
        return "EC-" + curve
    if name in ("DH", "DSA"):
        return "%s-%d" % (name, key.key_size)
    match = _HYBRID.match(name)
    if match:
        curve = match.group(2)
        if curve.startswith("P") and curve[1:].isdigit():
            curve = "P-" + curve[1:]
        return "%s-%s" % (match.group(1), curve)
    match = _PQ.match(name)
    if match:
        return "ML-%s-%s" % (match.group(1)[2:], match.group(2))
    match = _SLH.match(name)
    if match:
        return "SLH-DSA-" + match.group(1)
    return name


def _hpke_alg(key):
    name = alg_of(key, "hpke")
    if name.startswith("EC-"):
        name = name[3:]
    return "HPKE-" + name


# --------------------------------------------------------------------------
# adapters
# --------------------------------------------------------------------------

_KEY_METHODS = {
    "sign": "sign",
    "verify": "verify",
    "recover_data_from_signature": "verify",
    "exchange": "exchange",
    "encrypt": "encrypt",
    "decrypt": "decrypt",
    "encapsulate": "encapsulate",
    "decapsulate": "decapsulate",
}


def _wrap_key_method(cls, attr, op):
    original = getattr(cls, attr)

    def traced(self, *args, **kwargs):
        try:
            record(op, alg_of(self, op), "cryptography")
        except Exception:
            pass
        with _inside:
            return original(self, *args, **kwargs)

    traced.__name__ = attr
    traced.__doc__ = getattr(original, "__doc__", None)
    traced.__quantum_anything__ = True
    setattr(cls, attr, traced)


def _wrap_result_method(cls, attr, op):
    original = getattr(cls, attr)
    if getattr(original, "__quantum_anything__", False):
        return

    def traced(self, *args, **kwargs):
        with _inside:
            result = original(self, *args, **kwargs)
        try:
            record(op, alg_of(result, op), "cryptography")
        except Exception:
            pass
        return result

    traced.__name__ = attr
    traced.__quantum_anything__ = True
    setattr(cls, attr, traced)


def _wrap_factory(module, attr, op):
    original = getattr(module, attr)

    def traced(*args, **kwargs):
        with _inside:
            result = original(*args, **kwargs)
        try:
            kind = type(result).__name__
            if kind.endswith(("PrivateKey", "PublicKey")):
                record(op, alg_of(result, op), "cryptography")
        except Exception:
            pass
        return result

    traced.__name__ = attr
    traced.__doc__ = getattr(original, "__doc__", None)
    traced.__quantum_anything__ = True
    setattr(module, attr, traced)


def _wrap_hpke(suite_cls):
    for attr, op in (("encrypt", "encrypt"), ("decrypt", "decrypt")):
        original = getattr(suite_cls, attr, None)
        if original is None or getattr(original, "__quantum_anything__", False):
            continue

        def traced(self, *args, _original=original, _op=op, **kwargs):
            try:
                key = args[1] if len(args) > 1 else kwargs.get("public_key", kwargs.get("private_key"))
                if key is not None:
                    record(_op, _hpke_alg(key), "cryptography")
            except Exception:
                pass
            with _inside:
                return _original(self, *args, **kwargs)

        traced.__name__ = attr
        traced.__quantum_anything__ = True
        setattr(suite_cls, attr, traced)


def _wrap_x509(module):
    for attr in dir(module):
        if not attr.startswith("create_x509_"):
            continue
        original = getattr(module, attr)
        if not callable(original) or getattr(original, "__quantum_anything__", False):
            continue

        def traced(*args, _original=original, **kwargs):
            try:
                key = args[1] if len(args) > 1 else kwargs.get("private_key")
                if key is not None:
                    record("sign", alg_of(key, "sign"), "cryptography")
            except Exception:
                pass
            with _inside:
                return _original(*args, **kwargs)

        traced.__name__ = attr
        traced.__quantum_anything__ = True
        setattr(module, attr, traced)


def patch_cryptography(rust):
    """Hook the `cryptography` package at its Rust binding layer."""
    package_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(rust.__file__))))
    _skip_prefixes.append(package_dir + os.sep)
    openssl = getattr(rust, "openssl", None)
    if openssl is None:
        return
    for sub_name in dir(openssl):
        sub = getattr(openssl, sub_name)
        if sub_name.startswith("_") or not hasattr(sub, "__dict__") or isinstance(sub, type):
            continue
        for attr in list(vars(sub)):
            value = getattr(sub, attr, None)
            if isinstance(value, type):
                if attr == "Suite" and sub_name == "hpke":
                    _wrap_hpke(value)
                elif attr.endswith("Parameters") and hasattr(value, "generate_private_key"):
                    # DH and DSA keys are made from a parameters object, not a module function.
                    try:
                        _wrap_result_method(value, "generate_private_key", "keygen")
                    except (TypeError, AttributeError):
                        pass
                elif attr.endswith(("PrivateKey", "PublicKey")):
                    for method, op in _KEY_METHODS.items():
                        current = getattr(value, method, None)
                        if current is not None and not getattr(current, "__quantum_anything__", False):
                            try:
                                _wrap_key_method(value, method, op)
                            except (TypeError, AttributeError):
                                pass
            elif callable(value) and not getattr(value, "__quantum_anything__", False):
                if attr.startswith("generate") and "parameters" not in attr:
                    _wrap_factory(sub, attr, "keygen")
                elif attr.startswith(("load_", "from_", "derive_private_key")) and "parameters" not in attr:
                    _wrap_factory(sub, attr, "load")
    x509 = getattr(rust, "x509", None)
    if x509 is not None:
        _wrap_x509(x509)


def patch_ssl(ssl):
    """Record the key exchange group of every completed TLS handshake."""
    _skip_prefixes.append(os.path.abspath(ssl.__file__))

    def wrap(cls):
        original = cls.do_handshake
        if getattr(original, "__quantum_anything__", False):
            return

        def do_handshake(self, *args, **kwargs):
            result = original(self, *args, **kwargs)
            try:
                group = None
                getter = getattr(self, "group", None)
                if getter is not None:
                    group = getter()
                record("tls-handshake", "TLS-" + (group or "group-unknown"), "ssl")
            except Exception:
                pass
            return result

        do_handshake.__quantum_anything__ = True
        cls.do_handshake = do_handshake

    wrap(ssl.SSLSocket)
    wrap(ssl.SSLObject)


def _wrap_plain(cls, attr, op, alg, lib):
    """Wrap a method or classmethod of an ordinary Python class with a fixed algorithm name."""
    raw = cls.__dict__.get(attr)
    if raw is None:
        return
    is_class = isinstance(raw, classmethod)
    function = raw.__func__ if is_class else raw
    if not callable(function) or getattr(function, "__quantum_anything__", False):
        return

    def traced(*args, **kwargs):
        record(op, alg, lib)
        with _inside:
            return function(*args, **kwargs)

    traced.__name__ = attr
    traced.__doc__ = getattr(function, "__doc__", None)
    traced.__quantum_anything__ = True
    setattr(cls, attr, classmethod(traced) if is_class else traced)


def _skip_package(module):
    _skip_prefixes.append(os.path.dirname(os.path.abspath(module.__file__)) + os.sep)


def patch_nacl_public(module):
    """PyNaCl boxes: X25519 key agreement."""
    _skip_package(module)
    _wrap_plain(module.PrivateKey, "generate", "keygen", "X25519", "pynacl")
    _wrap_plain(module.Box, "__init__", "exchange", "X25519", "pynacl")
    _wrap_plain(module.SealedBox, "encrypt", "encrypt", "X25519", "pynacl")
    _wrap_plain(module.SealedBox, "decrypt", "decrypt", "X25519", "pynacl")


def patch_nacl_signing(module):
    """PyNaCl signatures: Ed25519."""
    _skip_package(module)
    _wrap_plain(module.SigningKey, "generate", "keygen", "Ed25519", "pynacl")
    _wrap_plain(module.SigningKey, "sign", "sign", "Ed25519", "pynacl")
    _wrap_plain(module.VerifyKey, "verify", "verify", "Ed25519", "pynacl")


# --------------------------------------------------------------------------
# import hook: patch a module right after it finishes loading
# --------------------------------------------------------------------------

class _Loader(object):
    def __init__(self, loader, callback):
        self._qa_loader = loader
        self._qa_callback = callback

    def __getattr__(self, name):
        return getattr(self._qa_loader, name)

    def create_module(self, spec):
        return self._qa_loader.create_module(spec)

    def exec_module(self, module):
        self._qa_loader.exec_module(module)
        try:
            spec = getattr(module, "__spec__", None)
            if spec is not None and spec.loader is self:
                spec.loader = self._qa_loader
            if getattr(module, "__loader__", None) is self:
                module.__loader__ = self._qa_loader
        except Exception:
            pass
        try:
            self._qa_callback(module)
        except Exception:
            pass


class _PostImport(importlib.abc.MetaPathFinder):
    def __init__(self, hooks):
        self.hooks = dict(hooks)

    def find_spec(self, fullname, path=None, target=None):
        callback = self.hooks.get(fullname)
        if callback is None:
            return None
        del self.hooks[fullname]
        for finder in sys.meta_path:
            if finder is self:
                continue
            find = getattr(finder, "find_spec", None)
            if find is None:
                continue
            spec = find(fullname, path, target)
            if spec is not None:
                break
        else:
            return None
        if spec.loader is not None and hasattr(spec.loader, "exec_module"):
            spec.loader = _Loader(spec.loader, callback)
        return spec


_HOOKS = {
    "cryptography.hazmat.bindings._rust": patch_cryptography,
    "ssl": patch_ssl,
    "nacl.public": patch_nacl_public,
    "nacl.signing": patch_nacl_signing,
}


def install():
    if not _TRACE_DIR or getattr(sys, "_quantum_anything_probe", False):
        return
    sys._quantum_anything_probe = True
    pending = {}
    for name, callback in _HOOKS.items():
        module = sys.modules.get(name)
        if module is not None:
            try:
                callback(module)
            except Exception:
                pass
        else:
            pending[name] = callback
    if pending:
        sys.meta_path.insert(0, _PostImport(pending))
    atexit.register(_flush)
    if hasattr(os, "register_at_fork"):
        os.register_at_fork(after_in_child=_after_fork)
