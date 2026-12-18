# NiroB

**Your AI intelligence, kept like a ledger, owned by you, and lent to every model.**

> **Status: pre-alpha, design stage.** There is no working code yet. The ledger format and architecture are drafts and will change.

NiroB records the intelligence you give AI tools (your instructions, context, style, prompts, playbooks and corrections) and makes it portable to any model. It runs on your own device, encrypts everything, and lets you decide which model sees what.

The name comes from Yoruba: *orí ńlá*, a "big head", with a B for its creator.

## Why

People now use several AI assistants. Every time you switch, the instructions and corrections that made the last one work for you stay behind. Vendor memory imports copy a one-time snapshot with no history, and AI memory can be poisoned by content from the web.

NiroB keeps that intelligence in one place you own, and serves it to every model.

## What NiroB records

| Category | What it holds | Example |
| --- | --- | --- |
| Instructions | Standing rules for how the AI should behave | "Ask before assuming; never invent statistics" |
| Context | Who you are and the background to your work | Role, domain, active projects |
| Style | How output should look and sound | "Direct tone, UK English, short paragraphs" |
| Prompts | Reusable prompts that worked | A tested "critique this as an investor" prompt |
| Playbooks | Workflows of several steps | "Draft, critique, rewrite, fact-check" |
| Corrections | Fixes you gave the AI, turned into rules | "Suggest payment providers that operate in my market" |

## How it works

1. **Name it.** When you install NiroB you give it your own name, for example "Sage". That name becomes your trigger, `#sage`. The default is `#nirob`.
2. **Note it in any chat.** Type `#sage note this` after an instruction, a correction or a prompt that worked. NiroB records it.
3. **Repeats are kept.** When you give the same instruction a second time, NiroB records it without being asked.
4. **Every model benefits.** A small profile loads at the start of a session, and models fetch only the entries a task needs.

NiroB records nothing from web pages, pasted documents, files or model replies on its own. A trigger counts only when you typed it.

## Principles

- **Local-first and encrypted.** The ledger lives on your device. Keys stay with you.
- **Books, not notes.** Every entry has a type, a source and up to three earlier versions.
- **Light on tokens.** Nothing runs on ordinary messages.
- **Open format.** The ledger format is documented so any tool can read and write it.
- **You control disclosure.** Sensitivity labels and per-model scopes decide what each model sees, and a log records every read.

## Repository layout

| Path | What's there |
| --- | --- |
| `docs/spec/ledger-format-v0.1.md` | Draft ledger format specification |
| `schema/ledger-entry.schema.json` | JSON Schema for a ledger entry |
| `ROADMAP.md` | Phases and gates |
| `CONTRIBUTING.md` | How to contribute, including the DCO sign-off |
| `SECURITY.md` | How to report a vulnerability |
| `TRADEMARKS.md` | How the NiroB name and logo may be used |

## Roadmap

See [ROADMAP.md](ROADMAP.md). In short: foundation, then an MVP (the `#name` note command over MCP, repeat detection, the encrypted ledger, profile export), then reach (browser extension, Hermes Agent provider, Open Memory Protocol support, sync), then organization features.

## Contributing

Contributions are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) and sign off your commits under the [Developer Certificate of Origin](DCO).

## Security

Please don't report security problems in public issues. See [SECURITY.md](SECURITY.md).

## License

NiroB is licensed under the [Apache License 2.0](LICENSE). See [NOTICE](NOTICE) for attribution, which must be kept in copies and forks.

"NiroB" and the NiroB logo are trademarks. The licence does not grant rights to use them; see [TRADEMARKS.md](TRADEMARKS.md).
