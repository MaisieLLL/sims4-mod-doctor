#!/usr/bin/env python3
"""Parse Better Exceptions HTML reports and lastException XML into structured evidence."""

import argparse
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import pick_user_dir  # noqa: E402

XML_FIELDS = ("version", "sessionid", "type", "sku", "createtime", "buildsignature", "categoryid", "desyncdata")


def strip_tags(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())


def extract_xml_fields(text):
    out = {}
    for field in XML_FIELDS:
        m = re.search(rf"<{field}>(.*?)</{field}>", text, re.S)
        if m:
            val = html.unescape(re.sub(r"<[^>]+>", " ", m.group(1))).strip()
            out[field] = val
    return out


def parse_ui_report(path):
    s = path.read_text(encoding="utf-8", errors="replace")
    ver = re.search(r"Better Exceptions UI Exception Report.*?v([\d.]+)", strip_tags(s))
    det = re.search(r"Detection Type:\s*<b>(.*?)</b>", s, re.S)
    rows = []
    for m in re.finditer(r"<tr><td>(.*?)</td><td>(.*?)</td></tr>", s, re.S):
        rows.append({"path": html.unescape(m.group(1)).strip(), "date": html.unescape(m.group(2)).strip()})
    summary = re.search(r"Found\s+([\d,]+)\s+UI Mod out of\s+([\d,]+)\s+total files in\s+([\d.]+)\s+seconds", s)
    xml_part = extract_xml_fields(s)
    desync = xml_part.pop("desyncdata", "")
    hint = "L1" if det and "ALL" in det.group(1).upper() else "L0"
    return {
        "file": str(path),
        "report_type": "BE_UI",
        "be_version": ver.group(1) if ver else None,
        "detection_type": det.group(1).strip() if det else None,
        "ui_mods": rows,
        "ui_mod_count": len(rows),
        "footer": {
            "ui_mods": int(summary.group(1).replace(",", "")) if summary else None,
            "total_files": int(summary.group(2).replace(",", "")) if summary else None,
            "scan_seconds": float(summary.group(3)) if summary else None,
        },
        "xml": xml_part,
        "desync_excerpt": desync[:1200],
        "level_hint": hint,
        "note": "ALL 表示 BE 未锁定元凶，仅列出全部 UI mod，不能直接断定损坏。",
    }


def parse_full_report(path):
    s = path.read_text(encoding="utf-8", errors="replace")
    ver = re.search(r"Better Exceptions Full Report.*?v([\d.]+)", strip_tags(s))
    header = {}
    for label, key in (
        ("Exception Date:", "exception_date"),
        ("Game Version:", "game_version"),
        ("Category ID:", "category_id"),
    ):
        m = re.search(rf"<b>{re.escape(label)}</b>\s*([^<]+)", s)
        if m:
            header[key] = html.unescape(m.group(1)).strip()
    summary_table = {}
    for m in re.finditer(r"<tr>\s*<td>(.*?)</td>\s*<td>(.*?)</td>\s*</tr>", s, re.S):
        k = strip_tags(m.group(1)).split("(")[0].strip()
        v = strip_tags(m.group(2))
        if k and len(k) < 60:
            summary_table[k] = v
    buttons = [strip_tags(b) for b in re.findall(r'<button[^>]*class="collapsible"[^>]*>(.*?)</button>', s, re.S)]
    sections = {}
    parts = re.split(r'(?=<button[^>]*class="collapsible")', s)
    for part in parts:
        m = re.match(r'<button[^>]*class="collapsible"[^>]*>(.*?)</button>', part, re.S)
        if not m:
            continue
        title = strip_tags(m.group(1))
        sections[title] = strip_tags(part)[:4000]
    cause = summary_table.get("Possible Cause", "")
    conf = re.search(r"Confidence:\s*([\d.]+%)", strip_tags(s))
    mentioned = sections.get("Mods Explicitly Mentioned in Exception", "")
    broken = sections.get("⚠️ Broken Mods ⚠️", "") or next((v for k, v in sections.items() if "Broken Mods" in k), "")
    has_broken = "Good news!" not in broken and "No invalid" not in broken
    hint = "L0" if has_broken or (conf and float(conf.group(1).rstrip("%")) >= 70) else "L1"
    script_mod_versions = {
        k: v for k, v in summary_table.items()
        if "version" in k.lower() and "game" not in k.lower()
    }
    return {
        "file": str(path),
        "report_type": "BE_FULL",
        "be_version": ver.group(1) if ver else None,
        "header": header,
        "exception_date": header.get("exception_date"),
        "game_version": header.get("game_version"),
        "category_id": header.get("category_id"),
        "recommended_action": summary_table.get("Recommended Action"),
        "possible_cause": cause,
        "confidence": conf.group(1) if conf else None,
        "reason": summary_table.get("Reason"),
        "script_mod_versions": script_mod_versions,
        "mod_count": summary_table.get("Mod Count"),
        "sections": buttons,
        "mods_explicitly_mentioned": mentioned,
        "broken_mods_excerpt": broken,
        "level_hint": hint,
    }


def parse_last_exception(path):
    text = path.read_text(encoding="utf-8", errors="replace")
    fields = extract_xml_fields(text)
    return {
        "file": str(path),
        "report_type": "LAST_UI_EXCEPTION" if "lastUIException" in path.name else "LAST_EXCEPTION",
        "xml": {k: v for k, v in fields.items() if k != "desyncdata"},
        "desync_excerpt": fields.get("desyncdata", "")[:1500],
        "level_hint": "L0" if fields.get("type") == "desync" else "L1",
    }


def collect(user_dir):
    user_dir = Path(user_dir)
    reports = []
    for p in sorted(user_dir.glob("BE-*UI*Report*.html")):
        reports.append(parse_ui_report(p))
    for p in sorted(user_dir.glob("BE-*ExceptionReport*.html")):
        if "UI" in p.name:
            continue
        reports.append(parse_full_report(p))
    for p in sorted(user_dir.glob("lastException*.txt")):
        reports.append(parse_last_exception(p))
    for p in sorted(user_dir.glob("lastUIException*.txt")):
        reports.append(parse_last_exception(p))
    reports.sort(key=lambda r: Path(r["file"]).stat().st_mtime, reverse=True)
    return {
        "user_dir": str(user_dir),
        "report_count": len(reports),
        "latest_full": next((r for r in reports if r["report_type"] == "BE_FULL"), None),
        "latest_ui": next((r for r in reports if r["report_type"] == "BE_UI"), None),
        "reports": reports,
    }


def main():
    ap = argparse.ArgumentParser(description="Parse Better Exceptions and lastException reports")
    ap.add_argument("--dir", help="Sims 4 user data directory (auto-detected if omitted)")
    ap.add_argument("--file", help="Parse a single report file")
    ap.add_argument("--json", help="Write JSON output to this path")
    args = ap.parse_args()
    if args.file:
        p = Path(args.file)
        data = (
            parse_ui_report(p) if "UI" in p.name and p.suffix.lower() == ".html"
            else parse_full_report(p) if p.suffix.lower() == ".html"
            else parse_last_exception(p)
        )
    else:
        ud = args.dir or pick_user_dir()
        if not ud:
            print("Sims 4 user data directory not found. Pass --dir explicitly.", file=sys.stderr)
            return 2
        data = collect(ud)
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
