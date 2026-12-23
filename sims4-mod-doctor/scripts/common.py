#!/usr/bin/env python3
"""Shared environment discovery. No hardcoded personal paths, drive letters or usernames."""

import glob
import os
import re
from pathlib import Path

DOC_DIR_NAMES = ("Documents", "My Documents", "文档", "文档地址", "我的文档")
GAME_SUBDIRS = ("", "Games", "Games/The Sims 4", "Program Files/Electronic Arts", "Program Files (x86)/Electronic Arts")


def windows_documents():
    """Read the redirected Documents folder from Windows registry."""
    try:
        import winreg
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
        ) as key:
            raw, _ = winreg.QueryValueEx(key, "Personal")
            return Path(os.path.expandvars(raw))
    except Exception:
        return Path.home() / "Documents"


def existing_drives():
    return [Path(f"{letter}:\\") for letter in "CDEFGH" if Path(f"{letter}:\\").is_dir()]


def candidate_user_dirs():
    seen = set()
    out = []

    def add(p):
        p = Path(p)
        if p not in seen:
            seen.add(p)
            out.append(p)

    add(windows_documents() / "Electronic Arts" / "The Sims 4")
    add(Path.home() / "Documents" / "Electronic Arts" / "The Sims 4")
    for drive in existing_drives():
        for doc_name in DOC_DIR_NAMES:
            add(drive / doc_name / "Electronic Arts" / "The Sims 4")
    return out


def pick_user_dir(explicit=None):
    if explicit:
        p = Path(explicit)
        return p if p.is_dir() else None
    candidates = candidate_user_dirs()
    for p in candidates:
        if (p / "Mods").is_dir():
            return p
    for p in candidates:
        if p.is_dir():
            return p
    return None


def pick_mods_root(explicit=None, user_dir=None):
    if explicit:
        p = Path(explicit)
        return p if p.is_dir() else None
    ud = Path(user_dir) if user_dir else pick_user_dir()
    if ud and (ud / "Mods").is_dir():
        return ud / "Mods"
    return None


def _uninstall_locations():
    """Yield (kind, path) from both HKLM and HKCU uninstall registry keys."""
    try:
        import winreg
    except ImportError:
        return
    key_path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(hive, key_path) as root:
                for i in range(winreg.QueryInfoKey(root)[0]):
                    try:
                        with winreg.OpenKey(root, winreg.EnumKey(root, i)) as sub:
                            try:
                                name, _ = winreg.QueryValueEx(sub, "DisplayName")
                                loc, _ = winreg.QueryValueEx(sub, "InstallLocation")
                            except OSError:
                                continue
                            if not loc:
                                continue
                            low = str(name).lower()
                            if "mod sieve" in low or "sims4modsieve" in low:
                                yield ("sieve", Path(str(loc)))
                            elif "the sims 4" in low or "sims 4" in low:
                                yield ("game", Path(str(loc)))
                    except OSError:
                        continue
        except OSError:
            continue


def pick_game_root(explicit=None):
    if explicit:
        p = Path(explicit)
        return p if p.is_dir() else None
    candidates = [loc for kind, loc in _uninstall_locations() if kind == "game"]
    for drive in existing_drives():
        for sub in GAME_SUBDIRS:
            candidates.append(drive / sub / "The Sims 4")
    return next((p for p in candidates if (p / "Game" / "Bin" / "TS4_x64.exe").is_file()), None)


def find_sieve_cli(explicit=None):
    """Locate Sims4ModSieve.Cli.exe without assuming an install directory."""
    if explicit:
        p = Path(explicit)
        return p if p.is_file() else None
    env_path = os.environ.get("SIMS4_SIEVE_CLI")
    if env_path:
        p = Path(env_path)
        if p.is_file():
            return p
    candidates = []
    for base in (
        os.environ.get("LOCALAPPDATA", ""),
        os.environ.get("PROGRAMFILES", ""),
        os.environ.get("PROGRAMFILES(X86)", ""),
        os.environ.get("USERPROFILE", ""),
    ):
        if base:
            candidates.append(Path(base) / "Programs" / "Sims4ModSieve" / "Sims4ModSieve.Cli.exe")
            candidates.append(Path(base) / "Sims4ModSieve" / "Sims4ModSieve.Cli.exe")
    for kind, loc in _uninstall_locations():
        if kind == "sieve":
            candidates.append(loc / "Sims4ModSieve.Cli.exe")
    for p in candidates:
        if p.is_file():
            return p
    return None


def default_state_dir(user_dir=None):
    ud = Path(user_dir) if user_dir else pick_user_dir()
    if ud:
        return ud / "_repair_master"
    return Path.home() / ".sims4_mod_doctor"


def read_text(path, limit=None):
    raw = Path(path).read_bytes()
    for enc in ("utf-16", "utf-8-sig", "utf-8", "gbk"):
        try:
            text = raw.decode(enc)
            if "\x00" not in text:
                return text[:limit] if limit else text
        except UnicodeDecodeError:
            continue
    fallback = raw.decode("utf-8", errors="replace")
    return fallback[:limit] if limit else fallback
