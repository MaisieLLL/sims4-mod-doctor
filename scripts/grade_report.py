#!/usr/bin/env python3
"""Combine Sieve / BE / health evidence into an L0/L1/L2 authorization brief.

Read-only. Never moves, renames, or deletes any mod file.
Output: grading.json (full structured evidence) + authorization_brief.md (human-facing).
"""

import argparse
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import pick_mods_root, pick_user_dir  # noqa: E402


def make_rel(mods_root):
    def rel(path):
        try:
            return str(Path(path).relative_to(mods_root))
        except (ValueError, TypeError):
            return str(path)
    return rel


def load_json(path):
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8", errors="replace")) if p.is_file() else None


def main():
    ap = argparse.ArgumentParser(description="Grade diagnostics into L0/L1/L2 authorization brief")
    ap.add_argument("--diagnostics", required=True, help="Directory containing conflicts.json, health.json, health_adapter.json, logs_adapter.json, be_evidence.json")
    ap.add_argument("--out", required=True, help="Output directory for grading.json and authorization_brief.md")
    ap.add_argument("--user-dir", help="Sims 4 user data directory (auto-detected if omitted)")
    ap.add_argument("--mods-root", help="Mods directory (derived from --user-dir if omitted)")
    ap.add_argument("--fatal-evidence", action="store_true", help="Set only when user reports crash/freeze/load failure")
    args = ap.parse_args()

    diag = Path(args.diagnostics)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    user_dir = Path(args.user_dir) if args.user_dir else pick_user_dir()
    mods_root = Path(args.mods_root) if args.mods_root else (pick_mods_root(user_dir=user_dir) or (user_dir / "Mods" if user_dir else Path(".")))
    rel = make_rel(mods_root)

    conflicts = load_json(diag / "conflicts.json") or {}
    health_adapter = load_json(diag / "health_adapter.json") or {}
    health = health_adapter.get("json") or load_json(diag / "health.json") or {}
    logs = (load_json(diag / "logs_adapter.json") or {}).get("json") or {}
    be = load_json(diag / "be_evidence.json") or {}

    groups = conflicts.get("groups", [])
    issues = conflicts.get("issues", [])
    by_kind = collections.defaultdict(list)
    for g in groups:
        by_kind[g.get("kind")].append(g)

    health_issues = []
    for s in health.get("sections", []):
        for i in s.get("issues", []):
            health_issues.append({"section": s.get("id"), **i})

    L0, L1, L2 = [], [], []

    # L0: only confirmed fatal evidence. Static resource overlap is never L0.
    if args.fatal_evidence:
        L0.append({"kind": "user_reported_fatal", "detail": "用户报告闪退/卡死/进不去地图，需结合 BE 报告与二分法定位"})
    for g in by_kind.get("damaged_file", []):
        L0.append({"kind": "damaged_file", "paths": [rel(f["path"]) for f in g.get("files", [])], "detail": "损坏的 .ts4script（二进制损坏只能重下）"})
    for i in health_issues:
        if i.get("severity") == "abnormal":
            L0.append({"kind": i.get("kind"), "path": rel(i.get("path", "")), "detail": i.get("message")})

    # L1: functional impairment / needs user decision
    for g in by_kind.get("script_collision", []):
        L1.append({
            "kind": "script_collision",
            "module": g.get("topLevelName"),
            "paths": [rel(f["path"]) for f in g.get("files", [])],
            "detail": "同名脚本模块内容不同；后加载覆盖前者，可能导致部分功能失效",
        })
    for g in by_kind.get("suspected_same_mod", []):
        L1.append({
            "kind": "suspected_same_mod",
            "paths": [rel(f["path"]) for f in g.get("files", [])],
            "shared_resources": g.get("resourceKeyCount"),
            "detail": "疑似同一 mod 的新旧版/不同变体并存，需人工确认保留哪一份",
        })
    for i in health_issues:
        if i.get("kind") == "excessive_depth":
            L1.append({"kind": "excessive_depth", "path": rel(i.get("path", "")), "detail": "层级过深，游戏默认配置读不到该文件"})
    for i in issues:
        L1.append({"kind": "read_incomplete", "path": rel(i.get("path", "")), "detail": i.get("message")})

    # Evidence clues from logs / BE (not direct deletion targets)
    clues = []
    for c in logs.get("clues", []):
        scripts = sorted({rel(f["path"]) if isinstance(f, dict) else rel(f)
                          for o in c.get("occurrences", []) for fr in o.get("frames", [])
                          for f in fr.get("scriptMods", [])})
        if scripts:
            clues.append({"type": "exception", "exception": f"{c.get('exceptionType')}: {c.get('exceptionMessage')}",
                          "count": c.get("count"), "lastSeen": c.get("lastSeen"), "scripts": scripts})
    for c in logs.get("uiClues", []):
        clues.append({"type": "ui_exception", "categoryId": c.get("categoryId"),
                      "exception": f"{c.get('exceptionType')}: {c.get('exceptionMessage')}",
                      "count": c.get("count"), "lastSeen": c.get("lastSeen")})
    latest_full = be.get("latest_full") or {}
    if latest_full.get("possible_cause"):
        clues.append({"type": "be_possible_cause", "cause": latest_full.get("possible_cause"),
                      "confidence": latest_full.get("confidence")})
    latest_ui = be.get("latest_ui") or {}
    if latest_ui.get("detection_type"):
        clues.append({"type": "be_ui_detection", "detection_type": latest_ui.get("detection_type"),
                      "ui_mod_count": latest_ui.get("ui_mod_count")})

    # L2: tolerated overlaps / harmless redundancy
    for g in by_kind.get("resource_conflict", []):
        L2.append({"kind": "resource_conflict", "paths": [rel(f["path"]) for f in g.get("files", [])],
                   "shared_resources": g.get("resourceKeyCount"), "detail": "TGI 资源重叠（多为汉化覆盖、同系列共享 STBL/调谐）"})
    for g in by_kind.get("bundle_containment", []):
        L2.append({"kind": "bundle_containment", "paths": [rel(f["path"]) for f in g.get("files", [])],
                   "detail": "合集包含单件且内容一致，冗余但不影响运行"})
    for g in by_kind.get("duplicate", []):
        L2.append({"kind": "duplicate", "sha256": g.get("sha256"),
                   "paths": [rel(f["path"]) for f in g.get("files", [])],
                   "suggested_keep": rel(g.get("suggestedKeepPath", "")),
                   "reclaimable_bytes": g.get("reclaimableBytes"),
                   "detail": "完全相同的文件副本"})
    for i in health_issues:
        if i.get("kind") in ("empty_directory", "thumbnail_cache"):
            L2.append({"kind": i.get("kind"), "path": rel(i.get("path", "")), "detail": i.get("message")})

    result = {
        "summary": {
            "L0": len(L0), "L1": len(L1), "L2": len(L2),
            "conflict_groups": conflicts.get("groupCount"),
            "severity_counts": conflicts.get("severityCounts"),
            "health_issue_count": health.get("issueCount"),
            "be_reports_parsed": be.get("report_count"),
            "fatal_evidence": args.fatal_evidence,
        },
        "L0": L0, "L1": L1, "L2": L2, "clues": clues,
    }
    (out / "grading.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    l1_counts = collections.Counter(x["kind"] for x in L1)
    lines = [
        "# 分级授权清单（只读诊断结果，未改动任何文件）",
        "",
        f"- L0 致命：**{len(L0)} 项**",
        f"- L1 功能受损/待决：**{len(L1)} 项**",
        f"- L2 容忍（默认不动）：**{len(L2)} 项**",
        "",
        "## L0 致命（必须改，不改玩不了）",
        "是否一定要改：**是**　我能不能改：**能，但需你选方式**（`.off` 禁用 / 换新版 / 重下）",
        "",
    ]
    if not L0:
        lines += ["**无已确认的 L0。** 现有证据显示游戏可运行，无启动闪退、卡死或 BE 标记 Broken 的记录。", ""]
    else:
        for n, item in enumerate(L0, 1):
            lines.append(f"{n}. `{item.get('path') or ', '.join(item.get('paths', []))}` — {item.get('detail')}")
        lines.append("")
    lines += [
        "## L1 功能受损（不一定改，看你能不能忍）",
        "是否一定要改：**否**　我能不能改：**能**（需你逐组确认）",
        "",
    ]
    for k, v in l1_counts.most_common():
        lines.append(f"- `{k}`：{v} 组")
    lines.append("")
    lines.append("### L1 脚本模块碰撞（重点）")
    for item in [x for x in L1 if x["kind"] == "script_collision"]:
        lines.append(f"- 模块 `{item['module']}`：" + " / ".join(f"`{p}`" for p in item["paths"]))
    lines.append("")
    lines.append("### L1 层级过深（游戏读不到）")
    for item in [x for x in L1 if x["kind"] == "excessive_depth"]:
        lines.append(f"- `{item['path']}`")
    lines.append("")
    lines.append("### L1 未分析文件")
    for item in [x for x in L1 if x["kind"] == "read_incomplete"]:
        lines.append(f"- `{item['path']}` — {item['detail']}")
    lines.append("")
    lines.append(f"### L1 疑似同 mod 新旧版/变体并存（{l1_counts.get('suspected_same_mod', 0)} 组，完整清单见 grading.json）")
    for item in [x for x in L1 if x["kind"] == "suspected_same_mod"][:15]:
        lines.append("- " + " / ".join(f"`{p}`" for p in item["paths"]))
    lines.append("")
    lines += ["## 报错线索（证据，不等于直接删除目标）", ""]
    for c in clues:
        meta = []
        if c.get("count"):
            meta.append(f"{c['count']} 次")
        if c.get("confidence"):
            meta.append(f"置信度 {c['confidence']}")
        elif c.get("lastSeen"):
            meta.append(str(c["lastSeen"])[:19])
        suffix = f" ({', '.join(meta)})" if meta else ""
        lines.append(f"- `{c['type']}` {c.get('exception') or c.get('cause') or c.get('detection_type') or c.get('categoryId')}{suffix}"
                     + (" → " + ", ".join(f"`{s}`" for s in c["scripts"]) if c.get("scripts") else ""))
    lines += [
        "",
        "## L2 容忍（默认不动，只记台账）",
        "是否一定要改：**否**　我能不能改：**默认不改**；要清重复可单独授权",
        "",
    ]
    for k, v in collections.Counter(x["kind"] for x in L2).most_common():
        lines.append(f"- `{k}`：{v} 组")
    lines += [
        "",
        "## 请回复授权范围",
        "",
        "- 「L0 你去处理，L1/L2 只报告」",
        f"- 「L0 全权 + L1 脚本碰撞那 {l1_counts.get('script_collision', 0)} 组」",
        "- 「全部不动，只给报告」",
        "",
        "确认后先给操作预览（具体路径、操作类型、释放空间、撤回方式），再执行。本次授权仅限当前会话。",
    ]
    (out / "authorization_brief.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(result["summary"], ensure_ascii=False, indent=2))
    print("WROTE:", out / "grading.json", out / "authorization_brief.md")


if __name__ == "__main__":
    main()
