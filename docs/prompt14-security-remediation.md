# Prompt 14 container security remediation

Source `prompt13-deployment-verification` at `5d21e8dbcfb5963e0fbace5f7e1eb4fbedc158dd`. Target `prompt14-container-security-remediation`. Validation ran on 12 December 2026 in India Standard Time.

## Build decision and measured comparison

Both official Debian variants built successfully in sequence and ran Python 3.13.18. Scout 1.24.0 scanned the original and both variants on linux/amd64. Counts below use Critical, High, Medium and Low SARIF records. The original also produced 42 Unspecified records, largely from the shipped uv binary and related inventory. The final scan has no Unspecified records. Results are image-level snapshots and advisories can change.

| Local image | Critical | High | Medium | Low | Total at comparable severities | High with a fix |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Prompt 13 Bookworm | 0 | 22 | 22 | 52 | 96 | 11 |
| Refreshed Bookworm comparison | 0 | 11 | 14 | 49 | 74 | 0 |
| Trixie comparison | 0 | 1 | 1 | 29 | 31 | 0 |
| Final Trixie candidate | 0 | 1 | 1 | 27 | 29 | 0 |

The final candidate has no fixable finding in the four comparable severities and removes 21 High findings from the original scan. Choose the official Trixie base for its lower remaining exposure and working runtime. The image inspection size fell from 68,708,568 to 59,021,864 bytes, a 14.1% decrease. Docker Desktop content size, which includes the candidate's attestations, fell from 68.7 MB to 61.2 MB. All comparison images remain local.

## Package provenance and targeted updates

The original application venv contained 19 locked production distributions. Scout located msgpack 1.1.2, urllib3 2.7.0, and setuptools 70.3.0 in system pip's vendored inventory. The candidate removes system pip and its ensurepip bootstrap wheel from the merged runtime filesystem, and mounts uv only during the build. The original upstream base layers can still contain whiteouted pip bytes. The application distribution set and uv.lock need no changes. The runtime uses a pinned official Python image and receives only targeted upgrades from signed Debian repositories. Node and uv build inputs are pinned too.

| Runtime component | Original Bookworm | Final Trixie |
| --- | --- | --- |
| glibc | 2.36-9+deb12u14 | 2.41-12+deb13u6 |
| OpenSSL | 3.0.22-1~deb12u2 | 3.5.10-1~deb13u1 |
| SQLite | 3.40.1-2+deb12u2 | 3.46.1-7+deb13u2 |
| PAM | 1.5.2-6+deb12u2 | 1.7.0-5 |
| util-linux | 2.38.1-5+deb12u3 | 2.41.5-0+deb13u1 |
| zlib | 1:1.2.13.dfsg-1 | 1:1.3.dfsg+really1.3.1-1+deb13u1 |

The final rebuild also installed shadow's passwd update 1:4.17.4-2+deb13u1 and libzstd1 1.5.7+dfsg-1+deb13u1, removing the two known fixable Low findings from the first Trixie scan. Apt lists are removed in the same layer.

## Remaining risk

- **High CVE-2026-148636.** Debian tracks a denial-of-service issue in the Perl CPAN YAML parser. Scout maps the installed `perl-base` to its Perl source package. The affected module could not be imported in the exact candidate, and the app has no Perl execution route. Retain the finding and recheck Debian when updates become available. Avoid introducing untrusted Perl processing. [Debian advisory](https://security-tracker.debian.org/tracker/CVE-2026-148636)
- **Medium CVE-2025-45582.** GNU tar has an unsafe archive extraction condition. Daily Brew's backup and restore commands use SQLite and expose no tar extraction route. Keep external archive extraction outside the service. [Debian advisory](https://security-tracker.debian.org/tracker/CVE-2025-45582)
- **27 Low findings.** Scout records no fixes in this scan. They cover Debian components including glibc, coreutils, systemd libraries, SQLite, dash, PAM and compression or package tooling. Native libraries such as glibc and SQLite remain in active use. Keep the service non-root with a read-only root filesystem, restricted egress and controlled input paths. Rescan each promoted digest.

## Attestations and verification

Local OCI export verified `https://spdx.dev/Document` and `https://slsa.dev/provenance/v1` for runtime manifest `sha256:dd105337180385aaf2d53ac1cd7c9051d36ab7053f7170af150902281a87c949`. The local candidate index is `sha256:03debaf31da1911ee9ca4bda5f1abd519a7a7a2c8065f85f5a576c52a9626d08`. No registry image was published. OCI config and attestation payloads passed the configured-secret check.

The final container ran offline as UID/GID 10001 under a read-only root, tmpfs, dropped capabilities and no-new-privileges. SQLite initialized, backed up and restored on scratch storage. Uvicorn served both frontend routes, returned 200 from liveness and 503 from readiness with Groq unconfigured, and logged clean SIGTERM shutdown. Runtime imports succeeded and uv and pip were absent. This smoke check used synthetic local state.

Host regressions passed with **171 Python tests**, **3 Vitest tests**, **7 mock-backed Playwright tests**, and **1 real HTTPS Playwright test**. Two staff runs are intentionally skipped at narrow viewports. Ruff, ESLint, Prettier, TypeScript, the production frontend build and Git checks passed.

## License and policy disposition

Scout improved from **C (56%), 4/7 policies** to **B (78%), 5/7 policies**. Its fixable Critical/High policy now passes. The copyleft and attestation policies still fail.

Scout's reported “packages” count is the number of package/license records. Baseline had 393 records across 119 distinct flagged packages. The candidate has 366 records across 101 distinct packages. Of those, 365 records represent 100 Debian packages and one record is the locked application dependency certifi (MPL-2.0). Debian records include GPL-1.0, GPL-2.0, GPL-3.0, LGPL-2.1, LGPL-3.0 and MPL-1.1/2.0 SPDX variants. The report flags runtime packages. Node and uv build stages are excluded from the distributed runtime filesystem. A flagged license is a distribution-review item and the automated result establishes no licensing compatibility decision. Retain notices and assess corresponding-source obligations before redistribution. No policy exception was applied. [Debian license information](https://www.debian.org/legal/licenses/)

Scout's local policy reported both attestations missing even though the saved OCI index contained both with the correct runtime subject. Treat OCI presence as verified and policy recognition as open. Scout recommends newer Python tags, including 3.15, outside the project's 3.13 range. The Alpine recommendation also changes libc and the dependency platform. Keep Trixie for the tested candidate.

Before promotion, resolve the licensing review and verify attestation policy evaluation for the exact promoted artifact. Revisit the remaining Debian High finding when a fix becomes available. [Deployment process](production-deployment.md)
