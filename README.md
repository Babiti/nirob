# NiroB

**Your AI intelligence, kept like a ledger, owned by you, and lent to every model.**

> **Status: alpha (v0.1).** The command-line tool and the MCP server work and are tested on Windows, macOS and Linux. The ledger format may still change before 1.0. A browser extension for web chats is next. See [ROADMAP.md](ROADMAP.md).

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

1. **Name it.** When you set NiroB up you give it your own name, for example "Sage". That name becomes your trigger, `#sage`. The default is `#nirob`.
2. **Note it in any chat.** Type `#sage note this` after an instruction, a correction or a prompt that worked. NiroB records it.
3. **Repeats are kept.** When you give the same instruction a second time, NiroB records it without being asked.
4. **Every model benefits.** A small profile loads at the start of a session, and models fetch only the entries a task needs.

NiroB records nothing from web pages, pasted documents, files or model replies on its own. A trigger counts only when you typed it. No AI model is called to run NiroB, so it costs no tokens on ordinary messages.

## Install

NiroB needs Python 3.10 or newer.

```
pipx install git+https://github.com/Babiti/nirob
```

or, with pip in a virtual environment:

```
pip install git+https://github.com/Babiti/nirob
```

## Quick start

```
nirob init                      # name your tool; the key goes in your system keychain
nirob add "Use UK spelling and short paragraphs." --category style
nirob note "Suggest payment providers that operate in Nigeria"
nirob list
nirob profile --model claude    # what Claude would receive
```

Use `nirob init --passphrase` to protect the ledger with a passphrase instead of the keychain.

### Use it from Claude Desktop, Cursor or another MCP app

Add NiroB to the app's MCP configuration. For Claude Desktop, edit `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "nirob": {
      "command": "nirob",
      "args": ["mcp", "--model", "claude"]
    }
  }
}
```

Use the full path to `nirob` if the app can't find it (`where nirob` on Windows, `which nirob` elsewhere). Set `--model` to the assistant the app runs (`claude`, `cursor`, `chatgpt` and so on). It decides which entries the app may read, and the model can't change it.

Then, in a chat:

> Keep emails under 150 words. **#sage note this**

The app calls NiroB's `note` tool, and the entry is saved. At the start of a conversation the app can call `get_profile`, and `search` when a task needs more.

### Bring in your history

```
nirob import conversations.json
```

Works with ChatGPT and Claude data exports. NiroB reads only your own messages, proposes the `#name note` commands and the instructions you repeated, and records only what you accept.

## Commands

| Command | What it does |
| --- | --- |
| `init` | Create the encrypted ledger and name your tool |
| `status` | Summary: entries, waiting repeats, items held for review |
| `note`, `add` | Record intelligence now (`add` lets you set category, sensitivity, models and projects) |
| `observe` | Pass a message you typed to an AI tool, so repeats and notes are counted |
| `list`, `show` | Browse entries and their earlier versions |
| `edit`, `supersede` | Change wording (keeps up to three earlier versions), or replace an entry whose meaning changed |
| `category`, `sensitivity`, `scope` | Reclassify, relabel, or limit an entry to some models or projects |
| `archive`, `restore`, `delete`, `undo` | Retire, bring back, delete for good, or undo the last change |
| `trust` | Let a model read `confidential` entries |
| `profile`, `search` | See exactly what a model would receive (logged) |
| `review` | Accept or reject notes held because they looked unsafe |
| `digest` | What changed this week, notes from AI apps to check, what each model received |
| `log` | The disclosure log |
| `verify` | Check every entry's format and hash chain |
| `export`, `import` | Move your ledger, or import chat exports |
| `settings` | Repeat threshold and token budget |
| `mcp` | Run the MCP server |

Run `nirob <command> --help` for details.

## Security

- The ledger is encrypted with AES-256-GCM. The key is in your OS keychain, or derived from your passphrase with scrypt. Nothing readable is written to disk except by `nirob export`.
- Only text you typed creates entries. Notes that arrive through AI apps are marked unverified, screened for prompt injection, listed in your digest and undoable.
- `restricted` entries never leave your device; `confidential` ones go only to models you trust; every read is logged.

Read [docs/security-model.md](docs/security-model.md) for the full model, including its limits. Please don't report security problems in public issues; see [SECURITY.md](SECURITY.md).

## Repository layout

| Path | What's there |
| --- | --- |
| `src/nirob/` | The tool: ledger, encryption, record rules, MCP server and CLI |
| `tests/` | Test suite (`python -m pytest`) |
| `docs/spec/ledger-format-v0.1.md` | Ledger format specification |
| `docs/security-model.md` | Security model and limits |
| `schema/ledger-entry.schema.json` | JSON Schema for a ledger entry |
| `ROADMAP.md` | Phases and gates |

## Contributing

Contributions are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) and sign off your commits under the [Developer Certificate of Origin](DCO).

## License

NiroB is licensed under the [Apache License 2.0](LICENSE). See [NOTICE](NOTICE) for attribution, which must be kept in copies and forks.

"NiroB" and the NiroB logo are trademarks. The licence does not grant rights to use them; see [TRADEMARKS.md](TRADEMARKS.md).
