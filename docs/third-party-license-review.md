# Third-party license review

This is a technical inventory and a distribution review for the exact Prompt 14 candidate. It records the evidence available to the release owner. A qualified reviewer must approve the licensing disposition before shipping the container.

The [structured inventory](third-party-runtime-inventory.csv) lists 87 installed Debian binaries, 19 installed Python distributions, CPython and eight packages represented in the browser output. It records installed versions, the source package or location, notice locations, modification status and distribution actions. SPDX values come from package declarations or Scout evidence. A pipe in the evidence column separates scanner observations. It does not assert an SPDX AND/OR expression. `NOASSERTION` means manual review is still needed. Debian source-level evidence can span files that are absent from an individual binary.

Scout's 366 records are 365 Debian package/license pairs and one Python pair for certifi. The Debian entries reconcile to 276 records on 74 installed binary identifiers and 89 records on 26 source-package aliases. Every alias mapped to an installed binary's source name and version. This explains why the policy reports 100 Debian identifiers while dpkg lists 87 installed binaries. certifi is MPL-2.0. The scanner reported the copyleft policy as failed.

## Distribution scenarios

| Scenario | Practical review |
| --- | --- |
| Local execution | Keep installed licenses with the artifacts. Internal operation generally does not trigger source delivery obligations tied to conveying copies. |
| Hosted access | Serving the application differs from conveying the container. Browsers receive bundled JavaScript and font files, so preserve their notices and assess their specific redistribution terms. Review any network-use license on separately deployed services. |
| Source repository | Keep third-party notices for copied or committed material. Lockfile references are distinct from vendored code or a compiled artifact. No project-wide OSS grant has been inferred from the public repository. |
| Compiled container distribution | Review the exact runtime digest and each applicable license. Preserve notices and make corresponding source available when required by the chosen terms. The local candidate has not been published to a registry. |

- **GPL and LGPL.** Review the actual Debian copyright file and how each work is distributed. Obtain the exact Debian source versions, including Debian patches and build material where the applicable corresponding-source terms require them. Review any LGPL relinking or replacement obligation for applicable libraries. Track availability for the same audience and period as the distribution arrangement. [Debian redistribution](https://www.debian.org/CD/vendors/legal) · [GNU GPL FAQ](https://www.gnu.org/licenses/gpl-faq.html)
- **MPL.** certifi's covered files carry MPL-2.0. Preserve notices and provide recipients the covered source or a compliant source location where executable distribution requires it. File-level coverage does not by itself relicense the application. [Mozilla MPL FAQ](https://www.mozilla.org/en-US/MPL/2.0/FAQ/)
- **MIT, ISC, BSD, Apache-2.0 and PSF.** Preserve the applicable copyright and license texts. For Apache-2.0 retain relevant notices and mark modified files where required. Review Python's interpreter and bundled third-party license texts separately from wheel metadata. [Apache License](https://www.apache.org/licenses/LICENSE-2.0) · [SPDX identifiers](https://spdx.org/licenses/)
- **Fonts and photography.** The four Fontsource fonts ship under OFL-1.1 with upstream notices. React, React DOM, Scheduler and Lucide notices are supplied with the [repository notice file](../THIRD_PARTY_NOTICES). The coffee photographs are the generated assets recorded in the repository research log. The Roast & Toast project informed the visual design. The implementation uses no reference photos, review text, branding, or location information. A publishing owner should confirm imagery terms for the intended use. [OFL FAQ](https://openfontlicense.org/ofl-faq/) · [Design provenance](RESEARCH_LOG.md)

## Release-owner action

For any distribution, retain the candidate SBOM and the exact source-version list. Collect immutable source archives and license texts, record their checksums, publish the required notices and source-access instructions with the artifact, and verify the source location from a clean recipient environment. The repository includes frontend notice texts. Those notices were added after the candidate build and are not embedded in its existing layers. Include the notice bundle in any distribution package and verify the delivery mechanism before publishing. Review the separate Redis image's license if it will also be conveyed. Do not waive the policy based on a count or this inventory. The distribution owner and licensing reviewer approve the final disposition.
