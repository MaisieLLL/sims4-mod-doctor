#!/usr/bin/env python3
"""Safe wrapper around Sims 4 Mod Sieve CLI.

Read-only by default; destructive actions require an explicit user confirmation token.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import find_sieve_cli  # noqa: E402

READONLY_COMMANDS = {
    "check-health", "scan-duplicates", "scan-conflicts", "scan-scripts",
    "analyze-logs", "tray", "game-index", "config", "find-mods", "list-disabled", "guide",
}
WRITE_COMMANDS = {"disable", "restore", "recycle", "undo", "config"}


def find_cli(explicit=None):
    return find_sieve_cli(explicit)


def run_cli(cli, args, timeout=1800):
    cmd = [str(cli)] + list(args)
    try:
        import subprocess
        proc = subprocess.run(
            cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout
        )
    except FileNotFoundError:
        return {"ok": False, "error": f"CLI not found: {cli}", "exit_code": None}
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "CLI timed out", "exit_code": None}
    payload = None
    out = proc.stdout.strip()
    if out.startswith("{") or out.startswith("["):
        try:
            payload = json.loads(out)
        except json.JSONDecodeError:
            payload = None
    return {
        "ok": proc.returncode in (0, 1),
        "exit_code": proc.returncode,
        "stdout": out,
        "stderr": proc.stderr.strip(),
        "json": payload,
    }


def level_hints_from_report(result):
    """Map Sieve severity/kind to L0/L1/L2 hints without making final decisions."""
    payload = result.get("json") or {}
    hints = {"L0": [], "L1": [], "L2": []}
    for group in payload.get("groups", []):
        kind = group.get("kind")
        sev = group.get("severity")
        item = {"kind": kind, "severity": sev, "paths": [f.get("path") for f in group.get("files", [])]}
        if sev == "abnormal" or kind in ("damaged_file", "script_collision", "script_not_loadable"):
            hints["L0"].append(item)
        elif sev in ("risk", "incomplete") or kind in ("suspected_same_mod", "resource_conflict", "bundle_containment"):
            hints["L1"].append(item)
        else:
            hints["L2"].append(item)
    return hints


def main():
    ap = argparse.ArgumentParser(description="Sims 4 Mod Sieve CLI adapter")
    ap.add_argument("--cli", help="Explicit path to Sims4ModSieve.Cli.exe")
    ap.add_argument("--probe", action="store_true", help="Check CLI availability and --help")
    sub = ap.add_subparsers(dest="command")

    for name in ("check-health", "scan-duplicates", "scan-conflicts", "scan-scripts", "analyze-logs", "list-disabled", "guide"):
        p = sub.add_parser(name)
        p.add_argument("--mods-root")
        p.add_argument("--source", action="append")
        p.add_argument("--logs-root")
        p.add_argument("--tray", action="store_true")
        p.add_argument("--tray-root")
        p.add_argument("--summary-only", action="store_true")
        p.add_argument("--severity")
        p.add_argument("--kind", action="append")
        p.add_argument("--path-contains", action="append")
        p.add_argument("--limit", type=int)
        p.add_argument("--json-out", help="Path for Sieve JSON report (outside Mods)")
        p.add_argument("--to-stdout", action="store_true")

    p = sub.add_parser("config")
    p.add_argument("action", choices=["show", "set-mods"], nargs="?", default="show")
    p.add_argument("--value")

    p = sub.add_parser("tray")
    p.add_argument("action", choices=["list"], nargs="?", default="list")

    p = sub.add_parser("game-index")
    p.add_argument("action", choices=["build"], nargs="?", default="build")
    p.add_argument("--game-root")

    p = sub.add_parser("action")
    p.add_argument("name", choices=["disable", "restore", "recycle", "undo"])
    p.add_argument("--path", action="append")
    p.add_argument("--expect-sha256", action="append")
    p.add_argument("--source", action="append")
    p.add_argument("--all", action="store_true")
    p.add_argument("--apply", action="store_true", help="Execute; without this flag only preview")
    p.add_argument("--confirmed-by-user", help="Required scope string when --apply is used")

    args = ap.parse_args()
    cli = find_cli(args.cli)
    if args.probe:
        if not cli:
            print(json.dumps({
                "installed": False,
                "hint": "Install Sims 4 Mod Sieve from its official GitHub releases, or pass --cli <path> / set SIMS4_SIEVE_CLI.",
            }, ensure_ascii=False, indent=2))
            return 0
        res = run_cli(cli, ["--help"])
        print(json.dumps({"installed": True, "path": str(cli), "help_exit": res["exit_code"], "help_head": res["stdout"][:1500]}, ensure_ascii=False, indent=2))
        return 0
    if not cli:
        print("Sims4ModSieve.Cli.exe not found. Install from official GitHub releases or pass --cli.", file=sys.stderr)
        return 2
    if not args.command:
        ap.print_help()
        return 0

    cmd_args = [args.command]
    scan_cmds = ("scan-duplicates", "scan-conflicts", "scan-scripts")
    if args.command in scan_cmds or args.command == "check-health":
        if args.mods_root:
            cmd_args += ["--mods-root", args.mods_root]
        if args.command in scan_cmds:
            for v in args.source or []:
                cmd_args += ["--source", v]
            for flag, vals in (("--severity", [args.severity] if args.severity else []),
                               ("--kind", args.kind or []),
                               ("--path-contains", args.path_contains or [])):
                for v in vals:
                    cmd_args += [flag, v]
        if args.command == "check-health":
            if args.tray:
                cmd_args.append("--tray")
            if args.tray_root:
                cmd_args += ["--tray-root", args.tray_root]
        if args.summary_only:
            cmd_args.append("--summary-only")
        if args.limit is not None:
            cmd_args += ["--limit", str(args.limit)]
        cmd_args += ["--json", args.json_out] if (args.json_out and not args.to_stdout) else ["--json", "-"]
        result = run_cli(cli, cmd_args)
        if args.json_out and not args.to_stdout:
            report_path = Path(args.json_out)
            if report_path.is_file():
                try:
                    result["json"] = json.loads(report_path.read_text(encoding="utf-8", errors="replace"))
                    result["report_path"] = str(report_path)
                except json.JSONDecodeError:
                    result["report_parse_error"] = str(report_path)
        result["level_hints"] = level_hints_from_report(result)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["ok"] else 4

    if args.command == "analyze-logs":
        if args.logs_root:
            cmd_args += ["--logs-root", args.logs_root]
        if args.mods_root:
            cmd_args += ["--mods-root", args.mods_root]
        cmd_args += ["--json", "-"]
        print(json.dumps(run_cli(cli, cmd_args), ensure_ascii=False, indent=2))
        return 0

    if args.command in ("list-disabled", "guide"):
        if args.command == "list-disabled":
            cmd_args += ["--json", "-"]
        print(json.dumps(run_cli(cli, cmd_args), ensure_ascii=False, indent=2))
        return 0

    if args.command == "config":
        cmd_args += [args.action]
        if args.value:
            cmd_args.append(args.value)
        print(json.dumps(run_cli(cli, cmd_args), ensure_ascii=False, indent=2))
        return 0

    if args.command in ("tray", "game-index"):
        cmd_args += [args.action]
        if args.game_root:
            cmd_args += ["--game-root", args.game_root]
        print(json.dumps(run_cli(cli, cmd_args), ensure_ascii=False, indent=2))
        return 0

    if args.command == "action":
        if args.apply and not args.confirmed_by_user:
            print("REFUSED: --apply requires --confirmed-by-user '<授权范围说明>'.", file=sys.stderr)
            return 3
        cmd_args = [args.name]
        for p in args.path or []:
            cmd_args += ["--path", p]
        for h in args.expect_sha256 or []:
            cmd_args += ["--expect-sha256", h]
        for s in args.source or []:
            cmd_args += ["--source", s]
        if args.all:
            cmd_args.append("--all")
        if args.apply:
            cmd_args.append("--apply")
        cmd_args += ["--json", "-"]
        result = run_cli(cli, cmd_args)
        result["mode"] = "APPLY" if args.apply else "PREVIEW_ONLY"
        result["authorized_scope"] = args.confirmed_by_user if args.apply else None
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["ok"] else 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
