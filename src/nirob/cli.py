# Copyright 2026 The NiroB Authors
# SPDX-License-Identifier: Apache-2.0
"""The ``nirob`` command."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
import textwrap
from pathlib import Path

from nirob import __version__, importers
from nirob.crypto import VaultError
from nirob.entry import CATEGORIES, SENSITIVITIES
from nirob.ledger import Ledger, LedgerError, Result
from nirob.store import Store, StoreError

EXIT_OK, EXIT_ERROR, EXIT_PROBLEMS = 0, 1, 2


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    _passphrase_cache.clear()
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return EXIT_OK
    store = Store(Path(args.home) if args.home else None)
    try:
        return args.func(store, args) or EXIT_OK
    except (StoreError, VaultError, LedgerError, importers.ImportFormatError) as exc:
        print(f"nirob: {exc}", file=sys.stderr)
        return EXIT_ERROR
    except KeyboardInterrupt:
        print("\nnirob: cancelled", file=sys.stderr)
        return EXIT_ERROR


# --- helpers -------------------------------------------------------------------------------


_passphrase_cache: list[str] = []


def _ask_passphrase() -> str:
    """Ask once per command; kept only in this process's memory."""
    if _passphrase_cache:
        return _passphrase_cache[0]
    if os.environ.get("NIROB_PASSPHRASE") or not sys.stdin.isatty():
        from nirob.store import env_passphrase

        value = env_passphrase()
    else:
        value = getpass.getpass("Passphrase: ")
    _passphrase_cache.append(value)
    return value


def _open(store: Store):
    return store.open(_ask_passphrase)


def _short(entry_id: str) -> str:
    return entry_id[-8:]


def _line(entry: dict) -> str:
    flags = []
    if entry["status"] != "active":
        flags.append(entry["status"])
    if entry["sensitivity"] != "personal":
        flags.append(entry["sensitivity"])
    if not entry["source"]["verified_origin"]:
        flags.append("unverified")
    if entry["scope"]["models"] != ["*"]:
        flags.append("only " + ",".join(entry["scope"]["models"]))
    flag_text = f"  [{'; '.join(flags)}]" if flags else ""
    content = entry["content"].replace("\n", " ")
    if len(content) > 90:
        content = content[:87] + "..."
    return (
        f"{entry['id']}  {entry['category']:<10}  x{entry['confirmations']:<2} {content}{flag_text}"
    )


def _report(result: Result) -> None:
    if result.entry is not None:
        print(f"{result.action}: {result.message}")
        print("  " + _line(result.entry))
    else:
        print(f"{result.action}: {result.message}")


def _confirm(question: str, assume_yes: bool) -> bool:
    if assume_yes:
        return True
    if not sys.stdin.isatty():
        return False
    return input(f"{question} [y/N] ").strip().lower() in ("y", "yes")


def _split(values: str | None) -> list[str] | None:
    if values is None:
        return None
    return [v for v in (part.strip() for part in values.split(",")) if v]


# --- commands ------------------------------------------------------------------------------


def cmd_init(store: Store, args) -> int:
    name = args.name
    if name is None:
        name = input("What would you like to call your tool? [NiroB] ").strip() or "NiroB"
    key_source = "passphrase" if args.passphrase else "keychain"
    passphrase = None
    if key_source == "passphrase":
        passphrase = getpass.getpass("Choose a passphrase (12+ characters): ")
        if getpass.getpass("Repeat it: ") != passphrase:
            raise StoreError("the passphrases do not match")
    ledger = store.create(
        name, key_source=key_source, passphrase=passphrase, version_window=args.versions
    )
    trigger = ledger.trigger
    print(f"Created your ledger, {ledger.header['tool_name']}, in {store.home}")
    print(f"Key: {'system keychain' if key_source == 'keychain' else 'your passphrase'}")
    print(f"Your trigger is {trigger}. In any chat, type:  {trigger} note this")
    return EXIT_OK


