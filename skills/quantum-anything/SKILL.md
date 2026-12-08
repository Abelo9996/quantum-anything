---
name: quantum-anything
description: Make a codebase crypto-agile and prove it. Use when asked to migrate to post-quantum cryptography, to add hybrid ML-KEM or ML-DSA, to make algorithms configurable, or to check whether a migration really took effect.
---

# quantum-anything

You write the migration. `quantum-anything swap` decides whether it worked. Do not report success until it prints `AGILE`.

## Loop

1. **Look.** Run `quantum-anything scan .` and then `quantum-anything trace -- <the project's test command>`. The trace is the truth: it lists every public-key operation that ran, with file and line. If it reports nothing, the tests do not exercise the crypto code. Write tests first.
2. **Set up profiles.** Run `quantum-anything init`. Keep three profiles: what runs today, the hybrid target, and one more set. Two sets prove a rewrite. Three prove a switch.
3. **Build one seam.** Put every algorithm choice behind one module that reads one setting. Product code asks the seam for "the sealing algorithm" or "the signing algorithm" and never names one itself.
4. **Migrate one code path at a time.** After each, run `quantum-anything swap`. The "Hard-wired" table is your to-do list.
5. **Finish.** `quantum-anything swap --strict --report SWAP-REPORT.md` and attach the report.

## Rules

- Use hybrids and post-quantum primitives that the project's crypto library ships. Never write your own key combiner, KDF chain or signature wrapper.
- Everything stored or sent carries the id of the algorithm that made it. Old data must stay readable after a swap. Add a test that seals or signs under the old algorithm and opens or verifies under the new profile.
- Never touch live keys, secrets or production configuration. Never weaken a check to make the swap test pass.
- Use `[[allow]]` only for paths that must stay fixed, such as verifying old signatures. Prefer `via = "tests/file.py::test_name"` for tests that build old data on purpose. Every entry needs a reason a reviewer would accept.
- If a profile fails with "same algorithms as <baseline>", the setting is not reaching the code. Fix the wiring. Do not edit `expect`.
- If signatures or keys got larger and broke a size limit, a column width or a header budget, fix the limit and say so in the report.

## What quantum-anything cannot see

Code with no test, crypto in other processes, and libraries outside its support table (see README). It traces Python and Node.js. Say so in your report instead of implying full coverage.
