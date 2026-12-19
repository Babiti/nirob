# NiroB security model (v0.1)

This document says what NiroB protects, against whom, and where its protection stops. Please report gaps privately (see [SECURITY.md](../SECURITY.md)).

## What is protected

The ledger holds the instructions, context, style, prompts, playbooks and corrections a person gives AI tools. Some of it is personal. The goals are:

1. **Confidentiality.** Nobody without the key can read the ledger.
2. **Integrity.** The ledger cannot be changed without NiroB noticing, and content from outside the person cannot slip in.
3. **Controlled disclosure.** Each model sees only what the person allows, and every read is logged.

## Protections in v0.1

| Threat | Protection | Where |
| --- | --- | --- |
| Someone copies the ledger file | AES-256-GCM encryption. The key is in the OS keychain (Windows Credential Manager, macOS Keychain, Secret Service), or derived from a passphrase with scrypt (N = 2^17, r = 8, p = 1). Nothing readable is stored in the file | `crypto.py` |
| Someone edits the encrypted file | The GCM tag covers the ciphertext and the header, so any change makes decryption fail | `crypto.py` |
| Someone edits a decrypted export | Each entry's versions are hash-chained (SHA-256 over RFC 8785 JSON). `nirob verify` and `nirob import` flag broken chains | `entry.py` |
| A web page, file or model reply plants "memories" | Only text the person typed can create entries by `note` or `repeat`. Text marked `web`, `file`, `tool_output` or `model_output` is ignored and never counts towards a repeat. Model replies in chat exports are skipped | `ledger.py`, `importers.py` |
| A model calls the MCP `note` tool on its own | The tool refuses unless the message passed to it contains the person's `#name note` trigger. Notes received this way are marked `verified_origin: false`, listed in the digest, and can be undone | `mcp_server.py` |
| Prompt injection stored as an entry | Notes are screened for injection patterns, links, secrets and encoded blobs. Anything risky is held in review (`nirob review`) and never served until the person accepts it | `text.py` |
| Hidden text (zero-width or bidirectional characters) | Removed before anything is stored | `text.py` |
| A model reads entries outside its scope | Each MCP server process is bound to one model by the person (`nirob mcp --model claude`). Models cannot pick their scope. `restricted` entries never leave the device; `confidential` ones go only to models the person trusts | `ledger.py` |
| Silent disclosure | Every profile and search is written to the disclosure log (`nirob log`) | `ledger.py` |
| Two NiroB processes writing at once | A lock file serialises writes, and writes are atomic (write, fsync, rename) | `store.py` |
| Losing work by mistake | Undo for the last 20 changes; permanent deletion asks for confirmation | `ledger.py`, `cli.py` |

## Limits (read these)

- **A model can still lie about the trigger.** Over MCP, NiroB sees only what the AI app sends. A compromised or manipulated model could pass a fake `#name note` message. That is why such notes are marked unverified, screened, shown in the digest and undoable. The planned browser extension will see whether text was typed or pasted, which closes most of this gap for web chats.
- **The hash chain is not a signature.** Anyone with the key can rewrite an entry and recompute its hashes. The chain catches edits made outside NiroB and accidental damage; the encryption is what stops outsiders.
- **Once served, text is with the model provider.** NiroB controls what it sends, not what the provider does with it. Use `restricted` and per-model scopes for anything you would not send.
- **The decrypted ledger is in memory while NiroB runs.** Malware on the same account can read it, like any other app's data.
- **`nirob export` writes plain JSON.** Treat export files as sensitive and delete them after use.
- **Passphrase in an environment variable.** If you use passphrase mode with an MCP client, the passphrase must be in `NIROB_PASSPHRASE` in the client's config file. Prefer the keychain mode.
- **Screening is pattern-based.** It catches common injection forms, not all of them. Review the digest.

## Not yet done

- Independent security audit (gate 3 on the roadmap).
- Hardware key and passkey (WebAuthn PRF) key sources.
- Signed releases and SBOM.