def cmd_status(store: Store, args) -> int:
    with _open(store) as ledger:
        counts = {c: 0 for c in CATEGORIES}
        for entry in ledger.active():
            counts[entry["category"]] += 1
        header = ledger.header
        print(f"{header['tool_name']}  (trigger {header['trigger']}, ledger {header['ledger_id']})")
        print(f"Folder: {store.home}")
        print(f"Active entries: {len(ledger.active())} of {len(ledger.entries)}")
        print("  " + ", ".join(f"{c} {n}" for c, n in counts.items()))
        print(f"Waiting repeats: {len(ledger.doc['candidates'])}")
        print(f"Held for review: {len(ledger.doc['quarantine'])}")
        print(f"Unverified since last digest: {len(ledger.doc['unverified'])}")
        print(
            f"Version window: {header['version_window']}; token budget: "
            f"{ledger.settings['token_budget']}; repeat threshold: "
            f"{ledger.settings['repeat_threshold']}"
        )
    return EXIT_OK


def cmd_note(store: Store, args) -> int:
    with _open(store) as ledger:
        text = " ".join(args.text)
        message = f"{ledger.trigger} note: {text}"
        _report(ledger.note(message, tool="nirob-cli", verified=True))
    return EXIT_OK


def cmd_add(store: Store, args) -> int:
    with _open(store) as ledger:
        result = ledger.add_manual(
            " ".join(args.text),
            category=args.category,
            sensitivity=args.sensitivity,
            models=_split(args.models),
            projects=_split(args.projects),
        )
        _report(result)
        for reason in result.reasons:
            print(f"  warning: it {reason}")
    return EXIT_OK


def cmd_observe(store: Store, args) -> int:
    text = sys.stdin.read() if args.text == ["-"] else " ".join(args.text)
    with _open(store) as ledger:
        for result in ledger.observe(text, origin=args.origin, tool=args.tool):
            _report(result)
    return EXIT_OK


def cmd_list(store: Store, args) -> int:
    with _open(store) as ledger:
        entries = ledger.entries if args.all else ledger.active()
        if args.category:
            entries = [e for e in entries if e["category"] == args.category]
        if args.json:
            print(json.dumps(entries, indent=2, ensure_ascii=False))
            return EXIT_OK
        if not entries:
            print('No entries yet. Try: nirob add "Use UK spelling"')
        for entry in entries:
            print(_line(entry))
    return EXIT_OK


def cmd_show(store: Store, args) -> int:
    with _open(store) as ledger:
        entry = ledger.get(args.id)
        if args.json:
            print(json.dumps(entry, indent=2, ensure_ascii=False))
            return EXIT_OK
        source = entry["source"]
        print(f"Id:          {entry['id']}")
        print(f"Category:    {entry['category']}")
        print(f"Status:      {entry['status']}")
        print(f"Sensitivity: {entry['sensitivity']}")
        print(f"Models:      {', '.join(entry['scope']['models'])}")
        print(f"Projects:    {', '.join(entry['scope']['projects']) or 'all'}")
        print(
            f"Source:      {source['trigger']} from {source['tool']} ({source['origin']}, "
            f"{'verified' if source['verified_origin'] else 'unverified'})"
        )
        print(f"Given:       {entry['confirmations']} times; served {entry['use_count']} times")
        print(f"Created:     {entry['created_at']}; updated {entry['updated_at']}")
        if entry["supersedes"]:
            print(f"Supersedes:  {entry['supersedes']}")
        print("Content:")
        print(textwrap.indent(entry["content"], "  "))
        for number, version in enumerate(entry["previous_versions"], start=1):
            print(f"Earlier version {number} ({version['changed_at']}):")
            print(textwrap.indent(version["content"], "  "))
    return EXIT_OK


def cmd_edit(store: Store, args) -> int:
    with _open(store) as ledger:
        entry = ledger.edit(args.id, " ".join(args.text))
        print("updated:\n  " + _line(entry))
    return EXIT_OK


def cmd_supersede(store: Store, args) -> int:
    with _open(store) as ledger:
        entry = ledger.supersede(args.id, " ".join(args.text))
        print("replaced with:\n  " + _line(entry))
    return EXIT_OK


def _setter(method: str, *fields: str):
    def run(store: Store, args) -> int:
        with _open(store) as ledger:
            values = [getattr(args, f) for f in fields]
            entry = getattr(ledger, method)(args.id, *values)
            print("updated:\n  " + _line(entry))
        return EXIT_OK

    return run


def cmd_archive(store: Store, args) -> int:
    with _open(store) as ledger:
        print("archived:\n  " + _line(ledger.set_status(args.id, "archived")))
    return EXIT_OK


