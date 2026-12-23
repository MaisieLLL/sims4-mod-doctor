#!/usr/bin/env python3
"""Append-only repair ledger and Mods snapshot manifest. State lives outside Mods."""

import argparse
import datetime
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import default_state_dir, pick_mods_root, pick_user_dir  # noqa: E402


def default_ledger(user_dir=None):
    return default_state_dir(user_dir) / "ledger.jsonl"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def record_entry(ledger, entry):
    ledger.parent.mkdir(parents=True, exist_ok=True)
    entry = dict(entry)
    entry.setdefault("timestamp", datetime.datetime.now().isoformat(timespec="seconds"))
    with open(ledger, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def read_entries(ledger):
    if not ledger.is_file():
        return []
    out = []
    for line in ledger.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def snapshot(mods_dir, out_path):
    rows = []
    for root, _, files in os.walk(mods_dir):
        for name in files:
            p = Path(root) / name
            if p.suffix.lower() not in (".package", ".ts4script"):
                continue
            try:
                rows.append({
                    "path": str(p),
                    "size": p.stat().st_size,
                    "sha256": sha256(p),
                })
            except OSError:
                rows.append({"path": str(p), "size": None, "sha256": None})
    out = {
        "created": datetime.datetime.now().isoformat(timespec="seconds"),
        "mods_dir": str(mods_dir),
        "count": len(rows),
        "files": rows,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def main():
    ap = argparse.ArgumentParser(description="Repair ledger and snapshot")
    ap.add_argument("--user-dir", help="Sims 4 user data directory (auto-detected if omitted)")
    ap.add_argument("--ledger", help="Ledger JSONL path (default: <user_dir>/_repair_master/ledger.jsonl)")
    sub = ap.add_subparsers(dest="command")
    p = sub.add_parser("record")
    p.add_argument("--action", required=True)
    p.add_argument("--path", required=True)
    p.add_argument("--level", choices=["L0", "L1", "L2", "info"], default="info")
    p.add_argument("--reason", required=True)
    p.add_argument("--authorization", required=True)
    p.add_argument("--recovery", default="Sieve undo / restore")
    p.add_argument("--sha256")
    p = sub.add_parser("list")
    p.add_argument("--limit", type=int, default=50)
    p = sub.add_parser("snapshot")
    p.add_argument("--mods-dir", help="Mods directory (derived from --user-dir if omitted)")
    p.add_argument("--out", required=True)
    args = ap.parse_args()
    user_dir = args.user_dir or pick_user_dir()
    ledger = Path(args.ledger) if args.ledger else default_ledger(user_dir)

    if args.command == "record":
        entry = record_entry(ledger, {
            "action": args.action,
            "path": args.path,
            "level": args.level,
            "reason": args.reason,
            "authorization_scope": args.authorization,
            "recovery": args.recovery,
            "sha256": args.sha256 or (sha256(Path(args.path)) if Path(args.path).is_file() else None),
        })
        print(json.dumps(entry, ensure_ascii=False, indent=2))
    elif args.command == "list":
        entries = read_entries(ledger)
        print(json.dumps({"total": len(entries), "entries": entries[-args.limit:]}, ensure_ascii=False, indent=2))
    elif args.command == "snapshot":
        mods = args.mods_dir or pick_mods_root(user_dir=user_dir)
        if not mods:
            print("Mods directory not found. Pass --mods-dir explicitly.", file=sys.stderr)
            return 2
        res = snapshot(Path(mods), Path(args.out))
        print(json.dumps({"created": res["created"], "count": res["count"], "out": args.out}, ensure_ascii=False, indent=2))
    else:
        ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
