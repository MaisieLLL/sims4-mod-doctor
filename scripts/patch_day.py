#!/usr/bin/env python3
"""Patch-day one-shot check for The Sims 4. READ-ONLY: never touches mod files.

Combines three evidence sources into one report:
  1. Better Exceptions reports / lastException  (what actually broke at runtime)
  2. Sims 4 Mod Sieve static scan               (damaged files, script collisions, health)
  3. User-supplied compatibility table (CSV/JSON) (what the community already flagged)

Outputs:
  - patch_day.json        structured findings, must-fix list, update order
  - patch_day_brief.md    human-facing brief (Chinese)

File changes (`.off` disable, replacing a mod, etc.) are NEVER performed here.
They require the authorization gate and must go through sieve_adapter.py action.
"""

import argparse
import csv
import datetime
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    default_state_dir,
    find_sieve_cli,
    pick_mods_root,
    pick_user_dir,
    read_text,
)

MOD_EXTS = (".package", ".ts4script")
REF_RE = re.compile(r"[^\s\"'<>|,;()]+\.(?:package|ts4script|py|pyc|xml|trayitem)", re.I)

STATUS_RANK = {"broken": 4, "obsolete": 3, "minor": 2, "unknown": 1, "updated": 0}
STATUS_LABEL = {
    "broken": "Broken（失效）",
    "obsolete": "Obsolete（过时/停更）",
    "minor": "Minor Issue(s)（有小问题）",
    "updated": "Updated（已适配）",
    "unknown": "Unknown（未收录/不清楚）",
    "unlisted": "未收录",
}
LEVEL_LABEL = {"must_fix": "必坏（L0，必须处理）", "maybe": "可能坏（L1，先看有没有新版）"}

# Name hints only; used to guess update order, never to decide deletion.
FRAMEWORK_HINTS = (
    "mccc", "mc_cmd", "mc-cmd", "mc command", "mc_command",
    "betterexception", "better exception", "better-exception",
    "xml injector", "xmlinjector", "xml_injector",
    "shared_library", "shared library", "sharedlibrary",
    "lot51_core", "lot51 core", "lot51core",
    "core_library", "core library",
    "modding_toolkit", "modding toolkit", "tuning_tool", "tuning tool",
    "script_library", "scripting_library", "script library",
    "injection", "common_lib", "commonlib",
)
UI_TOKENS = {
    "ui", "cas", "hud", "panel", "interface", "menu", "tooltip", "cursor",
    "font", "window", "overlay", "notification", "notifications", "widget",
    "widgets", "sidebar", "button", "buttons",
}
CC_TOKENS = {
    "hair", "hairstyle", "hairstyles", "top", "tops", "bottom", "bottoms",
    "pants", "skirt", "dress", "shoes", "heels", "boots", "skin", "skins",
    "makeup", "lipstick", "eyeshadow", "eyeliner", "eyelashes", "brows",
    "blush", "nails", "clothes", "clothing", "outfit", "outfits",
    "accessory", "accessories", "furniture", "decor", "decoration",
    "recolor", "recolors", "alpha", "clay", "slider", "sliders",
}
CATEGORY_MAP = {
    "framework": "framework", "core": "framework", "前置": "framework", "框架": "framework", "library": "framework",
    "script": "script", "脚本": "script",
    "ui": "ui", "cas": "ui", "界面": "ui",
    "cc": "cc", "cas_cc": "cc", "外观": "cc", "服饰": "cc", "物品": "cc",
    "gameplay": "gameplay", "玩法": "gameplay", "content": "gameplay", "functional": "gameplay",
}

BATCHES = [
    ("framework", "第 1 批 · 先更：诊断与前置框架",
     "MCCC / Better Exceptions / XML Injector / 核心库等。它们被大量 mod 依赖，不先更，后面的报错都不可信。"),
    ("script", "第 2 批 · 再更：脚本核心（.ts4script）",
     "功能与玩法大修脚本。补丁日失效最多的就是这一层，更新后先跑一次再进下一批。"),
    ("package", "第 3 批 · 后更：UI 与玩法包（.package）",
     "UI 调整、玩法调参、职业/互动/特征类 package。外观类以外的 package 大多在这一层。"),
    ("cc", "第 4 批 · 最后：外观 CC（一般可不动）",
     "发型、服装、妆容、家具等纯外观内容通常不随补丁失效，可以留到最后再处理。"),
]


def iso_now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def load_json(path):
    p = Path(path)
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8", errors="replace"))
    except (json.JSONDecodeError, OSError):
        return None


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def base_lower(p):
    return Path(str(p).replace("\\", "/")).name.lower()


def stem_lower(name):
    return re.sub(r"\.[a-z0-9]+$", "", name.lower())


def loose_key(name):
    """Aggressive normalisation used only for the last-resort compat match."""
    n = stem_lower(name)
    n = re.sub(r"^[!\[\]\(\)\-_ .]+", "", n)
    n = re.sub(r"[\(\[].*?[\)\]]", "", n)
    n = re.sub(r"[_\-\s\.]+", "", n)
    n = re.sub(r"(chs|cht|cn|zh|chinese|translation|汉化|汉化版)$", "", n)
    return n


# --------------------------------------------------------------------------- #
# Mods scan
# --------------------------------------------------------------------------- #

def scan_mod_files(mods_root):
    files = []
    disabled = 0
    if not mods_root or not Path(mods_root).is_dir():
        return files, disabled
    root_path = Path(mods_root)
    for root, dirs, names in os.walk(root_path):
        for name in names:
            low = name.lower()
            if low.endswith(".off"):
                disabled += 1
                continue
            ext = os.path.splitext(low)[1]
            if ext not in MOD_EXTS:
                continue
            full = Path(root) / name
            try:
                st = full.stat()
            except OSError:
                continue
            files.append({
                "path": str(full),
                "rel": str(full.relative_to(root_path)),
                "name": name,
                "name_l": low,
                "stem_l": stem_lower(name),
                "ext": ext,
                "size": st.st_size,
                "mtime": st.st_mtime,
            })
    return files, disabled


# --------------------------------------------------------------------------- #
# Compatibility table
# --------------------------------------------------------------------------- #

