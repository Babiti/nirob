# Contributing to NiroB

Thank you for helping. NiroB is at the design stage, so the most useful contributions right now are reviews of the [ledger format spec](docs/spec/ledger-format-v0.1.md), security feedback, and ideas for the categories and record rules.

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
