#!/usr/bin/env python3
"""Read-only environment probe for The Sims 4 mod repair.

Auto-detects redirected Documents, game install, options, Resource.cfg depth,
Mods / Tray / saves inventory and installed diagnostic tools.
"""

import argparse
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import pick_game_root, pick_user_dir, read_text, windows_documents  # noqa: E402


def parse_ini(path):
    out = {}
    if not path.is_file():
        return out
    for line in read_text(path).splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out[k.strip().lower()] = v.strip()
    return out


def resource_cfg_depth(path):
    if not path.is_file():
        return {"present": False, "max_package_depth": 0, "lines": []}
    lines = [l.strip() for l in read_text(path).splitlines() if l.strip()]
    depth = 0
    for line in lines:
        if not line.lower().startswith("packedfile"):
            continue
        m = re.search(r"^PackedFile\s+((?:\*/)*)\*\.package$", line, re.I)
        if m:
            depth = max(depth, m.group(1).count("*/"))
    return {"present": True, "max_package_depth": depth, "lines": lines}


def scan_mods(mods_dir):
    result = {
        "path": str(mods_dir),
        "total_files": 0,
        "by_extension": {},
        "total_bytes": 0,
        "zero_byte_files": [],
        "archives_in_mods": [],
        "scripts_too_deep": [],
        "top_level_dirs": [],
        "max_depth": 0,
    }
    if not mods_dir.is_dir():
        return result
    exts = Counter()
    for root, dirs, files in os.walk(mods_dir):
        rel = Path(root).relative_to(mods_dir)
        depth = 0 if str(rel) == "." else len(rel.parts)
        result["max_depth"] = max(result["max_depth"], depth)
        if depth == 0:
            result["top_level_dirs"] = sorted(dirs)
        for name in files:
            p = Path(root) / name
            try:
                size = p.stat().st_size
            except OSError:
                continue
            result["total_files"] += 1
            result["total_bytes"] += size
            ext = p.suffix.lower()
            exts[ext or "(none)"] += 1
            if size == 0 and ext in (".package", ".ts4script"):
                result["zero_byte_files"].append(str(p.relative_to(mods_dir)))
            if ext in (".zip", ".rar", ".7z", ".tar", ".gz"):
                result["archives_in_mods"].append(str(p.relative_to(mods_dir)))
            if ext == ".ts4script" and depth > 1:
                result["scripts_too_deep"].append(str(p.relative_to(mods_dir)))
    result["by_extension"] = dict(exts.most_common())
    result["total_mb"] = round(result["total_bytes"] / 1048576, 1)
    return result


def count_files(directory, extensions=None):
    if not directory or not directory.is_dir():
        return 0
    n = 0
    for _, _, files in os.walk(directory):
        for f in files:
            if extensions is None or Path(f).suffix.lower() in extensions:
                n += 1
    return n


def probe(game_root, user_dir):
    data = {
        "windows_documents": str(windows_documents()),
        "game_root": str(game_root) if game_root else None,
        "user_dir": str(user_dir) if user_dir else None,
    }
    if game_root:
        exe = game_root / "Game" / "Bin" / "TS4_x64.exe"
        data["game_executable"] = str(exe) if exe.is_file() else None
        data["game_bin_version"] = None
        if exe.is_file():
            try:
                import win32api  # optional
                info = win32api.GetFileVersionInfo(str(exe), "\\")
                data["game_bin_version"] = info["FileVersion"]
            except Exception:
                pass
    if not user_dir:
        return data
    ver = user_dir / "GameVersion.txt"
    data["game_version_txt"] = read_text(ver).strip() if ver.is_file() else None
    options = parse_ini(user_dir / "Options.ini")
    data["options"] = {
        k: options.get(k)
        for k in ("modsdisabled", "scriptmodsenabled", "showmodliststartup", "onlineaccess")
    }
    data["resource_cfg"] = resource_cfg_depth(user_dir / "Mods" / "Resource.cfg")
    data["mods"] = scan_mods(user_dir / "Mods")
    data["saves"] = {
        "path": str(user_dir / "saves"),
        "save_files": count_files(user_dir / "saves", {".save"}),
    }
    data["tray"] = {
        "path": str(user_dir / "Tray"),
        "trayitem": count_files(user_dir / "Tray", {".trayitem"}),
        "householdbinary": count_files(user_dir / "Tray", {".householdbinary"}),
        "blueprint": count_files(user_dir / "Tray", {".blueprint"}),
    }
    data["reports"] = {
        "be_html": sorted(p.name for p in user_dir.glob("BE-*Report*.html")),
        "last_exception": sorted(p.name for p in user_dir.glob("lastException*.txt")),
        "last_ui_exception": sorted(p.name for p in user_dir.glob("lastUIException*.txt")),
        "quarantine_dirs": sorted(
            p.name for p in user_dir.iterdir()
            if p.is_dir() and ("Quarantine" in p.name or "-Fix-" in p.name)
        ),
    }
    be_hits = sorted((user_dir / "Mods").glob("Tmex-*BetterExceptions*.ts4script"))
    data["better_exceptions"] = {
        "installed": bool(be_hits),
        "path": str(be_hits[0]) if be_hits else None,
        "size": be_hits[0].stat().st_size if be_hits else None,
    }
    return data


def main():
    ap = argparse.ArgumentParser(description="Read-only Sims 4 environment probe")
    ap.add_argument("--game-root")
    ap.add_argument("--user-dir")
    ap.add_argument("--json", help="Write JSON report to this path")
    args = ap.parse_args()
    data = probe(pick_game_root(args.game_root), pick_user_dir(args.user_dir))
    text = json.dumps(data, ensure_ascii=False, indent=2)
    if args.json:
        out = Path(args.json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"Wrote {out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