def cmd_restore(store: Store, args) -> int:
    with _open(store) as ledger:
        print("restored:\n  " + _line(ledger.set_status(args.id, "active")))
    return EXIT_OK


def cmd_scope(store: Store, args) -> int:
    with _open(store) as ledger:
        entry = ledger.set_scope(args.id, _split(args.models), _split(args.projects))
        print("updated:\n  " + _line(entry))
    return EXIT_OK


def cmd_delete(store: Store, args) -> int:
    with _open(store) as ledger:
        entry = ledger.get(args.id)
    print(_line(entry))
    if not _confirm("Delete this entry and its history for good?", args.yes):
        print("Not deleted. To hide it from models instead, use: nirob archive ID")
        return EXIT_ERROR
    with _open(store) as ledger:
        ledger.delete(entry["id"])
    print("deleted")
    return EXIT_OK


def cmd_undo(store: Store, args) -> int:
    with _open(store) as ledger:
        print(ledger.undo())
    return EXIT_OK


def cmd_trust(store: Store, args) -> int:
    with _open(store) as ledger:
        trusted = ledger.trust(args.model, not args.remove)
        print("Models trusted with confidential entries: " + (", ".join(trusted) or "none"))
    return EXIT_OK


def cmd_settings(store: Store, args) -> int:
    with _open(store) as ledger:
        if args.repeat_threshold is not None:
            if args.repeat_threshold < 2:
                raise LedgerError("the repeat threshold cannot be lower than 2")
            ledger.settings["repeat_threshold"] = args.repeat_threshold
            ledger.changed = True
        if args.token_budget is not None:
            if not 50 <= args.token_budget <= 20000:
                raise LedgerError("the token budget must be between 50 and 20000")
            ledger.settings["token_budget"] = args.token_budget
            ledger.changed = True
        print(json.dumps(ledger.settings, indent=2))
    return EXIT_OK


def cmd_profile(store: Store, args) -> int:
    with _open(store) as ledger:
        profile = ledger.profile(args.model, args.project, args.budget)
        print(json.dumps(profile, indent=2, ensure_ascii=False))
    return EXIT_OK


def cmd_search(store: Store, args) -> int:
    with _open(store) as ledger:
        hits = ledger.search(" ".join(args.query), args.model, args.project, args.limit)
        if not hits:
            print("No matching entries.")
        for entry in hits:
            print(_line(entry))
    return EXIT_OK


def cmd_review(store: Store, args) -> int:
    with _open(store) as ledger:
        if args.action == "accept":
            _report(ledger.accept_quarantined(args.id or ""))
            return EXIT_OK
        if args.action == "reject":
            ledger.reject_quarantined(args.id or "")
            print("rejected and removed")
            return EXIT_OK
        items = ledger.quarantined()
        if not items:
            print("Nothing is held for review.")
        for item in items:
            print(f"{item['id']}  from {item['tool']} ({item['trigger']}), {item['at']}")
            print(f"  held because it {'; '.join(item['reasons'])}")
            print(textwrap.indent(item["content"], "    "))
        if items:
            print("Accept with 'nirob review accept ID' or remove with 'nirob review reject ID'.")
    return EXIT_OK


def cmd_digest(store: Store, args) -> int:
    with _open(store) as ledger:
        report = ledger.digest(args.days, mark=not args.peek)
        print(f"Digest for the last {report['days']} days")
        print(f"\nNew entries: {len(report['new'])}")
        for entry in report["new"]:
            print("  " + _line(entry))
        print(f"\nNoted through an AI app, please check: {len(report['unverified'])}")
        for entry in report["unverified"]:
            print("  " + _line(entry))
        print(f"\nHeld for review: {len(report['quarantined'])}")
        for item in report["quarantined"]:
            print(f"  {item['id']}  {item['content'][:80]}")
        print("\nShared with models (entries served):")
        for model, count in sorted(report["served"].items()):
            print(f"  {model}: {count}")
        if not report["served"]:
            print("  none")
        print(f"\nWaiting repeats: {report['waiting_repeats']}")
        if report["broken"]:
            print(f"\nEntries that fail checks: {len(report['broken'])} (run 'nirob verify')")
    return EXIT_OK


def cmd_verify(store: Store, args) -> int:
    with _open(store) as ledger:
        problems = ledger.verify()
        if not problems:
            print(f"All {len(ledger.entries)} entries pass the format and hash-chain checks.")
            return EXIT_OK
        for entry_id, found in problems.items():
            print(entry_id)
            for problem in found:
                print(f"  - {problem}")
    return EXIT_PROBLEMS


