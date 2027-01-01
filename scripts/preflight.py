#!/usr/bin/env python3
"""Pre-install check for The Sims 4 mod files. Read-only: never moves or modifies anything.

Given one or more downloaded mod files/directories (kept OUTSIDE Mods), report:
  - binary / archive sanity (DBPF header, ts4script zip, unextracted archives, 0-byte files)
  - collisions with files already in Mods (same name, same stem, similar name tokens)
  - whether the file is currently placed too deep inside Mods
  - a suggested install target relative to Mods
"""

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import pick_mods_root, pick_user_dir, read_text  # noqa: E402

ARCHIVE_EXTS = {".zip", ".rar", ".7z", ".001"}
TRAY_EXTS = {".trayitem", ".householdbinary", ".blueprint", ".hhi", ".sgi"}
SCRIPT_EXT = ".ts4script"
PACKAGE_EXT = ".package"
STOPWORDS = {
    "sims", "sim", "mod", "mods", "package", "script", "update", "updated",
    "version", "compatible", "patch", "fixed", "fix",
}


def finding(level, code, message):
    return {"level": level, "code": code, "message": message}


def tokenize(name):
    stem = re.sub(r"\.[a-z0-9]+$", "", name.lower())
    return {t for t in re.split(r"[^a-z0-9]+", stem) if len(t) >= 4 and t not in STOPWORDS}


def build_mod_index(mods_root):
    index = {"names": {}, "stems": {}, "tokens": {}}
    if not mods_root or not mods_root.is_dir():
        return index
    for p in mods_root.rglob("*"):
        if not p.is_file() or p.suffix.lower() not in (PACKAGE_EXT, SCRIPT_EXT):
            continue
        rel = str(p.relative_to(mods_root))
        names = index["names"].setdefault(p.name.lower(), [])
        if len(names) < 5:
            names.append(rel)
        stems = index["stems"].setdefault(p.stem.lower(), [])
        if len(stems) < 5:
            stems.append(rel)
        for t in tokenize(p.name):
            bucket = index["tokens"].setdefault(t, [])
            if len(bucket) < 200:
                bucket.append(p.name)
    return index


def check_package(path):
    findings = []
    size = path.stat().st_size
    if size == 0:
        return [finding("block", "zero_byte", "0 字节文件，必然损坏，只能重新下载")]
    with path.open("rb") as fh:
        head = fh.read(4)
    if head != b"DBPF":
        findings.append(finding("block", "invalid_package_header",
                                f"文件头不是 DBPF（实际 {head!r}），可能是压缩包、改名文件或截断文件"))
    elif size < 96:
        findings.append(finding("block", "suspiciously_small",
                                f"仅 {size} 字节，连 DBPF 头部都放不下，判定截断"))
    else:
        findings.append(finding("ok", "package_ok", "DBPF 头部正常"))
    return findings


def check_script(path):
    findings = []
    if not zipfile.is_zipfile(path):
        findings.append(finding("block", "invalid_script_archive",
                                ".ts4script 应为 zip 容器，当前无法解包（可能未解压外层压缩包或文件损坏）"))
        return findings
    try:
        with zipfile.ZipFile(path) as z:
            entries = z.namelist()
    except zipfile.BadZipFile:
        findings.append(finding("block", "bad_script_zip", ".ts4script 压缩容器损坏，只能重新下载"))
        return findings
    code = [e for e in entries if e.lower().endswith((".py", ".pyc"))]
    if not code:
        findings.append(finding("warn", "script_no_code", "脚本包里没找到 .py/.pyc，可能不是可执行脚本"))
    else:
        findings.append(finding("ok", "script_ok", f"脚本容器正常，含 {len(code)} 个代码文件"))
    return findings


def check_archive(path):
    findings = []
    if zipfile.is_zipfile(path):
        try:
            with zipfile.ZipFile(path) as z:
                inner = z.namelist()
        except zipfile.BadZipFile:
            return [finding("block", "bad_zip", "压缩包损坏，无法解压")]
        pkgs = [e for e in inner if e.lower().endswith(PACKAGE_EXT)]
        scripts = [e for e in inner if e.lower().endswith(SCRIPT_EXT)]
        detail = f"压缩包内含 {len(pkgs)} 个 .package、{len(scripts)} 个 .ts4script"
        if scripts:
            detail += "；.ts4script 解压后只能放 Mods 根目录或 1 层子目录"
        findings.append(finding("block", "archive_not_extracted",
                                f"仍是压缩包，必须先解压到 Mods 外再预检；{detail}"))
        nested = [e for e in inner if e.lower().endswith((".zip", ".rar", ".7z"))]
        if nested:
            findings.append(finding("block", "nested_archive", "压缩包里还套着压缩包，解压后需再次预检"))
    else:
        findings.append(finding("block", "archive_not_extracted", "7z/rar 压缩包，需先解压到 Mods 外再预检"))
    return findings


def depth_inside_mods(path, mods_root):
    if not mods_root:
        return None
    try:
        rel = path.resolve().relative_to(mods_root.resolve())
    except (ValueError, OSError):
        return None
    return max(len(rel.parts) - 1, 0)


def max_package_depth(mods_root):
    if not mods_root or not (mods_root / "Resource.cfg").is_file():
        return 5
    depth = 0
    for line in read_text(mods_root / "Resource.cfg").splitlines():
        m = re.match(r"^PackedFile\s+((?:\*/)*)\*\.package\s*$", line.strip(), re.I)
        if m:
            depth = max(depth, m.group(1).count("*/"))
    return depth or 5


