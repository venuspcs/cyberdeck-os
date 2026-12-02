# Security policy

Cyberdeck OS publishes AMD64 pre-releases. Fixes are best-effort on the current public ISO.

| Version | Supported |
| --- | --- |
| Beta 1 (Plow), [v0.4.0-beta1](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.4.0-beta1) | Current public ISO. Best-effort fixes |
| Alpha 3 (Hatchet), [v0.3.0-alpha3](https://github.com/venuspcs/cyberdeck-os/releases/tag/v0.3.0-alpha3) | Public pre-release. The files stay up until Beta 3 ships |
| Beta 2 (Harrow) | No public ISO |
| Beta 3 (Scythe), planned `v0.6.0-beta3` | In progress. No ISO yet |
| AIME `aime-v*` | Separate from the OS ISO. Latest published tag is [aime-v1.0.2](https://github.com/venuspcs/cyberdeck-os/releases/tag/aime-v1.0.2) |

## Reporting a vulnerability

Please report a vulnerability in private.

1. Open a draft security advisory on this repository: <https://github.com/venuspcs/cyberdeck-os/security/advisories/new>. This is the project channel. It does not require an X account.
2. You may also message [@VeteranPrepper](https://x.com/VeteranPrepper) on X if you already use X. That message is optional. If the advisory form cannot be opened, do not put vulnerability details in a public issue. Wait and use the advisory form.

Include what is affected, what an attacker could do, and how you found it. You do not need to write an exploit.

Please do not open a public GitHub issue for an unfixed vulnerability.

Design notes about the future installer, first-boot path, firewall, or update process can be a public issue when they are not a report of an exploitable flaw. Use a [bug report](.github/ISSUE_TEMPLATE/bug_report.md) or a [feature request](.github/ISSUE_TEMPLATE/feature_request.md) for those.

## What we will do

The maintainer will acknowledge a private report, work on a fix before any public write-up, and credit you if you want to be named. There is no bug-bounty program.

A report is most useful when it describes a flaw in a committed script, the public ISO, or a concrete problem in the published spec (for example a default that would expose Ollama beyond localhost). Ollama is specified to bind to localhost port 11434. Nomad admin stays on port 8080 and Open WebUI on port 3000.