def norm_header(h):
    return re.sub(r"[\s_\-./]+", "", str(h or "").strip().lower())


def pick_col(headers, candidates):
    normed = {norm_header(h): h for h in headers}
    for c in candidates:
        if norm_header(c) in normed:
            return normed[norm_header(c)]
    for c in candidates:
        nc = norm_header(c)
        for nh, orig in normed.items():
            if nc and nc in nh:
                return orig
    return None


def norm_status(raw):
    s = str(raw or "").strip().lower()
    if not s:
        return "unknown"
    for k in ("broken", "not working", "doesn't work", "does not work", "not compatible",
              "incompatible", "失效", "必坏", "不可用", "坏了", "不兼容", "无法使用", "不可玩"):
        if k in s:
            return "broken"
    for k in ("obsolete", "discontinued", "停更", "过时", "废弃", "淘汰", "停止更新", "不再更新"):
        if k in s:
            return "obsolete"
    for k in ("minor", "小问题", "部分可用", "部分失效", "有瑕疵", "issue", "warning"):
        if k in s:
            return "minor"
    for k in ("updated", "update", "compatible", "working", "fine", "good", "ok",
              "可用", "正常", "已更新", "已适配", "兼容"):
        if k in s:
            return "updated"
    for k in ("unknown", "未知", "未收录", "未确认", "tbd", "?"):
        if k in s:
            return "unknown"
    return "unknown"


def read_compat_csv(path):
    text = read_text(path)
    lines = [l for l in text.splitlines() if l.strip()]
    if not lines:
        return []
    delim = "\t" if ("\t" in lines[0] and "," not in lines[0]) else ","
    try:
        delim = csv.Sniffer().sniff(lines[0], delimiters=",\t;").delimiter
    except Exception:
        pass
    reader = csv.reader(lines, delimiter=delim)
    rows = list(reader)
    headers = rows[0]
    name_col = pick_col(headers, ["modname", "name", "file", "filename", "modfile", "mod",
                                  "模组名", "模组名称", "模组", "文件名", "名称", "模组文件名"])
    status_col = pick_col(headers, ["status", "state", "compatibility", "compat", "compatstatus",
                                    "patchstatus", "状态", "兼容状态", "兼容", "补丁状态", "兼容性"])
    upd_col = pick_col(headers, ["updated", "lastupdated", "update", "date", "lastupdate",
                                 "updatedate", "更新日期", "最后更新", "更新时间", "更新"])
    notes_col = pick_col(headers, ["notes", "note", "comment", "comments", "remark",
                                   "说明", "备注", "注意"])
    cat_col = pick_col(headers, ["category", "type", "kind", "分类", "类型", "类别"])
    link_col = pick_col(headers, ["link", "url", "source", "page", "链接", "地址", "发布页"])
    if not name_col:
        # Headerless fallback: first column = name, second = status.
        name_col = headers[0]
        status_col = status_col or (headers[1] if len(headers) > 1 else None)
    out = []
    for row in rows[1:]:
        if not row:
            continue
        rec = dict(zip(headers, row))
        name = (rec.get(name_col) or "").strip()
        if not name:
            continue
        out.append({
            "name": name,
            "status": norm_status(rec.get(status_col)) if status_col else "unknown",
            "raw_status": (rec.get(status_col) or "").strip() if status_col else "",
            "updated": (rec.get(upd_col) or "").strip() if upd_col else "",
            "notes": (rec.get(notes_col) or "").strip() if notes_col else "",
            "category": (rec.get(cat_col) or "").strip() if cat_col else "",
            "link": (rec.get(link_col) or "").strip() if link_col else "",
        })
    return out


def read_compat_json(path):
    data = json.loads(Path(path).read_text(encoding="utf-8", errors="replace"))
    items = data.get("mods") if isinstance(data, dict) else data
    out = []
    for it in items or []:
        if not isinstance(it, dict):
            continue
        name = it.get("name") or it.get("file") or it.get("filename") or it.get("mod")
        if not name:
            continue
        status = it.get("status") or it.get("compatibility") or it.get("state")
        out.append({
            "name": str(name).strip(),
            "status": norm_status(status),
            "raw_status": str(status or "").strip(),
            "updated": str(it.get("updated") or it.get("last_updated") or "").strip(),
            "notes": str(it.get("notes") or it.get("note") or "").strip(),
            "category": str(it.get("category") or it.get("type") or "").strip(),
            "link": str(it.get("link") or it.get("url") or "").strip(),
        })
    return out


def load_compat(paths):
    entries, sources = [], []
    for raw in paths or []:
        p = Path(raw)
        if not p.is_file():
            sources.append({"path": str(p), "loaded": False, "error": "file not found"})
            continue
        try:
            part = read_compat_json(p) if p.suffix.lower() == ".json" else read_compat_csv(p)
            for e in part:
                e["source_file"] = str(p)
            entries.extend(part)
            sources.append({"path": str(p), "loaded": True, "entries": len(part)})
        except Exception as exc:  # noqa: BLE001
            sources.append({"path": str(p), "loaded": False, "error": str(exc)[:200]})
    return entries, sources


def build_compat_index(entries):
    """One best (most severe) compat entry per index key.

    - name index: exact basename
    - stem index: keyed by (ext, stem); an entry that specifies an extension only
      matches that extension, an entry without an extension matches any extension
    - loose index: same (ext, loose) rule
    """
    index = {"name": {}, "stem": {}, "loose": {}}

    def put(bucket, key, e):
        rank = STATUS_RANK.get(e["status"], 0)
        cur = bucket.get(key)
        if cur is None or rank > STATUS_RANK.get(cur["status"], 0):
            bucket[key] = e

    for e in entries:
        raw = str(e["name"]).strip()
        has_ext = bool(re.search(r"\.(package|ts4script)$", raw, re.I))
        ext = raw.lower()[-9:] if raw.lower().endswith(".ts4script") else (".package" if has_ext else "")
        base = base_lower(raw)
        stem = stem_lower(base)
        loose = loose_key(raw)
        put(index["name"], base, e)
        put(index["stem"], (ext, stem), e)
        if len(loose) >= 6:
            put(index["loose"], (ext, loose), e)
    return index