def similar_files(name, index):
    tokens = tokenize(name)
    if len(tokens) < 2:
        return []
    counts = {}
    for t in tokens:
        for other in index["tokens"].get(t, []):
            counts[other] = counts.get(other, 0) + 1
    scored = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return [n for n, c in scored if c >= 2 and c / len(tokens) >= 0.5][:3]


def scan_file(path, mods_root, index, pkg_depth):
    ext = path.suffix.lower()
    item = {
        "path": str(path),
        "name": path.name,
        "ext": ext,
        "size": path.stat().st_size,
        "verdict": "ok",
        "kind": "unknown",
        "findings": [],
        "suggested_target": None,
        "depth_if_inside_mods": depth_inside_mods(path, mods_root),
    }
    findings = item["findings"]

    if ext == PACKAGE_EXT:
        item["kind"] = "package"
        findings.extend(check_package(path))
        item["suggested_target"] = path.name
    elif ext == SCRIPT_EXT:
        item["kind"] = "script"
        findings.extend(check_script(path))
        item["suggested_target"] = path.name
    elif ext in ARCHIVE_EXTS or zipfile.is_zipfile(path):
        item["kind"] = "archive"
        findings.extend(check_archive(path))
    elif ext in TRAY_EXTS:
        item["kind"] = "tray"
        findings.append(finding("warn", "tray_file", "这是 Tray 包裹文件，应放 Tray 目录而不是 Mods"))
    else:
        findings.append(finding("warn", "unknown_extension",
                                f"不认识的扩展名 {ext or '(无)'}，游戏通常不会加载"))

    if item["kind"] in ("package", "script"):
        name_l = path.name.lower()
        if name_l in index["names"]:
            findings.append(finding("warn", "exists_same_name",
                                    "Mods 里已有同名文件：" + "、".join(index["names"][name_l][:3])))
        elif path.stem.lower() in index["stems"]:
            findings.append(finding("warn", "same_stem_other_ext",
                                    "Mods 里有同名的另一种格式文件：" + "、".join(index["stems"][path.stem.lower()][:3])))
        else:
            sims = similar_files(path.name, index)
            if sims:
                findings.append(finding("warn", "similar_existing",
                                        "疑似同款/新旧版并存：" + "、".join(sims)))

    d = item["depth_if_inside_mods"]
    if d is not None:
        if item["kind"] == "script" and d > 1:
            findings.append(finding("block", "script_too_deep",
                                    f"该 .ts4script 目前在 Mods 内第 {d} 层，游戏读不到（最多 1 层）"))
        if item["kind"] == "package" and d > pkg_depth:
            findings.append(finding("block", "package_too_deep",
                                    f"该 .package 目前在 Mods 内第 {d} 层，超过 Resource.cfg 允许的 {pkg_depth} 层"))

    if any(f["level"] == "block" for f in findings):
        item["verdict"] = "block"
        item["suggested_target"] = None
    elif any(f["level"] == "warn" for f in findings):
        item["verdict"] = "warn"
    return item


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="只读预检待安装的 mod 文件（不会移动或修改任何文件）")
    ap.add_argument("--path", action="append", required=True, help="待预检的文件或目录，可重复；通常应在 Mods 外")
    ap.add_argument("--mods-root", default=None)
    ap.add_argument("--user-dir", default=None)
    ap.add_argument("--json", dest="json_out", default=None, help="JSON 报告输出路径，或 - 输出到 stdout")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    user_dir = pick_user_dir(args.user_dir)
    mods_root = pick_mods_root(args.mods_root, user_dir)
    index = build_mod_index(mods_root)
    pkg_depth = max_package_depth(mods_root)

    items = []
    for raw in args.path:
        p = Path(raw)
        if not p.exists():
            items.append({
                "path": str(p), "name": p.name, "ext": p.suffix.lower(), "size": 0,
                "verdict": "block", "kind": "missing",
                "findings": [finding("block", "not_found", "路径不存在")],
                "suggested_target": None, "depth_if_inside_mods": None,
            })
            continue
        targets = sorted(x for x in p.rglob("*") if x.is_file()) if p.is_dir() else [p]
        for f in targets:
            items.append(scan_file(f, mods_root, index, pkg_depth))

    summary = {
        "total": len(items),
        "block": sum(1 for i in items if i["verdict"] == "block"),
        "warn": sum(1 for i in items if i["verdict"] == "warn"),
        "ok": sum(1 for i in items if i["verdict"] == "ok"),
    }
    report = {
        "mods_root": str(mods_root) if mods_root else None,
        "package_depth_limit": pkg_depth,
        "summary": summary,
        "items": items,
        "note": "只读预检，未改动任何文件。安装属于文件改动，需按授权闸门取得用户确认，并记录 SHA-256 台账。",
    }

    if args.json_out == "-":
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        if args.json_out:
            Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.json_out).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        if not args.quiet:
            print(f"预检 {summary['total']} 个文件：block {summary['block']} / warn {summary['warn']} / ok {summary['ok']}")
            for it in items:
                mark = {"block": "[X]", "warn": "[!]", "ok": "[OK]"}[it["verdict"]]
                print(f"{mark} {it['name']}  ({it['size']} B)")
                for f in it["findings"]:
                    if f["level"] != "ok":
                        print(f"     - {f['code']}: {f['message']}")
                if it["suggested_target"]:
                    print(f"     -> 建议安装到 Mods/{it['suggested_target']}")

    return 3 if summary["block"] else (2 if summary["warn"] else 0)


if __name__ == "__main__":
    sys.exit(main())
