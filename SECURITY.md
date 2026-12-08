# Security

## What the probes record

The probes run inside your test process. They record algorithm names, operation names, file names, line numbers and function names. They never read or store keys, messages, signatures, passwords or any other data that passes through a cryptographic call. If you find a case where data does end up in a trace file, treat it as a vulnerability and report it as described below.

Trace files are written under `.quantum-anything/` in your project. Paths outside your project appear as absolute paths, so look before you share a trace.

## What this tool is not

quantum-anything checks that your code can change algorithms. It does not judge whether a cryptographic construction is secure, and a passing swap test is not a security audit.

## Reporting a vulnerability

Please use GitHub's private reporting: the "Report a vulnerability" button under the Security tab of this repository. Do not open a public issue for a vulnerability.