def match_compat(file_item, index):
    fname, fstem, fext = file_item["name_l"], file_item["stem_l"], file_item["ext"]
    e = index["name"].get(fname)
    if e:
        return e, "exact"
    for key in ((fext, fstem), ("", fstem)):
        e = index["stem"].get(key)
        if e:
            return e, "stem"
    lk = loose_key(fname)
    if len(lk) >= 6:
        for key in ((fext, lk), ("", lk)):
            e = index["loose"].get(key)
            if e:
                return e, "loose"
    return None, None


# --------------------------------------------------------------------------- #
# Evidence collection
# --------------------------------------------------------------------------- #

def parse_confidence(raw):
    if raw is None:
        return None
    m = re.search(r"(\d+(?:\.\d+)?)", str(raw))
    return float(m.group(1)) if m else None


def extract_file_refs(text):
    if not text:
        return []
    seen, out = set(), []
    for m in REF_RE.finditer(text):
        tok = m.group(0).strip("\"'").replace("\\", "/").split("/")[-1]
        if tok.lower() not in seen:
            seen.add(tok.lower())
            out.append(tok)
    return out


def _report_unmatched(ref, source):
    """Keep unmatched clues useful: drop game-internal .py modules from the mentioned list."""
    low = str(ref).lower()
    if low.endswith((".package", ".ts4script")):
        return True
    return source == "be_possible_cause"


def _adapter_json(raw):
    if isinstance(raw, dict) and "json" in raw and isinstance(raw["json"], (dict, list)):
        return raw["json"]
    return raw


def collect_sources(args, user_dir, mods_root, out_dir, cli):
    """Load BE / Sieve evidence from a prior diagnostics dir, else run them live."""
    diag = Path(args.diagnostics) if args.diagnostics else None
    be = conflicts = health = logs = None
    notes, sieve_note = [], None

    if args.no_sieve and not diag:
        notes.append("已按 --no-sieve 跳过 Sieve 静态扫描")
    if diag and (diag / "be_evidence.json").is_file():
        be = load_json(diag / "be_evidence.json")
        notes.append(f"BE 证据复用自 {diag / 'be_evidence.json'}")
    elif user_dir:
        try:
            import be_parser
            be = be_parser.collect(str(user_dir))
            write_json(out_dir / "be_evidence.json", be)
        except Exception as exc:  # noqa: BLE001
            notes.append(f"BE 解析失败：{exc}")
    else:
        notes.append("未定位到用户数据目录，BE 证据缺失")

    if diag:
        c = diag / "conflicts.json"
        if c.is_file():
            conflicts = load_json(c)
        for name in ("health_adapter.json", "health.json"):
            h = diag / name
            if h.is_file():
                health = _adapter_json(load_json(h))
                break
        for name in ("logs_adapter.json", "logs.json"):
            l = diag / name
            if l.is_file():
                logs = _adapter_json(load_json(l))
                break

    if conflicts is None and cli and mods_root and not args.no_sieve:
        import sieve_adapter
        mods_arg = ["--mods-root", str(mods_root)]
        r = sieve_adapter.run_cli(cli, ["check-health"] + mods_arg + ["--json", str(out_dir / "health.json")])
        if (out_dir / "health.json").is_file():
            health = load_json(out_dir / "health.json")
        else:
            sieve_note = f"check-health 无输出：{(r.get('stderr') or r.get('error') or '')[:200]}"
        r = sieve_adapter.run_cli(
            cli,
            ["scan-conflicts", "--source", str(mods_root), "--mods-root", str(mods_root),
             "--json", str(out_dir / "conflicts.json")],
        )
        if (out_dir / "conflicts.json").is_file():
            conflicts = load_json(out_dir / "conflicts.json")
        else:
            sieve_note = f"scan-conflicts 无输出：{(r.get('stderr') or r.get('error') or '')[:200]}"
        r = sieve_adapter.run_cli(cli, ["analyze-logs", "--logs-root", str(user_dir), "--mods-root", str(mods_root), "--json", "-"])
        if isinstance(r.get("json"), dict):
            logs = r["json"]
            write_json(out_dir / "logs.json", logs)
    elif conflicts is None and not args.no_sieve and not cli:
        sieve_note = "未检测到 Sims 4 Mod Sieve CLI，静态扫描跳过（可用 --diagnostics 复用已有扫描结果）"

    info = {
        "be_reports": (be or {}).get("report_count"),
        "sieve": None,
        "health_issues": None,
        "notes": notes + ([sieve_note] if sieve_note else []),
    }
    if conflicts:
        info["sieve"] = {
            "group_count": conflicts.get("groupCount"),
            "severity_counts": conflicts.get("severityCounts"),
            "discovered_files": conflicts.get("discoveredFileCount"),
        }
    if health:
        info["health_issues"] = health.get("issueCount")
    return be or {}, conflicts or {}, health or {}, logs or {}, info


# --------------------------------------------------------------------------- #
# Patch state (game version baseline)
# --------------------------------------------------------------------------- #

def read_game_version(user_dir, be):
    text = None
    if user_dir:
        ver = Path(user_dir) / "GameVersion.txt"
        if ver.is_file():
            text = read_text(ver)
    if text:
        m = re.search(r"\d+(?:\.\d+)+", text.replace("\x00", " "))
        if m:
            return m.group(0)
        cleaned = text.replace("\x00", "").strip()
        if cleaned:
            return cleaned
    latest = be.get("latest_full") or {}
    gv = latest.get("game_version")
    if gv:
        return str(gv).split("-")[0]
    return None


# --------------------------------------------------------------------------- #
# Classification
# --------------------------------------------------------------------------- #

def tokenize(name):
    return {t for t in re.split(r"[^a-z0-9]+", name.lower()) if t}


