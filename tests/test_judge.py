from pathlib import Path

from quantum_anything.config import Allow, Config, Profile
from quantum_anything.swap import judge
from quantum_anything.trace import Event, Run


def ev(op, alg, where, func="f", test="tests/test_app.py:5", test_func="test_it", n=1):
    chain = ((where, func), (test, test_func))
    return Event(op=op, alg=alg, lib="cryptography", runtime="python", site=where, func=func, app=where, app_func=func, chain=chain, n=n)


def run(events, exit_code=0):
    return Run(command=["pytest"], exit_code=exit_code, seconds=0.1, events=list(events))


def config(*profiles, allow=()):
    return Config(root=Path("."), command=["pytest"], profiles=list(profiles), allow=list(allow))


def test_agile_when_every_path_changes():
    cfg = config(Profile("classical"), Profile("hybrid", expect=["ML-DSA-*"], forbid=["Ed25519"]))
    result = judge(cfg, [run([ev("sign", "Ed25519", "app/sign.py:9")]), run([ev("sign", "ML-DSA-65", "app/sign.py:9")])])
    assert result.agile
    assert result.swapped_paths == 1
    assert result.reasons() == []


def test_switch_that_changes_nothing_fails():
    cfg = config(Profile("classical"), Profile("hybrid"))
    same = [ev("sign", "Ed25519", "app/sign.py:9")]
    result = judge(cfg, [run(same), run(same)])
    assert not result.agile
    assert result.profiles[1].same_as_baseline
    assert [p.alg for p in result.hard_wired] == ["Ed25519"]


def test_one_hard_wired_path_among_agile_ones_is_found():
    cfg = config(Profile("classical"), Profile("hybrid"))
    result = judge(
        cfg,
        [
            run([ev("sign", "Ed25519", "app/sign.py:9"), ev("verify", "RSA-2048", "app/license.py:4")]),
            run([ev("sign", "ML-DSA-65", "app/sign.py:9"), ev("verify", "RSA-2048", "app/license.py:4")]),
        ],
    )
    assert not result.agile
    assert [(p.where, p.alg) for p in result.hard_wired] == [("app/license.py:4", "RSA-2048")]


def test_same_line_reached_two_ways_is_judged_per_path():
    # One line seals notes. The product path follows the profile. A second test
    # always asks for the old algorithm. Only the second path is pinned.
    product = dict(test="tests/test_app.py:5", test_func="test_round_trip")
    old_data = dict(test="tests/test_app.py:20", test_func="test_old_notes_open")
    cfg = config(Profile("classical"), Profile("hybrid"))
    result = judge(
        cfg,
        [
            run([ev("encrypt", "HPKE-X25519", "app/seal.py:15", **product), ev("encrypt", "HPKE-X25519", "app/seal.py:15", **old_data)]),
            run([ev("encrypt", "HPKE-MLKEM768-X25519", "app/seal.py:15", **product), ev("encrypt", "HPKE-X25519", "app/seal.py:15", **old_data)]),
        ],
    )
    assert [p.origin for p in result.hard_wired] == ["tests/test_app.py::test_old_notes_open"]


def test_allow_by_via_needs_a_matching_frame():
    old_data = dict(test="tests/test_app.py:20", test_func="test_old_notes_open")
    events = [ev("encrypt", "HPKE-X25519", "app/seal.py:15", **old_data)]
    changing = [[ev("sign", "Ed25519", "app/sign.py:9")], [ev("sign", "ML-DSA-65", "app/sign.py:9")]]
    allow = [Allow(via="tests/test_app.py::test_old_notes_open", alg="HPKE-*", reason="old data on purpose")]
    cfg = config(Profile("classical"), Profile("hybrid"), allow=allow)
    result = judge(cfg, [run(events + changing[0]), run(events + changing[1])])
    assert result.agile
    assert [p.allowed for p in result.allowed] == ["old data on purpose"]

    wrong = [Allow(via="tests/test_app.py::test_something_else", alg="HPKE-*", reason="nope")]
    cfg = config(Profile("classical"), Profile("hybrid"), allow=wrong)
    assert not judge(cfg, [run(events + changing[0]), run(events + changing[1])]).agile