def cmd_log(store: Store, args) -> int:
    with _open(store) as ledger:
        items = ledger.doc["disclosure_log"][-args.limit :]
        if not items:
            print("Nothing has been shared with a model yet.")
        for item in items:
            ids = ", ".join(_short(i) for i in item["entry_ids"]) or "none"
            print(f"{item['at']}  {item['kind']:<7} {item['model']:<10} {ids}")
    return EXIT_OK


def cmd_export(store: Store, args) -> int:
    out = Path(args.out)
    if out.exists() and not args.force:
        raise StoreError(f"{out} exists; add --force to replace it")
    with _open(store) as ledger:
        data = ledger.export()
    out.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {len(data['entries'])} entries to {out}")
    print("This file is NOT encrypted. Keep it private and delete it when you are done.")
    return EXIT_OK


def cmd_import(store: Store, args) -> int:
    """Questions are asked while the ledger is unlocked but not held, then applied at once."""
    data = importers.load_json(Path(args.file))
    kind = importers.detect(data)
    if kind == "nirob":
        offered: list[tuple[dict, list[str]]] = []
        with _open(store) as ledger:
            ledger.import_entries(data, lambda e, p: offered.append((e, p)) or False)
        chosen = set()
        for index, (entry, problems) in enumerate(offered):
            print(_line(entry))
            for problem in problems:
                print(f"  ! {problem}")
            if _confirm("Keep it?", args.yes and not problems):
                chosen.add(index)
        counter = iter(range(len(offered)))
        with _open(store) as ledger:
            imported = ledger.import_entries(data, lambda e, p: next(counter) in chosen)
        print(f"Imported {len(imported)} entries.")
        return EXIT_OK
    with _open(store) as ledger:
        proposals = ledger.import_messages(importers.user_messages(data, kind))
    if not proposals:
        print(f"Found nothing new to record in this {kind} export.")
        return EXIT_OK
    print(f"Found {len(proposals)} proposals in your {kind} messages.")
    accepted = []
    for proposal in proposals:
        print(f"\n[{proposal['why']}, x{proposal['count']}] {proposal['content']}")
        if _confirm("Record it?", args.yes):
            accepted.append(proposal)
    kept = 0
    with _open(store) as ledger:
        for proposal in accepted:
            kept += ledger.accept_proposal(proposal).action == "created"
    print(f"\nRecorded {kept} entries.")
    return EXIT_OK


def cmd_mcp(store: Store, args) -> int:
    from nirob import mcp_server

    mcp_server.run(store, args.model, args.project)
    return EXIT_OK