def classify_tier(file_item, compat_entry):
    name_l = file_item["name_l"]
    ext = file_item["ext"]
    if compat_entry and compat_entry.get("category"):
        cat = compat_entry["category"].strip().lower()
        for k, v in CATEGORY_MAP.items():
            if k in cat:
                return v, f"兼容表分类为 {compat_entry['category']}"
    normed = re.sub(r"[_\-\s]+", " ", name_l)
    for hint in FRAMEWORK_HINTS:
        h = hint if " " in hint else hint.replace("_", " ")
        if h in normed or hint in name_l:
            return "framework", "文件名符合前置/框架特征"
    if ext == ".ts4script":
        return "script", ".ts4script 脚本"
    toks = tokenize(name_l)
    if toks & UI_TOKENS or re.search(r"(^|[^a-z])ui([^a-z]|$)", name_l):
        return "ui", "文件名含 UI/CAS 类关键词"
    if toks & CC_TOKENS:
        return "cc", "文件名含外观/CC 类关键词"
    return "gameplay", "功能/玩法 package"


def pick_action(level, evs, compat):
    sources = {e["source"] for e in evs}
    if level == "must_fix":
        if compat and compat["status"] == "obsolete":
            return "已停更/过时：移除或找替代，先 .off 禁用"
        if "be_broken" in sources or "sieve_damaged" in sources:
            return "换新版或重下；新版到位前先 .off 禁用"
        if "compat" in sources:
            return "换新版；新版到位前先 .off 禁用"
        if "be_possible_cause" in sources:
            return "先 .off 禁用验证，确认后换新版"
        return "换新版；新版到位前先 .off 禁用"
    if "sieve_script_collision" in sources:
        return "脚本模块碰撞：确认保留哪份 / 更新到配套版本；必要时 .off 验证"
    if "sieve_abnormal" in sources:
        return "先看有新版本；无新版则 .off 验证"
    if compat and compat["status"] == "minor":
        return "兼容表标为有小问题：先看有无新版，再决定 .off 或观察"
    return "先看是否有新版；补丁日窗口内可 .off 观察"


def evidence_text(ev):
    src = ev["source"]
    detail = ev.get("detail") or ""
    return f"{src}：{detail}" if detail else src


