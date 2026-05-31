#!/usr/bin/env python3
"""
从 B站公开 API 提取视频信息，生成 Obsidian 兼容的 Markdown 文件。

用法:
    python bili2obsidian.py --bvid BV1xx411c7mD
    python bili2obsidian.py --bvid BV1xx411c7mD -o "D:/Obsidian Vault/视频笔记/"
    python bili2obsidian.py --file bv_list.txt
    python bili2obsidian.py --file bv_list.txt --dry-run
"""

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

VIEW_API = "https://api.bilibili.com/x/web-interface/view"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.bilibili.com/",
}

# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------

def fetch_video(bvid: str) -> dict | None:
    resp = requests.get(VIEW_API, params={"bvid": bvid}, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    if data.get("code") != 0:
        print(f"[ERROR] {bvid}: {data.get('message', '未知错误')}", file=sys.stderr)
        return None
    return data["data"]


# ---------------------------------------------------------------------------
# Formatters
# ---------------------------------------------------------------------------

def _fmt_duration(seconds: int) -> str:
    h, m = divmod(seconds, 3600)
    m, s = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def _fmt_count(n: int) -> str:
    if n >= 100_000_000:
        return f"{n / 100_000_000:.1f}亿"
    if n >= 10_000:
        return f"{n / 10_000:.1f}万"
    return str(n)


def _safe_name(s: str, max_len: int = 80) -> str:
    s = re.sub(r'[\\/:*?"<>|]', "", s).strip()
    return s[:max_len] if len(s) > max_len else s


# ---------------------------------------------------------------------------
# Markdown builder
# ---------------------------------------------------------------------------

def _build_frontmatter(v: dict, bvid: str) -> str:
    dt = datetime.fromtimestamp(v.get("pubdate", 0))
    owner = v.get("owner", {})
    stat = v.get("stat", {})

    tags_raw = v.get("tags", []) or []
    tags = [t.get("tag_name", t) if isinstance(t, dict) else str(t) for t in tags_raw]

    lines = [
        "---",
        f'bvid: "{bvid}"',
        f'title: "{v.get("title", "").replace(chr(34), chr(39))}"',
        f"author: {json.dumps(owner.get('name', '未知'), ensure_ascii=False)}",
        f"duration: {v.get('duration', 0)}",
        f'duration_display: "{_fmt_duration(v.get("duration", 0))}"',
        f'url: "https://www.bilibili.com/video/{bvid}"',
        f"date: {dt.strftime('%Y-%m-%d')}",
        f"views: {stat.get('view', 0)}",
        f"danmaku: {stat.get('danmaku', 0)}",
        f"likes: {stat.get('like', 0)}",
        f"coins: {stat.get('coin', 0)}",
        f"favorites: {stat.get('favorite', 0)}",
        f"shares: {stat.get('share', 0)}",
        f"tname: {json.dumps(v.get('tname', ''), ensure_ascii=False)}",
        f"tags: {json.dumps(tags, ensure_ascii=False)}",
        f"aid: {v.get('aid', 0)}",
        f"cid: {v.get('cid', 0)}",
        "---",
    ]
    return "\n".join(lines)


def _build_content(v: dict) -> str:
    parts = []
    stat = v.get("stat", {})
    tags_raw = v.get("tags", []) or []
    tags = [t.get("tag_name", t) if isinstance(t, dict) else str(t) for t in tags_raw]

    # ── 简介 ──
    desc = v.get("desc", "").strip()
    parts.append("## 简介\n")
    parts.append(desc if desc else "_暂无简介_")
    parts.append("")

    # ── 标签 ──
    if tags:
        parts.append("## 标签\n")
        parts.append(" ".join(f"`{t}`" for t in tags))
        parts.append("")

    # ── 数据概览 ──
    parts.append("## 数据概览\n")
    rows = [
        ("播放", _fmt_count(stat.get("view", 0))),
        ("弹幕", _fmt_count(stat.get("danmaku", 0))),
        ("点赞", _fmt_count(stat.get("like", 0))),
        ("硬币", _fmt_count(stat.get("coin", 0))),
        ("收藏", _fmt_count(stat.get("favorite", 0))),
        ("分享", _fmt_count(stat.get("share", 0))),
    ]
    parts.append("| 指标 | 数值 |")
    parts.append("|------|------|")
    for label, value in rows:
        parts.append(f"| {label} | {value} |")
    parts.append("")

    # ── 分集 ──
    pages = v.get("pages", [])
    if len(pages) > 1:
        parts.append("## 分集\n")
        for i, p in enumerate(pages, 1):
            ptitle = p.get("part", f"P{i}")
            dur = _fmt_duration(p.get("duration", 0))
            parts.append(f"- **{ptitle}** ({dur})")
        parts.append("")

    # ── 封面 ──
    pic = v.get("pic", "")
    if pic:
        parts.append("## 封面\n")
        parts.append(f"![]({pic})")
        parts.append("")

    # ── 嵌入 ──
    aid = v.get("aid", 0)
    if aid:
        parts.append("## 嵌入\n")
        parts.append(
            f'<iframe src="https://player.bilibili.com/player.html?aid={aid}" '
            f'style="width:100%;aspect-ratio:16/9" frameborder="0" '
            f'allowfullscreen></iframe>'
        )
        parts.append("")

    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def generate_markdown(bvid: str, output_dir: Path, force: bool = False) -> bool:
    print(f"[INFO] 正在获取 {bvid} ...")
    v = fetch_video(bvid)
    if v is None:
        return False

    title = v.get("title", bvid)
    author = v.get("owner", {}).get("name", "未知UP")
    dt = datetime.fromtimestamp(v.get("pubdate", 0))

    filename = f"{dt.strftime('%Y-%m-%d')} {_safe_name(author)} - {_safe_name(title)}.md"
    filepath = output_dir / filename

    if filepath.exists():
        content = filepath.read_text(encoding="utf-8")
        if f'bvid: "{bvid}"' in content and not force:
            print(f"[SKIP] 已存在: {filepath}")
            return True
        if not force:
            i = 1
            while filepath.exists():
                filepath = output_dir / f"{dt.strftime('%Y-%m-%d')} {_safe_name(author)} - {_safe_name(title)} ({i}).md"
                i += 1

    output_dir.mkdir(parents=True, exist_ok=True)
    md = _build_frontmatter(v, bvid) + "\n" + _build_content(v)
    filepath.write_text(md, encoding="utf-8")
    print(f"[OK] 已生成: {filepath}")
    return True


def main():
    parser = argparse.ArgumentParser(description="B站视频信息 → Obsidian Markdown")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--bvid", help="单个 BV 号")
    src.add_argument("--file", help="包含 BV 号的文本文件")
    parser.add_argument(
        "-o", "--output", default=os.path.join(os.getcwd(), "B站笔记"),
        help="输出目录 (默认: ./B站笔记)",
    )
    parser.add_argument("--force", action="store_true", help="强制覆盖已存在的文件")
    parser.add_argument("--dry-run", action="store_true", help="预览模式，不写入文件")
    parser.add_argument("--delay", type=float, default=1.5, help="批量请求间隔秒数 (默认 1.5)")
    args = parser.parse_args()

    if args.bvid:
        bv_list = [args.bvid]
    else:
        raw = Path(args.file).read_text(encoding="utf-8")
        bv_list = re.findall(r"BV[a-zA-Z0-9]{10}", raw)
        if not bv_list:
            bv_list = [line.strip() for line in raw.splitlines() if line.strip()]

    bv_list = list(dict.fromkeys(bv_list))
    if not bv_list:
        print("[ERROR] 未找到有效的 BV 号", file=sys.stderr)
        sys.exit(1)

    output_dir = Path(args.output)
    print(f"共 {len(bv_list)} 个视频")
    print(f"输出目录: {output_dir.resolve()}")
    if args.dry_run:
        print("** 预览模式，不写入文件 **")
    print()

    success = 0
    for i, bvid in enumerate(bv_list, 1):
        label = f"[{i}/{len(bv_list)}] " if len(bv_list) > 1 else ""
        print(f"{label}", end="", flush=True)

        if generate_markdown(bvid, output_dir, force=args.force):
            success += 1

        if i < len(bv_list) and not args.dry_run:
            time.sleep(args.delay)

    print(f"\n完成: {success}/{len(bv_list)} 成功")


if __name__ == "__main__":
    main()
