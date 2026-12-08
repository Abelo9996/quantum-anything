"""Static inventory: where does the source code mention public-key crypto?

This is the quick first look. It reads text, so it can be wrong in both
directions. `quantum-anything trace` and `quantum-anything swap` report what really runs.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from . import algorithms

SKIP_DIRS = {
    ".git", ".hg", ".svn", "node_modules", ".venv", "venv", ".tox", ".nox", "dist", "build", "target",
    "vendor", "__pycache__", ".quantum-anything", ".mypy_cache", ".pytest_cache", ".ruff_cache", "site-packages",
}
MAX_BYTES = 1_000_000

PY = (".py",)
JS = (".js", ".mjs", ".cjs", ".ts", ".mts", ".cts", ".jsx", ".tsx")
GO = (".go",)
JVM = (".java", ".kt", ".kts", ".scala")
RS = (".rs",)
C = (".c", ".h", ".cc", ".cpp", ".cxx", ".hpp")
CS = (".cs",)
RB = (".rb",)
PHP = (".php",)
CONF = (".conf", ".cnf", ".cfg", ".ini", ".yaml", ".yml", ".toml", ".json", ".env", "")
ANY = None


@dataclass(frozen=True)
class Rule:
    alg: str
    pattern: re.Pattern
    exts: tuple | None


def _rule(alg: str, pattern: str, exts) -> Rule:
    return Rule(alg, re.compile(pattern), exts)


RULES = [
    # Python
    _rule("RSA", r"\brsa\.generate_private_key\b|\bRSA\.(generate|import_key|construct)\(|\bparamiko\.RSAKey\b", PY),
    _rule("ECC", r"\bec\.(generate_private_key|ECDSA|ECDH|derive_private_key)\b|\bECC\.(generate|import_key)\(|\bparamiko\.ECDSAKey\b", PY),
    _rule("X25519", r"\bX25519(Private|Public)Key\b|\bnacl\.public\b", PY),
    _rule("Ed25519", r"\bEd25519(Private|Public)Key\b|\bnacl\.signing\b|\bparamiko\.Ed25519Key\b", PY),
    _rule("DH", r"\bdh\.generate_parameters\b|\bDHParameterNumbers\b", PY),
    _rule("DSA", r"\bdsa\.generate_private_key\b|\bDSA\.(generate|import_key)\(", PY),
    # JavaScript and TypeScript
    _rule("RSA", r"generateKeyPair(Sync)?\(\s*['\"]rsa(-pss)?['\"]|RSASSA-PKCS1-v1_5|RSA-OAEP|RSA-PSS|pki\.rsa\.", JS),
    _rule("ECC", r"generateKeyPair(Sync)?\(\s*['\"]ec['\"]|createECDH\(|name:\s*['\"]ECD(SA|H)['\"]", JS),
    _rule("X25519", r"generateKeyPair(Sync)?\(\s*['\"]x(25519|448)['\"]|name:\s*['\"]X25519['\"]", JS),
    _rule("Ed25519", r"generateKeyPair(Sync)?\(\s*['\"]ed(25519|448)['\"]|name:\s*['\"]Ed25519['\"]", JS),
    _rule("DH", r"createDiffieHellman(Group)?\(|generateKeyPair(Sync)?\(\s*['\"]dh['\"]", JS),
    # Go
    _rule("RSA", r"\brsa\.(GenerateKey|SignPKCS1v15|SignPSS|EncryptOAEP|DecryptOAEP|VerifyPKCS1v15)\b", GO),
    _rule("ECC", r"\becdsa\.(GenerateKey|Sign|Verify)\w*\b|\becdh\.P(256|384|521)\(|\belliptic\.P(256|384|521)\(", GO),
    _rule("X25519", r"\becdh\.X25519\(|\bcurve25519\.", GO),
    _rule("Ed25519", r"\bed25519\.(GenerateKey|Sign|Verify)\b", GO),
    # JVM
    _rule("RSA", r"getInstance\(\s*\"(RSA|SHA\d+with RSA|SHA\d+withRSA)[^\"]*\"", JVM),
    _rule("ECC", r"getInstance\(\s*\"(EC|ECDH|ECDSA|SHA\d+withECDSA)[^\"]*\"", JVM),
    _rule("DH", r"getInstance\(\s*\"(DH|DiffieHellman)\"", JVM),
    _rule("DSA", r"getInstance\(\s*\"(DSA|SHA\d+withDSA)\"", JVM),
    _rule("X25519", r"getInstance\(\s*\"(X25519|XDH)\"", JVM),
    _rule("Ed25519", r"getInstance\(\s*\"(Ed25519|EdDSA)\"", JVM),
    # Rust
    _rule("RSA", r"\brsa::|\bRsa(Private|Public)Key\b|signature::RSA_", RS),
    _rule("ECC", r"\b(p256|p384|k256)::|signature::ECDSA_|agreement::ECDH_", RS),
    _rule("X25519", r"\bx25519_dalek\b|agreement::X25519\b", RS),
    _rule("Ed25519", r"\bed25519_dalek\b|signature::ED25519\b", RS),
    # C and C++ (OpenSSL)
    _rule("RSA", r"\bEVP_PKEY_RSA\b|\bRSA_(generate_key|new|sign|verify|public_encrypt)\w*\b|EVP_RSA_gen\b", C),
    _rule("ECC", r"\bEVP_PKEY_EC\b|\bEC_KEY_\w+\b|\bECDSA_(sign|verify|do_sign)\b|\bECDH_compute_key\b", C),
    _rule("DH", r"\bEVP_PKEY_DH\b|\bDH_(generate|compute)_\w+\b", C),
    _rule("X25519", r"\bEVP_PKEY_X(25519|448)\b", C),
    _rule("Ed25519", r"\bEVP_PKEY_ED(25519|448)\b", C),
    # C#
    _rule("RSA", r"\bRSA\.Create\(|\bRSACryptoServiceProvider\b|\bRSACng\b", CS),
    _rule("ECC", r"\bECDsa\.Create\(|\bECDiffieHellman\.Create\(|\bECDsaCng\b", CS),
    # Ruby and PHP
    _rule("RSA", r"OpenSSL::PKey::RSA\b", RB),
    _rule("ECC", r"OpenSSL::PKey::EC\b", RB),
    _rule("DH", r"OpenSSL::PKey::DH\b", RB),
    _rule("RSA", r"OPENSSL_KEYTYPE_RSA\b|openssl_(private|public)_(en|de)crypt\(", PHP),
    _rule("ECC", r"OPENSSL_KEYTYPE_EC\b", PHP),
    _rule("X25519", r"sodium_crypto_(box|kx|scalarmult)\w*\(", PHP),
    _rule("Ed25519", r"sodium_crypto_sign\w*\(", PHP),
    # Tokens and settings, any language
    _rule("JWT RS/PS/ES", r"['\"](RS|PS|ES)(256|384|512)['\"]", ANY),
    _rule("TLS classical-only groups", r"\b(ssl_ecdh_curve|ecdhCurve|CurvePreferences)\b(?!.*(?i:mlkem|kyber))|^\s*(Groups|Curves)\s*=(?!.*(?i:mlkem|kyber))", CONF + GO + JS),
    _rule("SSH classical-only kex", r"(?i)^\s*KexAlgorithms\s+(?!.*(mlkem|sntrup))", CONF),
    _rule("private key file", r"-----BEGIN (RSA |EC |DSA )?PRIVATE KEY-----", ANY),
    # Already post-quantum
    _rule("ML-KEM", r"(?i)\bml[-_]?kem[-_]?(512|768|1024)?\b|\bkyber(512|768|1024)?\b", ANY),
    _rule("ML-DSA", r"(?i)\bml[-_]?dsa[-_]?(44|65|87)?\b|\bdilithium[235]?\b", ANY),
    _rule("SLH-DSA", r"(?i)\bslh[-_]?dsa\b|\bsphincs\+?", ANY),
    _rule("X25519MLKEM768", r"X25519MLKEM768|X25519Kyber768|SecP256r1MLKEM768|mlkem768x25519", ANY),
]

_SCAN_FAMILY = {
    "RSA": algorithms.CLASSICAL, "ECC": algorithms.CLASSICAL, "X25519": algorithms.CLASSICAL,
    "Ed25519": algorithms.CLASSICAL, "DH": algorithms.CLASSICAL, "DSA": algorithms.CLASSICAL,
    "JWT RS/PS/ES": algorithms.CLASSICAL, "TLS classical-only groups": algorithms.CLASSICAL,
    "SSH classical-only kex": algorithms.CLASSICAL, "private key file": algorithms.CLASSICAL,
    "ML-KEM": algorithms.LATTICE, "ML-DSA": algorithms.LATTICE, "SLH-DSA": algorithms.HASH,
    "X25519MLKEM768": algorithms.HYBRID,
}


@dataclass(frozen=True)
class Finding:
    alg: str
    path: str
    line: int
    text: str

    @property
    def family(self) -> str:
        return _SCAN_FAMILY.get(self.alg, algorithms.UNKNOWN)


def _files(root: Path):
    if root.is_file():
        yield root
        return
    for current, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(names):
            if name != "quantum-anything.toml":
                yield Path(current) / name


def scan(root: Path) -> list[Finding]:
    root = Path(root)
    findings = []
    for path in _files(root):
        ext = path.suffix.lower()
        rules = [rule for rule in RULES if rule.exts is None or ext in rule.exts]
        if not rules:
            continue
        try:
            if path.stat().st_size > MAX_BYTES:
                continue
            raw = path.read_bytes()
        except OSError:
            continue
        if b"\0" in raw[:4096]:
            continue
        text = raw.decode("utf-8", errors="replace")
        rel = str(path.relative_to(root)) if root.is_dir() else path.name
        for number, line in enumerate(text.splitlines(), start=1):
            if len(line) > 2000:
                continue
            for rule in rules:
                if rule.pattern.search(line):
                    shown = "(key material, not shown)" if rule.alg == "private key file" else line.strip()[:160]
                    findings.append(Finding(rule.alg, rel.replace(os.sep, "/"), number, shown))
    return findings


def scan_text(findings: list[Finding], limit: int = 8) -> str:
    if not findings:
        return "No public-key crypto found in the source text."
    lines = []
    groups: dict[str, list[Finding]] = {}
    for finding in findings:
        groups.setdefault(finding.alg, []).append(finding)
    order = [algorithms.CLASSICAL, algorithms.HYBRID, algorithms.LATTICE, algorithms.HASH]
    for fam in order:
        names = sorted(name for name, items in groups.items() if items[0].family == fam)
        if not names:
            continue
        label = "quantum-vulnerable" if fam == algorithms.CLASSICAL else "post-quantum or hybrid"
        for name in names:
            items = groups[name]
            lines.append(f"{name}: {len(items)} mention(s) in {len({f.path for f in items})} file(s) [{label}]")
            for finding in items[:limit]:
                lines.append(f"  {finding.path}:{finding.line}  {finding.text}")
            if len(items) > limit:
                lines.append(f"  ... {len(items) - limit} more (use --json for all)")
    vulnerable = [f for f in findings if f.family == algorithms.CLASSICAL]
    lines.append("")
    lines.append(
        f"{len(vulnerable)} quantum-vulnerable mention(s) in {len({f.path for f in vulnerable})} file(s). "
        "Run `quantum-anything trace -- <your test command>` to see which of them really run."
    )
    return "\n".join(lines)