def build_findings(be, conflicts, health, logs, compat_entries, compat_index,
                   mod_files):
    by_rel = {f["rel"]: f for f in mod_files}
    by_name = defaultdict(list)
    by_stem = defaultdict(list)
    by_loose = defaultdict(list)
    for f in mod_files:
        by_name[f["name_l"]].append(f)
        by_stem[f["stem_l"]].append(f)
        lk = loose_key(f["name"])
        if len(lk) >= 6:
            by_loose[lk].append(f)

    ev_by_rel = defaultdict(list)
    unmatched_refs = []

    def resolve(ref):
        r = str(ref).strip().strip("\"'").replace("\\", "/")
        name = r.split("/")[-1].lower()
        if name in by_name:
            return by_name[name], "exact"
        st = stem_lower(name)
        if st in by_stem:
            return by_stem[st], "stem"
        if name.endswith((".py", ".pyc", ".xml")):
            return [], None
        lk = loose_key(name)
        if len(lk) >= 6 and lk in by_loose:
            return by_loose[lk], "loose"
        if len(st) >= 7:
            hits = [f for f in mod_files if st in f["stem_l"]]
            if len(hits) <= 5:
                return hits, "substring"
        return [], None

    def add_ref(ref, source, strength, detail):
        hits, _how = resolve(ref)
        if not hits:
            if ref and _report_unmatched(ref, source):
                unmatched_refs.append({"ref": str(ref), "source": source, "detail": detail})
            return
        for f in hits:
            ev_by_rel[f["rel"]].append({"source": source, "strength": strength, "detail": detail})

    # ---- BE ----
    full = be.get("latest_full") or {}
    conf = parse_confidence(full.get("confidence"))
    for ref in extract_file_refs(full.get("broken_mods_excerpt") or ""):
        add_ref(ref, "be_broken", "strong", "BE 报告 Broken Mods 段列出该文件")
    for ref in extract_file_refs(full.get("mods_explicitly_mentioned") or ""):
        add_ref(ref, "be_mentioned", "medium", "BE「Mods Explicitly Mentioned in Exception」点名")
    cause = (full.get("possible_cause") or "").strip()
    if cause:
        refs = extract_file_refs(cause)
        if not refs and re.search(r"\.\w+$", cause):
            refs = [cause]
        strength = "strong" if (conf is not None and conf >= 70) else "medium"
        detail = f"BE 可能原因 {conf:.0f}%" if conf is not None else "BE 可能原因"
        if refs:
            for ref in refs:
                add_ref(ref, "be_possible_cause", strength, detail)
        else:
            unmatched_refs.append({"ref": cause, "source": "be_possible_cause", "detail": detail})

    ui = be.get("latest_ui") or {}
    if ui.get("detection_type") and "ALL" not in ui["detection_type"].upper():
        for row in ui.get("ui_mods", []) or []:
            p = row.get("path") if isinstance(row, dict) else str(row)
            if p:
                add_ref(base_lower(p), "be_ui", "medium",
                        f"BE UI 报告锁定（{ui.get('detection_type')}）")

    # ---- lastException via Sieve analyze-logs ----
    for clue in logs.get("clues", []) or []:
        scripts = set()
        for occ in clue.get("occurrences", []) or []:
            for fr in occ.get("frames", []) or []:
                for sm in fr.get("scriptMods", []) or []:
                    if isinstance(sm, dict):
                        sm = sm.get("path")
                    if sm:
                        scripts.add(str(sm))
        exc = f"{clue.get('exceptionType') or '异常'}：{str(clue.get('exceptionMessage') or '')[:120]}"
        for s in scripts:
            add_ref(base_lower(s), "be_log", "medium",
                    f"lastException 调用栈提到（{exc}，{clue.get('count') or '?'} 次）")

    # ---- Sieve conflicts ----
    for g in conflicts.get("groups", []) or []:
        kind = g.get("kind")
        if kind == "damaged_file":
            for f in g.get("files", []) or []:
                add_ref(base_lower(f.get("path", "")), "sieve_damaged", "strong",
                        "Sieve 判定文件损坏（二进制损坏只能重下）")
        elif kind == "script_collision":
            module = g.get("topLevelName") or "?"
            for f in g.get("files", []) or []:
                add_ref(base_lower(f.get("path", "")), "sieve_script_collision", "medium",
                        f"脚本模块 `{module}` 与其它 mod 同名但内容不同")

    # ---- Sieve health (abnormal only) ----
    for sec in health.get("sections", []) or []:
        for iss in sec.get("issues", []) or []:
            if iss.get("severity") != "abnormal":
                continue
            add_ref(iss.get("path", ""), "sieve_abnormal", "strong",
                    f"健康检查异常：{iss.get('kind')} — {iss.get('message') or ''}")

    # ---- compatibility table ----
    compat_for_file = {}
    compat_hits = defaultdict(list)  # entry id -> files
    for f in mod_files:
        entry, how = match_compat(f, compat_index)
        if not entry:
            continue
        compat_for_file[f["rel"]] = {"entry": entry, "match": how}
        compat_hits[id(entry)].append(f)
        st = entry["status"]
        if st in ("broken", "obsolete"):
            ev_by_rel[f["rel"]].append({
                "source": "compat", "strength": "strong",
                "detail": f"兼容状态表标为 {entry['raw_status'] or entry['status']}",
            })
        elif st == "minor":
            ev_by_rel[f["rel"]].append({
                "source": "compat", "strength": "medium",
                "detail": f"兼容状态表标为 {entry['raw_status'] or entry['status']}",
            })

    # ---- merge into findings ----
    findings = []
    for rel, evs in ev_by_rel.items():
        f = by_rel.get(rel)
        if not f:
            continue
        strength_set = {e["strength"] for e in evs}
        sources = {e["source"] for e in evs}
        if "strong" in strength_set:
            level = "must_fix"
        elif sources == {"sieve_script_collision"}:
            # Long-standing shared-module collisions are not patch-day breakage.
            # They stay out of the must/maybe lists and out of the update order.
            level = "watch"
        else:
            level = "maybe"
        cinfo = compat_for_file.get(rel)
        entry = cinfo["entry"] if cinfo else None
        tier, tier_reason = classify_tier(f, entry)
        # de-dup identical evidence details
        seen, evs_clean = set(), []
        for e in evs:
            k = (e["source"], e["detail"])
            if k in seen:
                continue
            seen.add(k)
            evs_clean.append(e)
        findings.append({
            "name": f["name"],
            "paths": [f["rel"]],
            "level": level,
            "tier": tier,
            "tier_reason": tier_reason,
            "compat_status": entry["status"] if entry else "unlisted",
            "compat_raw_status": entry["raw_status"] if entry else "",
            "compat_match": cinfo["match"] if cinfo else None,
            "evidence": evs_clean,
            "action": pick_action(level, evs_clean, entry),
        })

    # paths can repeat for duplicate basenames: merged only when same rel, so ok.
    for item in findings:
        item["evidence_summary"] = "；".join(evidence_text(e) for e in item["evidence"])
        item["strong_count"] = sum(1 for e in item["evidence"] if e["strength"] == "strong")

    # ---- compat stats ----
    installed_names = {f["rel"] for c in compat_hits.values() for f in c}
    compat_stats = {
        "entries": len(compat_entries),
        "loaded": bool(compat_entries),
        "installed": {
            "broken": sum(1 for r in compat_for_file if compat_for_file[r]["entry"]["status"] == "broken"),
            "obsolete": sum(1 for r in compat_for_file if compat_for_file[r]["entry"]["status"] == "obsolete"),
            "minor": sum(1 for r in compat_for_file if compat_for_file[r]["entry"]["status"] == "minor"),
            "updated": sum(1 for r in compat_for_file if compat_for_file[r]["entry"]["status"] == "updated"),
            "unknown": sum(1 for r in compat_for_file if compat_for_file[r]["entry"]["status"] == "unknown"),
        },
        "unlisted_mods": len(mod_files) - len(installed_names),
        "entries_not_installed": sorted({
            e["name"] for e in compat_entries
            if id(e) not in compat_hits
        })[:50],
    }

    # ---- update order (must_fix + maybe only; watch stays out) ----
    ordered = sorted(
        [f for f in findings if f["level"] in ("must_fix", "maybe")],
        key=lambda x: (
            BATCHES_INDEX.get(x["tier"], 99),
            0 if x["level"] == "must_fix" else 1,
            -x["strong_count"],
            x["name"].lower(),
        ),
    )
    buckets = defaultdict(list)
    for item in ordered:
        buckets[item["tier"]].append(item)

    update_order = []
    seq = 0
    for key, title, rule in BATCHES:
        members = buckets.pop(key, [])
        if key == "package":
            members = buckets.pop("ui", []) + buckets.pop("gameplay", [])
            members.sort(key=lambda x: (0 if x["level"] == "must_fix" else 1, -x["strong_count"], x["name"].lower()))
        if not members:
            continue
        batch_no = len(update_order) + 1
        items = []
        for m in members:
            seq += 1
            items.append({
                "order": seq,
                "name": m["name"],
                "paths": m["paths"],
                "level": m["level"],
                "tier": m["tier"],
                "action": m["action"],
                "why": m["evidence_summary"],
                "compat_status": m["compat_status"],
            })
        update_order.append({"batch": batch_no, "key": key, "title": title, "rule": rule, "items": items})
    for key, rest in buckets.items():
        if not rest:
            continue
        batch_no = len(update_order) + 1
        items = []
        for m in rest:
            seq += 1
            items.append({
                "order": seq, "name": m["name"], "paths": m["paths"], "level": m["level"],
                "tier": m["tier"], "action": m["action"], "why": m["evidence_summary"],
                "compat_status": m["compat_status"],
            })
        update_order.append({"batch": batch_no, "key": key, "title": f"其他（{key}）",
                             "rule": "未能归类到当前批次的项。", "items": items})

    # ---- unattached clues (merged per ref) ----
    merged_unmatched = {}
    for u in unmatched_refs:
        k = u["ref"].lower()
        item = merged_unmatched.setdefault(k, {"ref": u["ref"], "sources": [], "details": []})
        if u["source"] not in item["sources"]:
            item["sources"].append(u["source"])
        if u["detail"] not in item["details"]:
            item["details"].append(u["detail"])
    unmatched = list(merged_unmatched.values())

    return findings, update_order, compat_stats, unmatched, installed_names


BATCHES_INDEX = {"framework": 0, "script": 1, "ui": 2, "gameplay": 2, "cc": 3}


