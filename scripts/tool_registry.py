#!/usr/bin/env python3
"""Detect and register external Sims 4 diagnostic tools installed by the user."""

import argparse
import glob
import json
import os
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
DEFINITIONS = SKILL_DIR / "assets" / "tool_definitions.json"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import default_state_dir, pick_user_dir  # noqa: E402


def load_definitions():
    return json.loads(DEFINITIONS.read_text(encoding="utf-8"))


def load_state(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"tools": {}}


def save_state(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def detect(defs, user_dir):
    found = {}
    for tool_id, info in defs.items():
        hits = []
        for pattern in info.get("detect_globs", []):
            if ":/**" in pattern or ":\\\\**" in pattern:
                continue  # never scan an entire drive root
            expanded = os.path.expandvars(pattern.replace("{USER_DIR}", str(user_dir)))
            for match in glob.glob(expanded, recursive=True):
                if Path(match).is_file():
                    hits.append(match)
        found[tool_id] = sorted(set(hits))
    return found


def main():
    ap = argparse.ArgumentParser(description="Sims 4 tool registry")
    ap.add_argument("--state", help="State JSON path (default: <user_dir>/_repair_master/tools.json)")
    ap.add_argument("--user-dir", help="Sims 4 user data directory (auto-detected if omitted)")
    sub = ap.add_subparsers(dest="command")
    sub.add_parser("scan")
    sub.add_parser("list")
    p = sub.add_parser("add")
    p.add_argument("--id", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--path", required=True)
    p.add_argument("--version")
    args = ap.parse_args()
    defs = load_definitions()
    user_dir = Path(args.user_dir) if args.user_dir else pick_user_dir()
    state_path = Path(args.state) if args.state else default_state_dir(user_dir) / "tools.json"
    state = load_state(state_path)

    if args.command == "scan":
        hits = detect(defs, user_dir or Path("."))
        from sieve_adapter import find_cli
        cli = find_cli()
        hits["sims4_mod_sieve"] = sorted(set(hits["sims4_mod_sieve"] + ([str(cli)] if cli else [])))
        state.setdefault("tools", {})
        for tid, paths in hits.items():
            state["tools"].setdefault(tid, {})
            state["tools"][tid]["detected_paths"] = paths
            state["tools"][tid]["present"] = bool(paths)
        save_state(state_path, state)
        print(json.dumps({"detected": hits, "state": str(state_path)}, ensure_ascii=False, indent=2))
    elif args.command == "add":
        state.setdefault("tools", {})
        state["tools"][args.id] = {
            "name": args.name,
            "path": args.path,
            "version": args.version,
            "present": Path(args.path).exists(),
            "user_registered": True,
        }
        save_state(state_path, state)
        print(json.dumps(state["tools"][args.id], ensure_ascii=False, indent=2))
    elif args.command == "list":
        print(json.dumps({"definitions": defs, "state": state}, ensure_ascii=False, indent=2))
    else:
        ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
