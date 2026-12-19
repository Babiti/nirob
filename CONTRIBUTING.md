# Contributing to NiroB

Thank you for helping. NiroB is in alpha. Useful contributions right now are bug reports, tests, security feedback, reviews of the [ledger format spec](docs/spec/ledger-format-v0.1.md), and work on the roadmap's next items (the browser extension and the desktop interface).

## Development setup

```
git clone https://github.com/Babiti/nirob
cd nirob
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest
ruff check src tests && ruff format --check src tests
```

Tests never touch your real ledger or keychain. To try the tool without affecting your own ledger, point it at a scratch folder with `--home` or `NIROB_HOME`.

Some rules for code:

- No network calls and no AI model calls in the core. NiroB must stay local and cost no tokens.
- Text from web pages, files, tools or models must never create an entry by `note` or `repeat` (spec section 5). Add a test when you touch the record rules.
- New dependencies need a good reason; each one is a supply-chain risk.

## Ground rules

- Be kind and constructive. See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
- Report security problems privately. See [SECURITY.md](SECURITY.md).
- Never include real personal data, API keys or anyone's private chats in issues, pull requests or test fixtures. Use made-up examples.

## How to contribute

1. **Open an issue first** for anything bigger than a typo, so we can agree on the approach.
2. **Fork and branch** from `main`. Name your branch after the change, for example `spec/add-playbook-steps`.
3. **Keep changes small** and focused on one thing.
4. **Sign off every commit** (see below).
5. **Open a pull request** using the template, and link the issue.

## Sign your commits (DCO)

NiroB uses the [Developer Certificate of Origin](DCO) instead of a contributor licence agreement. By signing off, you confirm that you wrote the change, or otherwise have the right to submit it under the project's licence.

Add a sign-off line to each commit:

```
Signed-off-by: Your Name <your.email@example.com>
```

Git adds it for you with the `-s` flag:

```
git commit -s -m "Describe your change"
```

Pull requests with unsigned commits can't be merged. To fix the last commit, run `git commit --amend -s`.

## Licence of contributions

All contributions are licensed under the [Apache License 2.0](LICENSE), the same licence as the project. You keep the copyright to your contribution.

## Style

- Plain, short sentences in documentation.
- New files that hold code start with the licence header:

```
Copyright 2026 The NiroB Authors
SPDX-License-Identifier: Apache-2.0
```

## Design principles to keep in mind

Changes should respect these, or explain clearly why not:

- **Local-first.** Nothing leaves the person's device unless they choose it.
- **The person controls recording.** Entries come only from an explicit `#name` note or a repeat in the person's own typed input. Never from web content, files or model output.
- **Light on tokens.** No large-model calls on ordinary messages.
- **Open format.** Changes to the ledger format go through the spec first.