# --------------------------------------------------------------------------- #
# Brief
# --------------------------------------------------------------------------- #

def md_cell(text, limit=140):
    s = str(text or "").replace("\n", " ").replace("|", "\\|")
    return s if len(s) <= limit else s[: limit - 1] + "…"


def render_brief(report):
    r = report
    g = r["game"]
    src = r["sources"]
    s = r["summary"]
    lines = []
    add = lines.append

    add("# 补丁日体检报告")
    add("")
    add(f"- 体检时间：{r['generated_at']}")
    gv = g.get("version") or "未知"
    if g.get("version_changed"):
        add(f"- 游戏版本：**{g.get('previous_version') or '未知'} → {gv}**（检测到版本变化）")
    elif g.get("first_run"):
        add(f"- 游戏版本：{gv}（首次体检，已建立基线 / 本次记录的版本将用于下次对比）")
    else:
        add(f"- 游戏版本：{gv}（与上次一致）")
    opt = r.get("options") or {}
    if opt:
        md = opt.get("modsdisabled")
        se = opt.get("scriptmodsenabled")
        add(f"- 模组开关：modsdisabled={md}，scriptmodsenabled={se}")
        if str(md) == "1" or str(se) == "0":
            add("")
            add("> **警告：Options.ini 里模组开关是关闭状态（EA 更新后常见）。** 先在游戏里重勾「启用自定义内容与模组」+「允许脚本模组」，重启后再测试；**重启后不要先存档**。")
    sv = src.get("sieve") or {}
    sev = sv.get("severity_counts") or {}
    src_line = []
    if src.get("be_reports") is not None:
        src_line.append(f"BE 报告 {src['be_reports']} 份")
    if src.get("sieve"):
        src_line.append(
            f"Sieve 冲突组 {sv.get('group_count')}（abnormal {sev.get('abnormal', 0)} / risk {sev.get('risk', 0)} / incomplete {sev.get('incomplete', 0)}）"
        )
    if src.get("health_issues") is not None:
        src_line.append(f"健康问题 {src['health_issues']}")
    ct = r["compat"]["stats"]
    if ct.get("loaded"):
        src_line.append(f"兼容表 {ct['entries']} 条")
    else:
        src_line.append("兼容表 未提供")
    src_line.append(f"Mods {r['mods']['file_count']} 个文件（另有 {r['mods']['disabled_count']} 个 .off）")
    add("- 数据源：" + "｜".join(src_line))
    add("")
    add(f"**结论：必坏 {s['must_fix']} 个｜可能坏 {s['maybe']} 个｜仅参考 {s.get('watch', 0)} 个｜未对应线索 {s['unmatched_refs']} 条**")
    add("")
    if any(("未检测到 Sims 4 Mod Sieve" in n) or ("--no-sieve" in n) for n in (src.get("notes") or [])):
        add("> 本次没跑静态扫描（Sieve 未执行），只靠 BE 与兼容表，结论覆盖不全。")
        add("")

    # ---- must fix ----
    must = [f for f in r["findings"] if f["level"] == "must_fix"]
    add("## 一、必坏清单（L0，必须处理，不改玩不了 / 必然报错）")
    add("")
    add("> 判定依据：兼容表标 Broken/Obsolete、BE 报告 Broken 段列出、BE 高置信点名（≥70%）、Sieve 判定损坏或健康检查异常。")
    add("")
    if not must:
        add("**本次未筛出必坏项。**")
        if not ct.get("loaded"):
            add("")
            add("注意：没有兼容状态表时，「必坏」只能靠 BE 报错和 Sieve 扫描发现——只有在你已经进过游戏并产生报错后才会出现。**补丁日想提前筛出必坏，请提供兼容表 CSV（见下方说明）。**")
    else:
        add("| # | 文件 | 层级 | 为什么判必坏 | 兼容表 | 建议动作 |")
        add("|---|---|---|---|---|---|")
        for i, f in enumerate(sorted(must, key=lambda x: (BATCHES_INDEX.get(x["tier"], 99), x["name"].lower())), 1):
            add(
                f"| {i} | `{md_cell(f['name'], 70)}` | {TIER_LABEL.get(f['tier'], f['tier'])} "
                f"| {md_cell(f['evidence_summary'], 160)} | {md_cell(f['compat_raw_status'] or STATUS_LABEL.get(f['compat_status'], ''), 40)} "
                f"| {md_cell(f['action'], 60)} |"
            )
    add("")

    # ---- maybe ----
    maybe = [f for f in r["findings"] if f["level"] == "maybe"]
    add("## 二、可能坏 / 待观察（L1，不一定改，先看有没有新版）")
    add("")
    add("> 判定依据：BE 点名但非 Broken、置信度 <70%、lastException 调用栈提到、兼容表 Minor。")
    add("")
    if not maybe:
        add("**没有 L1 项。**")
    else:
        add("| # | 文件 | 层级 | 依据 | 兼容表 | 建议动作 |")
        add("|---|---|---|---|---|---|")
        for i, f in enumerate(sorted(maybe, key=lambda x: (-x["strong_count"], x["name"].lower())), 1):
            add(
                f"| {i} | `{md_cell(f['name'], 70)}` | {TIER_LABEL.get(f['tier'], f['tier'])} "
                f"| {md_cell(f['evidence_summary'], 160)} | {md_cell(f['compat_raw_status'] or '', 40)} "
                f"| {md_cell(f['action'], 60)} |"
            )
    add("")

    # ---- update order ----
    add("## 三、更新顺序")
    add("")
    add("> 排序逻辑：**按批次推进**——诊断与前置框架 → 脚本核心 → UI/玩法包 → 外观 CC；**同一批内必坏先于可能坏**。前置框架即使只是「可能坏」也排最前，因为旧版前置会让后面的报错全部失真。层级按扩展名、文件名与兼容表分类推断，仅供参考。")
    add("")
    if not r["update_order"]:
        add("**当前没有需要更新的项。** 进游戏前记得确认模组开关已重勾。")
    else:
        for b in r["update_order"]:
            add(f"### {b['title']}")
            add("")
            add(f"_{b['rule']}_")
            add("")
            add("| 顺序 | 文件 | 级别 | 动作 | 依据 |")
            add("|---|---|---|---|---|")
            for it in b["items"]:
                add(
                    f"| {it['order']} | `{md_cell(it['name'], 70)}` | "
                    f"{'必坏' if it['level'] == 'must_fix' else '可能坏'} | "
                    f"{md_cell(it['action'], 60)} | {md_cell(it['why'], 150)} |"
                )
            add("")
        add("**每批更新完的验证动作**：重启游戏 → 看新的 BE 报告 / `lastException` 是否还出现同一处报错 → 重跑一次 `patch_day.py --diagnostics <上次输出目录>` 或 Sieve 扫描，异常减少再进下一批；无改善就回滚这一批（`.off` 恢复）。")
    add("")

    # ---- watch (script collisions etc.) ----
    watch = [f for f in r["findings"] if f["level"] == "watch"]
    if watch:
        add("### 附：Sieve 既有脚本模块碰撞（仅参考，不纳入更新顺序）")
        add("")
        add("> 这些是长期存在的共享脚本模块同名碰撞（常见于作者打包惯例，例如多个 mod 各自内嵌同名工具模块），与本次补丁没有直接因果，Sieve 也未把它当必改项。除非对应 mod 正好要更新，否则**不要因此单独禁用**。")
        add("")
        add("| 文件 | 碰撞模块 |")
        add("|---|---|")
        for f in sorted(watch, key=lambda x: x["name"].lower())[:40]:
            modules = []
            for e in f["evidence"]:
                m = re.search(r"脚本模块 `([^`]+)`", e.get("detail") or "")
                if m and m.group(1) not in modules:
                    modules.append(m.group(1))
            add(f"| `{md_cell(f['name'], 70)}` | {md_cell('、'.join(modules) or f['evidence_summary'], 80)} |")
        if len(watch) > 40:
            add(f"| … | 另有 {len(watch) - 40} 个，见 patch_day.json 的 findings（level=watch） |")
        add("")

    # ---- compat ----
    add("## 四、兼容状态表")
    add("")
    if not ct.get("loaded"):
        add("**本次没有兼容状态表。** 必坏清单不完整——只有游戏跑起来报错后 BE 才会留下证据。")
        add("")
        add("补办法（不需要技能替你访问站点）：")
        add("1. 你自己打开常用的社区兼容状态表（例如 Scarlet's Realm Mod List），导出/复制成 CSV；")
        add("2. 或手工建一个 `compat.csv`，只需要两列：`name,status`（status 填 `Updated` / `Broken` / `Obsolete` / `Minor Issue(s)` / `Unknown` 都可以）；")
        add("3. 重跑：`python scripts/patch_day.py --compat <你的csv> --out <输出目录>`。")
        add("")
        add("表只用于本地匹配，技能不会把内容外传，也不会替你访问站点。")
    else:
        add(f"- 兼容表条目：{ct['entries']} 条")
        add(f"- 已安装且 **Broken**：{ct['installed']['broken']}｜**Obsolete**：{ct['installed']['obsolete']}｜**Minor**：{ct['installed']['minor']}｜**Updated**：{ct['installed']['updated']}｜**Unknown**：{ct['installed']['unknown']}")
        add(f"- 本机 Mods 未收录：{ct['unlisted_mods']} 个文件（按文件名没对上；改名、汉化包、自整理表未覆盖都会导致）")
        if ct.get("entries_not_installed"):
            add(f"- 表里有、本机没装：{len(ct['entries_not_installed'])} 条（前 10：{', '.join(ct['entries_not_installed'][:10])}）")
        add("")
        add("匹配规则：先全名，再去扩展名，最后宽松归一化（去 `!`、括号、语言后缀）。**兼容表按文件名匹配，改名或汉化包名对不上会落到「未收录」，不代表没问题。**")
    for cs in r["compat"].get("sources", []):
        if not cs.get("loaded"):
            add("")
            add(f"> 兼容表加载失败：`{cs.get('path')}`（{cs.get('error')}）")
    add("")

    # ---- unmatched clues ----
    if r.get("unmatched_refs"):
        add("## 五、报错线索（没能对应到 Mods 里的现有文件）")
        add("")
        add("> 这些名字来自 BE / 日志，但在当前 Mods 文件里找不到同名文件。可能是脚本内部模块名、已删除的 mod 残留引用、或改名后的 mod。需要时人工核对。")
        add("")
        for u in r["unmatched_refs"][:30]:
            add(f"- `{u['ref']}` — {'、'.join(u['sources'])}：{md_cell('；'.join(u['details']), 140)}")
        add("")

    # ---- authorization ----
    add("## 六、需要你确认的授权范围（不改任何文件，等你点头）")
    add("")
    if not must and not maybe:
        add("本次没有需要动手的项：其他仅为参考项，无需授权。")
    else:
        add("所有 `.off` 禁用 / 替换 / 删除都是文件改动，**必须**你明确授权后我才动手。可选范围：")
        add("")
        if must:
            add(f"- 「按更新顺序处理全部必坏（{s['must_fix']} 个）」→ 我先给操作预览（路径、操作、撤回方式），再执行；")
            add(f"- 「只禁用必坏项（{s['must_fix']} 个），不替换」→ 先 `.off` 让游戏能跑，新版你下好后再放；")
        add(f"- 「{'必坏 + ' if must else ''}可能坏一起处理（{s['must_fix'] + s['maybe']} 个）」→ 覆盖更全但改动更大；")
        add("- 「全部不动，只要报告」→ 也可以，报告已在这里。")
        add("")
        add("确认后我会用 `sieve_adapter.py action disable ...` 先预览，再带 `--confirmed-by-user` 执行，并逐条记台账（可 `undo` / `restore`）。")
    add("")
    add("---")
    add("")
    add("## 附：补丁日铁律")
    add("")
    add("- EA 更新后会自动关闭模组开关：先重勾 → 重启 → **不要先存档**。")
    add("- 更新前备份 `Mods`（或至少备份存档 / Tray）；所有变更走 `.off` 先禁再换。")
    add("- 先更前置框架，再更脚本，最后玩法包；外观 CC 一般不用动。")
    add("- 每批只更一层，验证通过再下一批；出问题立即回滚。")
    add("- 兼容表按文件名匹配：mod 改名或你用的是汉化包，都可能对不上号。")
    return "\n".join(lines)


