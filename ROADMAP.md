# Roadmap

Each phase opens only when the gate before it is met. The phases follow the gates, not the calendar.

## Phase 0: Foundation

- [x] Defensive publication: the ledger format and design are published here with dated commits, so nobody else can patent them
- [ ] Ledger format spec v0.1 reviewed
- [x] Repository, licence, NOTICE, DCO, security and trademark policies
- [ ] Trademark search and filing for "NiroB"
- [x] Threat model written ([docs/security-model.md](docs/security-model.md))

**Gate 1:** repository public, with the spec and security policies in place.

## Phase 1: MVP

- [x] Naming the tool at setup, which sets the `#name` trigger
- [x] `#name` note command through a local MCP server (Claude Desktop, Cursor and other MCP clients)
- [x] Repeat detection on the device
- [x] Import of ChatGPT and Claude chat exports
- [x] Encrypted local ledger with up to three earlier versions per entry
- [x] Sensitivity labels, per-model scopes and the web-content block
- [x] Capped profile export and targeted retrieval
- [x] Command-line tool with a weekly digest, review queue and undo
- [ ] Simple desktop interface

**Gate 2:** first users run NiroB across at least two AI assistants.

## Phase 2: Reach

- [ ] Browser extension for ChatGPT, Claude and Gemini on the web, with typed-versus-pasted origin checks
- [ ] Hermes Agent memory provider
- [ ] Open Memory Protocol import and export
- [ ] Optional zero-knowledge sync

**Gate 3:** independent security audit passed.

## Phase 3: Organization

- [ ] Team and organization ledgers, kept separate from personal ledgers
- [ ] Single sign-on, SCIM and audit logs
- [ ] Admin policy
- [ ] Decision on forming a company, based on traction signals
