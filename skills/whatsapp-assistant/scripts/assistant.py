"""Offline question queue. Input is untrusted UTF-8 text, never commands."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import unicodedata


def lines():
    raw = sys.stdin.buffer.read(65537)
    if len(raw) > 65536:
        raise ValueError
    values = []
    for line in raw.decode("utf-8-sig").replace("\r\n", "\n").split("\n"):
        if any(unicodedata.category(c) in {"Cc", "Cf"} for c in line):
            raise ValueError
        text = " ".join(unicodedata.normalize("NFC", line).split())
        if len(text) > 4000:
            raise ValueError
        if text:
            values.append(text)
    if not values:
        raise ValueError
    return values


def queue(db, args, values):
    db.execute("""CREATE TABLE IF NOT EXISTS items (
        id INTEGER PRIMARY KEY, question TEXT UNIQUE, urgent INTEGER,
        draft TEXT, closed INTEGER DEFAULT 0)""")
    if args.action == "import":
        before = db.total_changes
        db.executemany("INSERT OR IGNORE INTO items(question, urgent) VALUES (?, ?)",
                       [(value, args.urgent) for value in values])
        added = db.total_changes - before
        return {"added": added, "duplicates": len(values) - added}
    if args.action == "review":
        rows = db.execute("SELECT id, question, urgent, draft FROM items WHERE closed=0 ORDER BY urgent DESC, id")
        return [dict(row) for row in rows]
    if args.action == "status":
        total, closed = db.execute("SELECT count(*), total(closed) FROM items").fetchone()
        return {"open": total - int(closed), "closed": int(closed)}
    if args.action == "draft":
        result = db.execute("UPDATE items SET draft=? WHERE id=? AND closed=0", (values[0], args.id))
    else:
        result = db.execute("UPDATE items SET closed=1 WHERE id=? AND closed=0", (args.id,))
    if not result.rowcount:
        raise LookupError
    return {"id": args.id, "action": args.action}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--db", type=Path, default=Path.home() / ".whatsapp-assistant" / "queue.db")
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("check", "review", "status"):
        commands.add_parser(name)
    ingest = commands.add_parser("import", allow_abbrev=False)
    ingest.add_argument("--consent", action="store_true", required=True)
    ingest.add_argument("--urgent", action="store_true")
    for name in ("draft", "close"):
        commands.add_parser(name).add_argument("id", type=int)
    args = parser.parse_args()
    if args.action == "check":
        return {"python": sys.version.split()[0], "sqlite": sqlite3.sqlite_version,
                "cli_on_path": {name: bool(shutil.which(name)) for name in ("claude", "codex")},
                "live": "unverified"}
    values = lines() if args.action in ("import", "draft") else []
    if args.action == "draft" and len(values) != 1:
        raise ValueError
    os.umask(0o077)
    args.db.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(args.db)
    db.row_factory = sqlite3.Row
    try:
        with db:
            return queue(db, args, values)
    finally:
        db.close()


if __name__ == "__main__":
    try:
        sys.stdout.buffer.write((json.dumps(main(), ensure_ascii=False) + "\n").encode("utf8"))
    except LookupError:
        print("No open item with that ID.", file=sys.stderr)
        sys.exit(2)
    except (ValueError, OverflowError, OSError, sqlite3.Error):
        print("Check UTF-8 input, size, ID and private database access.", file=sys.stderr)
        sys.exit(2)
