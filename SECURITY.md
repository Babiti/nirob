# Security policy

NiroB stores some of the most personal information a person has: how they think and work with AI. Security reports are taken seriously and handled privately.

## Reporting a vulnerability

**Please don't open a public issue for a security problem.**

Report it privately through GitHub: open the repository's **Security** tab and choose **Report a vulnerability**. Only the maintainers can see the report.

Please include:

- what the problem is and where it is (file, component, version or commit);
- steps to reproduce it, or a proof of concept;
- what an attacker could do with it.

## What to expect

| Step | Target time |
| --- | --- |
| Acknowledge your report | Within 3 working days |
| Initial assessment | Within 10 working days |
| Fix or mitigation for confirmed high-severity issues | As fast as possible, with updates at least every 14 days |

We will credit you in the release notes unless you ask us not to. Please give us a reasonable time to fix a problem before disclosing it publicly.

## In scope

- The ledger: encryption at rest, key handling, the hash chain, version retention.
- Record rules: anything that lets content other than the person's own typed input create an entry, count as a repeat, or trigger a `#name` note (memory poisoning or trigger spoofing).
- Disclosure: anything that sends entries to a model outside their scope or sensitivity label, or bypasses the disclosure log.
- The MCP server, the browser extension and the sync relay, once they exist.
- Supply chain: release signing, dependencies, the build.

## Out of scope

- Problems in third-party AI assistants themselves.
- Attacks that need full control of an already unlocked device.
- Social engineering of maintainers.

## Safeguards in this repository

| Safeguard | What it does |
| --- | --- |
| Private vulnerability reporting | Lets anyone report a problem privately from the Security tab |
| Secret scanning and push protection | GitHub blocks pushes that contain known secret formats and alerts on any it finds |
| Secret scan workflow (gitleaks) | Scans every push and pull request for leaked keys and tokens |
| Dependabot alerts and updates | Flags vulnerable dependencies and keeps GitHub Actions up to date |
| OpenSSF Scorecard | Checks the repository against open-source security best practices weekly |
| DCO workflow | Rejects pull requests with commits that aren't signed off |
| Protected `main` branch | No force pushes or deletion of `main` |
| `.gitignore` rules | Keep ledgers, profiles, keys and `.env` files out of the repository |
| Minimal workflow permissions | Workflows get read-only access unless a step needs more |
| Code scanning (CodeQL) | Security-extended queries on every push, pull request and weekly |
| CI tests and lint | The test suite on Windows, macOS and Linux, and ruff with its security (bandit) rules |
| Dependency audit (pip-audit) | Fails the build when a dependency has a known vulnerability |

The security model, including its limits, is in [docs/security-model.md](docs/security-model.md).

## Supported versions

NiroB is alpha. Only the latest commit on `main` receives security fixes until version 1.0.
