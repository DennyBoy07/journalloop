"""JournalLoop CLI: create/list/export entries without the web UI."""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from store import Store
from exporters import export_json, export_text
from context import moon_phase

DB = os.environ.get("JOURNALLOOP_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "journalloop.db"))

def main():
    p = argparse.ArgumentParser(prog="journalloop")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create"); c.add_argument("title"); c.add_argument("body")
    c.add_argument("--mood", default=""); c.add_argument("--tags", default="")
    sub.add_parser("list")
    e = sub.add_parser("export"); e.add_argument("--format", default="json", choices=["json", "txt"])
    args = p.parse_args()
    store = Store(DB)
    if args.cmd == "create":
        eid = store.create_entry(title=args.title, body=args.body, mood=args.mood,
                                 tags=[t.strip() for t in args.tags.split(",") if t.strip()],
                                 moon_phase=moon_phase())
        print(f"Created entry #{eid}")
    elif args.cmd == "list":
        for e in store.list_entries():
            print(f"#{e['id']} {e['created_at'][:10]} {e['title'] or '(untitled)'}")
    elif args.cmd == "export":
        entries = store.list_entries()
        print(export_json(entries) if args.format == "json" else export_text(entries))

if __name__ == "__main__":
    main()