# --- parser --------------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="nirob",
        description="NiroB: your AI intelligence, kept like a ledger, owned by you.",
    )
    parser.add_argument("--version", action="version", version=f"nirob {__version__}")
    parser.add_argument(
        "--home", help="ledger folder (default: NIROB_HOME or the user data folder)"
    )
    sub = parser.add_subparsers(metavar="command")

    def add(name: str, func, help_text: str) -> argparse.ArgumentParser:
        command = sub.add_parser(name, help=help_text, description=help_text)
        command.set_defaults(func=func)
        return command

    p = add("init", cmd_init, "Create your encrypted ledger and name your tool")
    p.add_argument("--name", help="what to call your tool (sets the #trigger)")
    p.add_argument(
        "--passphrase",
        action="store_true",
        help="protect with a passphrase instead of the system keychain",
    )
    p.add_argument(
        "--versions",
        type=int,
        choices=(2, 3),
        default=3,
        help="earlier versions to keep per entry (default 3)",
    )

    add("status", cmd_status, "Show a summary of your ledger")

    p = add("note", cmd_note, "Record intelligence now, as if you typed '#name note: ...'")
    p.add_argument("text", nargs="+")

    p = add("add", cmd_add, "Add an entry yourself, with its details")
    p.add_argument("text", nargs="+")
    p.add_argument("--category", choices=CATEGORIES)
    p.add_argument("--sensitivity", choices=SENSITIVITIES, default="personal")
    p.add_argument("--models", help="comma-separated models allowed to read it (default all)")
    p.add_argument("--projects", help="comma-separated projects it applies to (default all)")

    p = add(
        "observe",
        cmd_observe,
        "Pass a message you typed to an AI tool; counts repeats and note commands",
    )
    p.add_argument("text", nargs="+", help="the message, or - to read it from standard input")
    p.add_argument("--tool", default="other", help="which AI tool it was sent to")
    p.add_argument(
        "--origin",
        default="user_typed",
        choices=("user_typed", "user_pasted", "file", "web", "tool_output", "model_output"),
    )

    p = add("list", cmd_list, "List entries")
    p.add_argument("--all", action="store_true", help="include superseded and archived entries")
    p.add_argument("--category", choices=CATEGORIES)
    p.add_argument("--json", action="store_true")

    p = add("show", cmd_show, "Show one entry and its earlier versions")
    p.add_argument("id")
    p.add_argument("--json", action="store_true")

    p = add("edit", cmd_edit, "Change an entry's wording (keeps earlier versions)")
    p.add_argument("id")
    p.add_argument("text", nargs="+")

    p = add("supersede", cmd_supersede, "Replace an entry whose meaning has changed")
    p.add_argument("id")
    p.add_argument("text", nargs="+")

    p = add("category", _setter("set_category", "category"), "Change an entry's category")
    p.add_argument("id")
    p.add_argument("category", choices=CATEGORIES)

    p = add("sensitivity", _setter("set_sensitivity", "level"), "Change an entry's sensitivity")
    p.add_argument("id")
    p.add_argument("level", choices=SENSITIVITIES)

    p = add("scope", cmd_scope, "Limit an entry to some models or projects")
    p.add_argument("id")
    p.add_argument("--models", help="comma-separated, or * for all")
    p.add_argument("--projects", help="comma-separated; empty string for all")

    p = add("archive", cmd_archive, "Stop serving an entry, but keep it")
    p.add_argument("id")
    p = add("restore", cmd_restore, "Serve an archived entry again")
    p.add_argument("id")

    p = add("delete", cmd_delete, "Delete an entry and its history for good")
    p.add_argument("id")
    p.add_argument("--yes", action="store_true", help="do not ask for confirmation")

    add("undo", cmd_undo, "Undo the last change to an entry")

    p = add("trust", cmd_trust, "Allow a model to read confidential entries")
    p.add_argument("model")
    p.add_argument("--remove", action="store_true", help="stop trusting the model")

    p = add("settings", cmd_settings, "Show or change ledger settings")
    p.add_argument("--repeat-threshold", type=int)
    p.add_argument("--token-budget", type=int)

    p = add("profile", cmd_profile, "Show the profile a model would receive (logged)")
    p.add_argument("--model", required=True)
    p.add_argument("--project")
    p.add_argument("--budget", type=int)

    p = add("search", cmd_search, "Find entries for a task, as a model would (logged)")
    p.add_argument("query", nargs="+")
    p.add_argument("--model", required=True)
    p.add_argument("--project")
    p.add_argument("--limit", type=int, default=5)

    p = add("review", cmd_review, "Review notes held because they looked unsafe")
    p.add_argument("action", nargs="?", choices=("accept", "reject"))
    p.add_argument("id", nargs="?")

    p = add("digest", cmd_digest, "Summary of recent changes and what models received")
    p.add_argument("--days", type=int, default=7)
    p.add_argument("--peek", action="store_true", help="do not mark items as seen")

    add("verify", cmd_verify, "Check every entry's format and hash chain")

    p = add("log", cmd_log, "Show what was shared with which model")
    p.add_argument("--limit", type=int, default=30)

    p = add("export", cmd_export, "Write the ledger to an unencrypted JSON file")
    p.add_argument("out", nargs="?", default="nirob-export.ledger.json")
    p.add_argument("--force", action="store_true")

    p = add(
        "import",
        cmd_import,
        "Import a NiroB export, or proposals from a ChatGPT or Claude conversations.json",
    )
    p.add_argument("file")
    p.add_argument("--yes", action="store_true", help="accept every proposal without asking")

    p = add("mcp", cmd_mcp, "Run the MCP server for an AI app (stdio)")
    p.add_argument(
        "--model",
        required=True,
        help="which assistant this server serves, e.g. claude, cursor, chatgpt",
    )
    p.add_argument("--project")

    return parser


__all__ = ["main", "build_parser", "Ledger"]