def test_pinned_post_quantum_path_only_fails_in_strict_mode():
    cfg = config(Profile("a"), Profile("b"))
    runs = [
        run([ev("sign", "ML-DSA-65", "app/sign.py:9"), ev("encrypt", "HPKE-X25519", "app/seal.py:3")]),
        run([ev("sign", "ML-DSA-65", "app/sign.py:9"), ev("encrypt", "HPKE-MLKEM768-X25519", "app/seal.py:3")]),
    ]
    assert judge(cfg, runs).agile
    strict = judge(cfg, runs, strict=True)
    assert not strict.agile
    assert [p.alg for p in strict.never_swapped] == ["ML-DSA-65"]


def test_failing_tests_fail_the_swap():
    cfg = config(Profile("classical"), Profile("hybrid"))
    result = judge(cfg, [run([ev("sign", "Ed25519", "a.py:1")]), run([ev("sign", "ML-DSA-65", "a.py:1")], exit_code=1)])
    assert not result.agile
    assert any("exited with code 1" in reason for reason in result.reasons())


def test_no_evidence_is_never_a_pass():
    cfg = config(Profile("classical"), Profile("hybrid"))
    result = judge(cfg, [run([]), run([])])
    assert result.no_evidence and not result.agile
    assert "nothing to judge" in result.reasons()[0]


def test_expect_and_forbid():
    cfg = config(Profile("classical"), Profile("hybrid", expect=["ML-KEM-*"], forbid=["RSA-*"]))
    result = judge(
        cfg,
        [run([ev("sign", "Ed25519", "a.py:1")]), run([ev("sign", "ML-DSA-65", "a.py:1"), ev("verify", "RSA-2048", "b.py:2")])],
    )
    hybrid = result.profiles[1]
    assert hybrid.missing == ["ML-KEM-*"]
    assert [e.alg for e in hybrid.forbidden] == ["RSA-2048"]
    assert not result.agile


def test_a_third_profile_that_repeats_the_second_fails():
    cfg = config(Profile("classical"), Profile("hybrid"), Profile("high"))
    rsa = [ev("sign", "RSA-2048", "app/sign.py:9")]
    ed = [ev("sign", "Ed25519", "app/sign.py:9")]
    result = judge(cfg, [run(rsa), run(ed), run(ed)])
    assert not result.agile
    assert result.profiles[2].same_as == "hybrid"
    assert any("high: same algorithms as hybrid" in reason for reason in result.reasons())


def test_unknown_algorithms_are_not_counted_as_changed_paths():
    cfg = config(Profile("classical"), Profile("hybrid"))
    tls = ev("tls-handshake", "TLS-group-unknown", "app/net.py:3")
    result = judge(cfg, [run([ev("sign", "Ed25519", "app/sign.py:9"), tls]), run([ev("sign", "ML-DSA-65", "app/sign.py:9"), tls])])
    assert result.agile and result.swapped_paths == 1


def test_a_command_that_cannot_start_says_so_first():
    cfg = config(Profile("classical"), Profile("hybrid"))
    result = judge(cfg, [run([], exit_code=127), run([], exit_code=127)])
    assert "exited with code 127" in result.reasons()[0]


def test_a_failed_profile_says_why(tmp_path):
    log = tmp_path / "output.log"
    log.write_text("not ok 1 - a note makes the round trip\n  error: \"The argument 'type' must be a supported key type. Received 'ml-kem-768'\"\n  code: 'ERR_INVALID_ARG_VALUE'\n", encoding="utf-8")
    failing = Run(command=["node", "--test"], exit_code=1, seconds=0.1, events=[ev("keygen", "X25519", "a.js:1")], log=log)
    cfg = config(Profile("classical"), Profile("pq"))
    result = judge(cfg, [run([ev("keygen", "X25519", "a.js:1")]), failing])
    reason = next(r for r in result.reasons() if "exited with code 1" in r)
    assert "Received 'ml-kem-768'" in reason and "output.log" in reason


def test_first_error_line_reads_pytest_and_missing_commands(tmp_path):
    from quantum_anything.trace import first_error_line

    log = tmp_path / "output.log"
    log.write_text("collected 3 items\n\n    def test_x():\nE   cryptography.exceptions.UnsupportedAlgorithm: ML-KEM is not supported\n", encoding="utf-8")
    assert first_error_line(log) == "E cryptography.exceptions.UnsupportedAlgorithm: ML-KEM is not supported"
    log.write_text("quantum-anything: command not found: npm\n", encoding="utf-8")
    assert "command not found: npm" in first_error_line(log)
    log.write_text("3 passed\n", encoding="utf-8")
    assert first_error_line(log) == "" and first_error_line(None) == ""
