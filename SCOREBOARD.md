# Post-quantum scoreboard for Python packages

**10 of 33** widely downloaded Python packages ran a post-quantum algorithm in their own test suite.

Of 42 package records in this build, 33 had a qualifying test run that exercised a classical or post-quantum public-key algorithm. These packages form the headline denominator. A traced or partially timed-out run qualifies when at least one test passed and the number of passes is at least the total of failures and errors. Each record below links to the saved measurement.

Every package here is among the most downloaded on PyPI and depends on the `cryptography` library. For each one, quantum-anything cloned the project, installed it, ran its tests with a probe attached, and counted the public-key operations that really executed.

Measured 2026-12-08 UTC. Reproduce it with the `scoreboard` workflow in this repository.
GitHub Actions recorded these results in [run 48020445452](https://github.com/Abelo9996/quantum-anything/actions/runs/48020445452).

## What this is and is not

- It reports what each project's tests executed at the commit shown.
- It is **not a security rating**. A package can support post-quantum algorithms without testing them, can leave the choice to its users, or can have no reason to use public-key cryptography in the first place.
- "Classical only" means the probe observed classical public-key operations and identified no post-quantum calls. Often that is because no standard exists yet for what the package does.
- Only operations made through the `cryptography` library and Python's `ssl` module are seen.

## Ran post-quantum algorithms

| package | PyPI rank | commit | tests | public-key calls | call sites | post-quantum calls | algorithms |
|---|---|---|---|---|---|---|---|
| [dnspython](https://github.com/rthalley/dnspython) ([record](scoreboard/results/dnspython.json)) | 117 | `8b9dc46` | 126 passed, 4 skipped, 27 subtests passed | 394 | 51 | 29 | ML-DSA-44 |
| [paramiko](https://github.com/paramiko/paramiko) ([record](scoreboard/results/paramiko.json)) | 287 | `e930732` | 551 passed, 18 skipped, 3 warnings, 13 subtests passed | 2,743 | 33 | 749 | ML-KEM-768 |
| [jwcrypto](https://github.com/latchset/jwcrypto) ([record](scoreboard/results/jwcrypto.json)) | 892 | `e3a89d5` | 185 passed | 321 | 32 | 114 | ML-DSA-44, ML-DSA-65, ML-DSA-87 |
| [asyncssh](https://github.com/ronf/asyncssh) ([record](scoreboard/results/asyncssh.json)) | 947 | `ab30aef` | 13 passed, 2 skipped, 106 subtests passed | 426 | 22 | 22 | ML-KEM-1024, ML-KEM-768 |
| [twisted](https://github.com/twisted/twisted) ([record](scoreboard/results/twisted.json)) | 1068 | `d0d9334` | 2 failed, 1084 passed, 23 skipped, 2953 warnings | 2,175 | 46 | 21 | ML-KEM-768 |
| [webauthn](https://github.com/duo-labs/py_webauthn) ([record](scoreboard/results/webauthn.json)) | 1107 | `c9ba2b7` | 200 passed, 3 subtests passed | 33 | 9 | 6 | ML-DSA-44, ML-DSA-65, ML-DSA-87 |
| [aioquic](https://github.com/aiortc/aioquic) ([record](scoreboard/results/aioquic.json)) | 1746 | `41bffc5` | 953 passed, 397 subtests passed | 6,786 | 39 | 465 | ML-KEM-768 |
| [mitmproxy](https://github.com/mitmproxy/mitmproxy) ([record](scoreboard/results/mitmproxy.json)) | 1961 | `ea51194` | 92 passed, 2 warnings | 201 | 14 | 16 | ML-KEM-768 |
| [securesystemslib](https://github.com/secure-systems-lab/securesystemslib) ([record](scoreboard/results/securesystemslib.json)) | 2093 | `5643e08` | 96 passed, 4 skipped, 12 warnings, 30 subtests passed | 512 | 26 | 77 | ML-DSA-44, ML-DSA-65, ML-DSA-87 |
| [signxml](https://github.com/XML-Security/signxml) ([record](scoreboard/results/signxml.json)) | 2195 | `2786396` | 2 passed, 22 skipped, 55 subtests passed | 48 | 5 | 7 | ML-DSA-44, ML-DSA-65, ML-DSA-87 |

## Classical only

| package | PyPI rank | commit | tests | public-key calls | call sites |
|---|---|---|---|---|---|
| [pyjwt](https://github.com/jpadilla/pyjwt) ([record](scoreboard/results/pyjwt.json)) | 35 | `0d231bf` | 473 passed, 4 skipped | 191 | 30 |
| [google-auth](https://github.com/googleapis/google-cloud-python) ([record](scoreboard/results/google-auth.json)) | 81 | `dfe0856b` | 2407 passed, 2 skipped, 113 warnings | 598 | 23 |
| [oauthlib](https://github.com/oauthlib/oauthlib) ([record](scoreboard/results/oauthlib.json)) | 132 | `179287a` | 900 passed, 2 skipped, 10 warnings, 39 subtests passed | 119 | 9 |
| [pyopenssl](https://github.com/pyca/pyopenssl) ([record](scoreboard/results/pyopenssl.json)) | 191 | `edd41a0` | 435 passed, 490 warnings | 77 | 16 |
| [authlib](https://github.com/authlib/authlib) ([record](scoreboard/results/authlib.json)) | 218 | `463ff2b` | 910 passed, 2 skipped, 1 warning | 1,318 | 73 |
| [joserfc](https://github.com/authlib/joserfc) ([record](scoreboard/results/joserfc.json)) | 234 | `e65b379` | 327 passed, 91 subtests passed | 1,215 | 24 |
| [python-jose](https://github.com/mpdavis/python-jose) ([record](scoreboard/results/python-jose.json)) | 663 | `018b310` | 1 failed, 457 passed, 12 skipped, 6 warnings | 403 | 11 |
| [simple-salesforce](https://github.com/simple-salesforce/simple-salesforce) ([record](scoreboard/results/simple-salesforce.json)) | 850 | `6b81ffd` | 204 passed, 24 skipped, 117 subtests passed | 10 | 1 |
| [firebase-admin](https://github.com/firebase/firebase-admin-python) ([record](scoreboard/results/firebase-admin.json)) | 886 | `8fe9cb9` | 4141 passed, 249 warnings | 164 | 11 |
| [pyspnego](https://github.com/jborean93/pyspnego) ([record](scoreboard/results/pyspnego.json)) | 973 | `39156bf` | 607 passed, 96 skipped | 86 | 3 |
| [py-vapid](https://github.com/mozilla-services/vapid) ([record](scoreboard/results/py-vapid.json)) | 1007 | `e6a361e` | 18 passed | 31 | 8 |
| [pywebpush](https://github.com/web-push-libs/pywebpush) ([record](scoreboard/results/pywebpush.json)) | 1043 | `c682edc` | 42 passed | 128 | 14 |
| [http-ece](https://github.com/martinthomson/encrypted-content-encoding) ([record](scoreboard/results/http-ece.json)) | 1176 | `b4e6712` | 17 passed, 2 skipped | 21 | 3 |
| [cloud-sql-python-connector](https://github.com/GoogleCloudPlatform/cloud-sql-python-connector) ([record](scoreboard/results/cloud-sql-python-connector.json)) | 1244 | `b26e308` | 294 passed, 2 warnings | 446 | 28 |
| [apprise](https://github.com/caronc/apprise) ([record](scoreboard/results/apprise.json)) | 1290 | `1b1b35e` | 5083 passed, 32 skipped | 2,624 | 116 |
| [auth0-python](https://github.com/auth0/auth0-python) ([record](scoreboard/results/auth0-python.json)) | 1415 | `301b861` | 725 passed, 4 skipped, 19 warnings | 23 | 3 |
| [standardwebhooks](https://github.com/standard-webhooks/standard-webhooks) ([record](scoreboard/results/standardwebhooks.json)) | 1416 | `d897a9f` | 90 passed | 75 | 8 |
| [djangorestframework-simplejwt](https://github.com/jazzband/djangorestframework-simplejwt) ([record](scoreboard/results/djangorestframework-simplejwt.json)) | 1430 | `4949330` | 192 passed, 153 warnings, 30 subtests passed | 123 | 16 |
| [fastapi-sso](https://github.com/tomasvotava/fastapi-sso) ([record](scoreboard/results/fastapi-sso.json)) | 1605 | `d5ed5ec` | 301 passed, 7 warnings | 27 | 5 |
| [social-auth-core](https://github.com/python-social-auth/social-core) ([record](scoreboard/results/social-auth-core.json)) | 1784 | `7f84bc0` | 2766 passed, 206 skipped, 28 warnings, 2726 subtests passed | 1,733 | 42 |
| [flask-jwt-extended](https://github.com/vimalloc/flask-jwt-extended) ([record](scoreboard/results/flask-jwt-extended.json)) | 1901 | `353551c` | 184 passed, 1 skipped | 4 | 2 |
| [sigstore](https://github.com/sigstore/sigstore-python) ([record](scoreboard/results/sigstore.json)) | 2270 | `c98a5c4` | 212 passed, 19 skipped, 2 xpassed, 22 warnings | 773 | 42 |
| [jwt](https://github.com/GehirnInc/python-jwt) ([record](scoreboard/results/jwt.json)) | 2492 | `81312b5` | 48 passed, 323 warnings | 33 | 4 |

## No public-key operations seen

These depend on `cryptography`, but their tests made no public-key call that the probe can see (for example they only hash, or only encrypt with shared keys).

[pdfminer-six](https://github.com/pdfminer/pdfminer.six) ([record](scoreboard/results/pdfminer-six.json)), [adal](https://github.com/AzureAD/azure-activedirectory-library-for-python) ([record](scoreboard/results/adal.json)), [msoffcrypto-tool](https://github.com/nolze/msoffcrypto-tool) ([record](scoreboard/results/msoffcrypto-tool.json)), [service-identity](https://github.com/pyca/service-identity) ([record](scoreboard/results/service-identity.json)), [smbprotocol](https://github.com/jborean93/smbprotocol) ([record](scoreboard/results/smbprotocol.json))

## TLS connections only

Their tests opened TLS connections and made no other public-key call. Python 3.13 does not expose which key exchange a connection used, so these are not counted either way.

[proxy-py](https://github.com/abhinavsingh/proxy.py) ([record](scoreboard/results/proxy-py.json))

## Not measured

These runs ended before a trace was available or their test results fell below the inclusion threshold above. The records retain any calls observed.

| package | PyPI rank | what happened |
|---|---|---|
| [msal](https://github.com/AzureAD/microsoft-authentication-library-for-python) ([record](scoreboard/results/msal.json)) | 195 | its tests did not run cleanly here: 1 skipped, 4 errors |
| [sendgrid](https://github.com/sendgrid/sendgrid-python) ([record](scoreboard/results/sendgrid.json)) | 782 | its tests did not run cleanly here: 232 failed, 116 passed, 87 warnings |
| [django-anymail](https://github.com/anymail/django-anymail) ([record](scoreboard/results/django-anymail.json)) | 2191 | its tests did not run cleanly here: 71 skipped, 20 warnings, 1383 errors |