TIER_LABEL = {
    "framework": "前置/框架",
    "script": "脚本核心",
    "ui": "UI",
    "gameplay": "玩法包",
    "cc": "外观 CC",
}


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #

def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    ap = argparse.ArgumentParser(description="补丁日一键体检（只读）：BE + Sieve + 兼容表 → 必坏清单与更新顺序")
    ap.add_argument("--user-dir", help="Sims 4 用户数据目录（默认自动探测）")
    ap.add_argument("--mods-root", help="Mods 目录（默认 <user-dir>/Mods）")
    ap.add_argument("--cli", help="Sims4ModSieve.Cli.exe 路径（默认自动探测）")
    ap.add_argument("--diagnostics", help="复用已有诊断目录（be_evidence.json / conflicts.json / health*.json / logs*.json），不重复扫描")
    ap.add_argument("--compat", action="append", default=[], help="兼容状态表（CSV 或 JSON），可重复")
    ap.add_argument("--out", help="输出目录（默认 <user-dir>/_repair_master/patch_day，必须不在 Mods 内）")
    ap.add_argument("--state", help="版本基线状态文件（默认 <user-dir>/_repair_master/patch_state.json）")
    ap.add_argument("--record-state", action="store_true", help="把本次游戏版本写入基线文件供下次对比")
    ap.add_argument("--no-sieve", action="store_true", help="不调用 Sieve CLI")
    ap.add_argument("--no-brief", action="store_true", help="只写 JSON，不写 markdown 简报")
    ap.add_argument("--json-stdout", action="store_true", help="把 patch_day.json 打印到 stdout")
    args = ap.parse_args()

    user_dir = Path(args.user_dir) if args.user_dir else pick_user_dir()
    mods_root = Path(args.mods_root) if args.mods_root else pick_mods_root(user_dir=user_dir)
    if not user_dir:
        print("未定位到用户数据目录，请用 --user-dir 指定。", file=sys.stderr)
        return 2
    if not mods_root:
        print("未定位到 Mods 目录，请用 --mods-root 指定。", file=sys.stderr)
        return 2

    out_dir = Path(args.out) if args.out else default_state_dir(user_dir) / "patch_day"
    try:
        out_dir.resolve().relative_to(mods_root.resolve())
        print("输出目录不能在 Mods 里面。请换一个位置（默认是 <user-dir>/_repair_master/patch_day）。", file=sys.stderr)
        return 2
    except ValueError:
        pass
    out_dir.mkdir(parents=True, exist_ok=True)

    cli = find_sieve_cli(args.cli)
    mod_files, disabled_count = scan_mod_files(mods_root)
    be, conflicts, health, logs, source_info = collect_sources(args, user_dir, mods_root, out_dir, cli)
    compat_entries, compat_sources = load_compat(args.compat)
    compat_index = build_compat_index(compat_entries)

    # --- version baseline ---
    state_path = Path(args.state) if args.state else default_state_dir(user_dir) / "patch_state.json"
    prev = load_json(state_path) or {}
    cur_version = read_game_version(user_dir, be)
    prev_version = prev.get("game_version")
    version_changed = bool(prev_version and cur_version and prev_version != cur_version)
    first_run = not bool(prev_version)

    # options
    options = {}
    ini = user_dir / "Options.ini"
    if ini.is_file():
        for line in read_text(ini).splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                k = k.strip().lower()
                if k in ("modsdisabled", "scriptmodsenabled", "showmodliststartup"):
                    options[k] = v.strip()

    version_change = {
        "version": cur_version,
        "previous_version": prev_version,
        "version_changed": version_changed,
        "first_run": first_run,
    }

    findings, update_order, compat_stats, unmatched, _installed = build_findings(
        be, conflicts, health, logs, compat_entries, compat_index, mod_files
    )
    must = [f for f in findings if f["level"] == "must_fix"]
    maybe = [f for f in findings if f["level"] == "maybe"]
    watch = [f for f in findings if f["level"] == "watch"]

    report = {
        "generated_at": iso_now(),
        "game": version_change,
        "options": options,
        "user_dir": str(user_dir),
        "mods_root": str(mods_root),
        "mods": {"file_count": len(mod_files), "disabled_count": disabled_count},
        "sources": source_info,
        "compat": {"stats": compat_stats, "sources": compat_sources},
        "summary": {
            "must_fix": len(must),
            "maybe": len(maybe),
            "watch": len(watch),
            "unmatched_refs": len(unmatched),
            "compat_loaded": bool(compat_stats.get("loaded")),
        },
        "findings": sorted(findings, key=lambda x: ({"must_fix": 0, "maybe": 1, "watch": 2}.get(x["level"], 3),
                                                     BATCHES_INDEX.get(x["tier"], 99), x["name"].lower())),
        "update_order": update_order,
        "unmatched_refs": unmatched,
        "note": "只读体检，未改动任何 mod 文件。任何 .off / 替换 / 删除都必须走授权闸门，用 sieve_adapter.py action 执行。",
    }

    # version baseline record (explicit opt-in)
    if args.record_state:
        write_json(state_path, {
            "game_version": cur_version,
            "recorded_at": iso_now(),
            "mods_file_count": len(mod_files),
            "compat_entries": len(compat_entries),
        })
        report["state_recorded"] = str(state_path)

    write_json(out_dir / "patch_day.json", report)
    if not args.no_brief:
        (out_dir / "patch_day_brief.md").write_text(render_brief(report), encoding="utf-8")

    if args.json_stdout:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"必坏 {len(must)}｜可能坏 {len(maybe)}｜未对应线索 {len(unmatched)}"
              + ("｜检测到游戏版本变化" if version_changed else ""))
        print(f"报告：{out_dir / 'patch_day.json'}")
        if not args.no_brief:
            print(f"简报：{out_dir / 'patch_day_brief.md'}")
        if not args.record_state:
            print("提示：加 --record-state 可将本次游戏版本记为基线，供下次对比。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
