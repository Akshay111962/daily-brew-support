# Daily Brew final release assessment

Verified 12 December 2026 in India Standard Time. Source `prompt14-container-security-remediation` at `fbb4793dde32e30df6188f9e0d30be3fabbf1bad`. Target `prompt15-final-release-verification`.

| Decision | Status | Basis |
| --- | --- | --- |
| Assignment submission | **READY for the supplied requirements** | Part B and C artifacts are present and reviewable. The standalone original handout was unavailable, so separate submission rules remain unverified. |
| Controlled demonstration | **READY** | Exact container, isolated Redis and SQLite volumes, loopback TLS, browser staff workflow, and two live Groq questions verified. Apply the stop timeout in the runbook. |
| Production release | **NOT READY** | Scout copyleft and attestation-policy gates remain open. The release owner needs an approved distribution and provenance plan. |

[Assignment audit](assignment-requirements-checklist.md) · [Demo](demo-walkthrough.md) · [Production procedure](production-deployment.md)

## Artifact and security evidence

| Item | Verified result |
| --- | --- |
| Candidate | `daily-brew:prompt14-candidate`, no rebuild |
| OCI index | `sha256:03debaf31da1911ee9ca4bda5f1abd519a7a7a2c8065f85f5a576c52a9626d08` |
| Runtime manifest | `sha256:dd105337180385aaf2d53ac1cd7c9051d36ab7053f7170af150902281a87c949` |
| Runtime size | 59,021,864 bytes, linux/amd64, Python 3.13.18, UID/GID 10001 |
| Fresh Scout 1.24.0 CVE scan | 0 Critical, 1 High, 1 Medium, 27 Low, 0 fixable. Advisory IDs match Prompt 14. [All 29 findings](final-image-findings.csv) |
| Default Scout policy | 5/7, B (78%). Copyleft and attestation recognition failed. [License disposition](third-party-license-review.md) |
| OCI attestations | SPDX SBOM and SLSA provenance v1 are stored locally and name the exact runtime manifest as their subject. The SPDX document has 108 package entries. Both statements and the config passed the configured-secret check. |
| Provenance trust | Recorded input digests cover the pinned Python, Node, uv and Dockerfile frontend. The attestation does not contain a source-revision field. Release source tree attribution is recorded separately. No signature or trusted builder identity was established. |
| Scout recognition | Local policy reports both predicates missing. `docker scout attestation list local://daily-brew:prompt14-candidate` returned “No attestations found.” The archive policy invocation did not evaluate the archive. Direct OCI archive inspection verifies both predicates and their association with the runtime manifest. Registry-based verification needs an authorized destination and separate approval. |

The retained High finding, CVE-2026-148636, refers to Perl's CPAN YAML parser. The installed Perl source package version is `5.40.1-6+deb13u1`, and the runtime's `perl-base` package lacks the affected module. The service exposes no Perl execution path. Keep the finding **under investigation** pending a reviewed applicability decision. The Medium finding, CVE-2025-45582, affects GNU tar. The image ships `1.35+dfsg-3.1`, and Daily Brew has no untrusted archive extraction workflow. Keep the affected package on the report. Scout reports no fix for either in this suite. Retain the OS packages and use non-root/read-only execution and controlled inputs. This report applies no VEX suppression. [Perl advisory](https://security-tracker.debian.org/tracker/CVE-2026-148636) · [Tar advisory](https://security-tracker.debian.org/tracker/CVE-2025-45582)

## Docker rehearsal

The verified app ran as UID/GID 10001 with a read-only root, read-only test certificates, dropped capabilities, no-new-privileges, a writable SQLite named volume, and resource limits. Two app containers shared the private Redis service in the test network. Only one application listener was published, at `127.0.0.1:8447`, with TLS terminated directly by Uvicorn. Redis was not published. Uvicorn's forwarded-header trust remained disabled. The separate live-provider smoke used a disposable container and synthetic questions on loopback.

- **Application and staff.** Docker reported healthy. `/health` and `/ready` returned 200 when dependencies were configured. Storefront, assets and `/staff` loaded. Unauthorized staff was rejected. Phone, order ID and AWB search, ticket paging, flags and draft save passed.
- **SQLite.** Imported 1,000 synthetic orders and 120 tickets into a dedicated volume. After app container recreation the unsent draft and records remained available. The online backup and restore returned 1,000 orders, 120 tickets and one draft. The restored repository returned the known order and saved draft, and checks covered WAL mode, integrity, foreign keys and UID/GID 10001.
- **Redis.** Authenticated Redis 7.4.12 used the official index `sha256:7f7d30b7fdd09467bac58198a1f166dd69789d348d4fe859cccb20e0cf287fbe`. Unauthenticated access was rejected. The session worked through the peer app. Two independent Redis clients accepted exactly 12 of 80 competing quota operations. A short-lived fixture expired. With Redis stopped, liveness stayed 200 and both readiness and staff data access returned 503. AOF restart recovered the session. Logout replay was rejected.
- **TLS and shutdown.** The Chromium HTTPS test passed Secure, HttpOnly, Strict SameSite cookie scope, CSRF, origin, browser storage, logout replay, 429 and Retry-After checks. An initial stop with an open TLS connection hit the eight-second deadline and exited 137. With a five-second Uvicorn drain and a fifteen-second Docker grace, the next stop finished cleanly in 6.06 seconds and the recreated app passed. Use that runtime configuration for deployment. Scoped fixture log checks found no credential values or draft content.
- **Live Groq.** Two questions, both HTTP 200, retrieval SUPPORTED and verification PASS. Serving returned the documented options in **475.01 ms** provider time with 469 input and 137 output tokens. Damaged delivery asked for the order number and damage description and offered review of return or refund options. It used the existing correction step and took **5,908.92 ms** provider time with 1,131 input and 431 output tokens. No smoke request was retried.

## Bounded local measurements

First healthy startup took **6.67 s** including Docker launch and health polling. Recreation took **6.62 s**. The one-shot Docker stats snapshot showed app **53.81 MiB / 512 MiB** and **0.31% CPU**, and Redis **3.70 MiB / 192 MiB** and **1.12% CPU**. These CPU samples do not represent sustained throughput.

| HTTPS probe, 20 samples each | Mean ms | Median ms | P95 ms |
| --- | ---: | ---: | ---: |
| Health | 5.74 | 5.23 | 9.03 |
| Readiness | 6.38 | 6.13 | 8.95 |
| Order search | 8.90 | 8.88 | 10.73 |
| Ticket page | 14.43 | 12.56 | 23.98 |

SQLite remains single-host with a shared local volume and serialized writes. PostgreSQL is the future path for independently deployed writers. Redis shares session and quota state. Staff still use a shared credential without individual accounts or a named audit trail.

## Regression and handoff

171 Python, three Vitest, seven mock-backed Playwright and one container HTTPS Playwright test passed. Two narrow staff viewport cases were intentionally skipped. Ruff, ESLint, Prettier, TypeScript and the production frontend build passed. Python and npm audits reported zero known advisories in their respective dependency results. Staged-file and credential checks protect Git from local database files, backups, logs and OCI evidence. No image was distributed and no external deployment was performed.

The release owner and licensing reviewer must approve distribution obligations and the exact-source process. The infrastructure/security owner must confirm trusted provenance and Scout policy on the promoted digest. Review the remaining Debian High finding and document its accepted handling before production approval.
