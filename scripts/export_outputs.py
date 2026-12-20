#!/usr/bin/env python3
"""Export a finished reading note into Word / Obsidian Canvas / Anki cards.

Subcommands:
    docx   <note.md> <out.docx>   Markdown -> Word (pandoc preferred, python-docx fallback)
    canvas <note.md> <out.canvas> Markdown headings -> Obsidian mind map
    anki   <review.md> <out.tsv>  Q/A list -> Anki-importable TSV

The scripts only do format conversion. Content quality is the agent's job.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path


# ---------- shared ----------

def read_lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines()


def die(msg: str) -> None:
    print(msg, file=sys.stderr)
    raise SystemExit(1)


# ---------- docx ----------

def strip_md(s: str) -> str:
    s = re.sub(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]", lambda m: m.group(2) or m.group(1), s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
    s = re.sub(r"`([^`]+)`", r"\1", s)
    return s.strip()


def md_to_docx_pandoc(src: Path, dst: Path) -> bool:
    pandoc = shutil.which("pandoc")
    if not pandoc:
        return False
    cmd = [pandoc, str(src), "-o", str(dst), "--from=markdown", "--to=docx"]
    if (src.parent / "reference.docx").exists():
        cmd += ["--reference-doc", str(src.parent / "reference.docx")]
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as e:
        die(f"pandoc failed: {e.stderr.strip()}")
    return True


def md_to_docx_pydocx(src: Path, dst: Path) -> None:
    try:
        from docx import Document  # type: ignore
        from docx.shared import Pt  # type: ignore
    except ImportError:
        die(
            "Word export needs pandoc or python-docx. Install one of:\n"
            "  pip install python-docx\n"
            "  or install pandoc: https://pandoc.org/installing.html"
        )
    doc = Document()
    lines = read_lines(src)
    i = 0
    in_frontmatter = False
    while i < len(lines):
        line = lines[i]
        if line.strip() == "---" and i == 0:
            in_frontmatter = True
            i += 1
            continue
        if in_frontmatter:
            if line.strip() == "---":
                in_frontmatter = False
            i += 1
            continue

        h = re.match(r"^(#{1,4})\s+(.+)$", line)
        if h:
            doc.add_heading(strip_md(h.group(2)), level=min(len(h.group(1)), 4))
            i += 1
            continue

        if line.startswith("> [!") or line.startswith("> "):
            quote_lines = []
            while i < len(lines) and lines[i].startswith(">"):
                q = re.sub(r"^>\s?\[!\w+\][+-]?\s*", "", lines[i]).lstrip("> ").strip()
                if q:
                    quote_lines.append(strip_md(q))
                i += 1
            if quote_lines:
                p = doc.add_paragraph(style="Quote")
                run = p.add_run("\n".join(quote_lines))
                run.italic = True
                run.font.size = Pt(10.5)
            continue

        if line.strip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                if not re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i]):
                    cells = [strip_md(c) for c in lines[i].strip().strip("|").split("|")]
                    rows.append(cells)
                i += 1
            if rows:
                width = max(len(r) for r in rows)
                table = doc.add_table(rows=len(rows), cols=width)
                table.style = "Light Grid Accent 1"
                for ri, row in enumerate(rows):
                    for ci in range(width):
                        table.cell(ri, ci).text = row[ci] if ci < len(row) else ""
            continue

        if not line.strip():
            i += 1
            continue

        # plain paragraph: join consecutive non-special lines
        para = [strip_md(line)]
        i += 1
        while i < len(lines):
            nxt = lines[i]
            if (not nxt.strip() or re.match(r"^#{1,4}\s", nxt) or nxt.startswith(">")
                    or nxt.strip().startswith("|")):
                break
            para.append(strip_md(nxt))
            i += 1
        doc.add_paragraph(" ".join(para))

    doc.save(str(dst))


def cmd_docx(src: Path, dst: Path) -> None:
    if not src.is_file():
        die(f"not a file: {src}")
    if md_to_docx_pandoc(src, dst):
        print(f"[docx] pandoc -> {dst}")
        return
    md_to_docx_pydocx(src, dst)
    print(f"[docx] python-docx -> {dst}")


# ---------- canvas ----------

def cmd_canvas(src: Path, dst: Path) -> None:
    if not src.is_file():
        die(f"not a file: {src}")
    lines = read_lines(src)
    nodes: list[dict] = []
    edges: list[dict] = []
    stack: list[tuple[int, str]] = []  # (level, node_id)
    y = 0
    i = 0
    in_frontmatter = False

    def new_node(text: str, x: int, yy: int) -> str:
        nid = f"n{len(nodes) + 1}"
        nodes.append({
            "id": nid, "type": "text", "text": text,
            "x": x, "y": yy, "width": 320, "height": 90,
        })
        return nid

    for line in lines:
        if line.strip() == "---" and i == 0:
            in_frontmatter = True
            i += 1
            continue
        if in_frontmatter:
            if line.strip() == "---":
                in_frontmatter = False
            i += 1
            continue
        i += 1
        h = re.match(r"^(#{1,6})\s+(.+)$", line)
        if not h:
            continue
        level = len(h.group(1))
        text = f"## {strip_md(h.group(2))}"
        while stack and stack[-1][0] >= level:
            stack.pop()
        x = (level - 1) * 360
        nid = new_node(text, x, y)
        if stack:
            edges.append({
                "id": f"e{len(edges) + 1}",
                "fromNode": stack[-1][1], "toNode": nid,
            })
        stack.append((level, nid))
        y += 130

    if not nodes:
        die("no markdown headings found; nothing to map")
    canvas = {"nodes": nodes, "edges": edges}
    dst.write_text(json.dumps(canvas, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[canvas] {len(nodes)} nodes, {len(edges)} edges -> {dst}")


# ---------- anki ----------

def cmd_anki(src: Path, dst: Path) -> None:
    if not src.is_file():
        die(f"not a file: {src}")
    lines = read_lines(src)
    cards: list[tuple[str, str]] = []
    i = 0
    while i < len(lines):
        m = re.match(r"^#{2,4}\s+(?:Q[:：]\s*)?(.+)$", lines[i])
        if not m:
            i += 1
            continue
        question = strip_md(m.group(1))
        i += 1
        ans: list[str] = []
        while i < len(lines):
            line = lines[i]
            if re.match(r"^#{2,4}\s", line):
                break
            am = re.match(r"^(?:A[:：]|答案[:：])\s*(.*)$", line.strip())
            if am:
                ans.append(am.group(1))
                i += 1
                while i < len(lines) and lines[i].strip() and not re.match(r"^#{2,4}\s", lines[i]):
                    ans.append(lines[i].strip())
                    i += 1
                break
            i += 1
        if question and ans:
            cards.append((question.replace("\t", " "), " ".join(ans).replace("\t", " ")))

    if not cards:
        die("no Q/A cards found. Expected '### Q: ...' followed by 'A: ...' lines.")
    tsv = "\n".join(f"{q}\t{a}" for q, a in cards) + "\n"
    dst.write_text(tsv, encoding="utf-8")
    print(f"[anki] {len(cards)} cards -> {dst}")


# ---------- cli ----------

def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, help_text in (
        ("docx", "Markdown -> Word"),
        ("canvas", "Markdown headings -> Obsidian Canvas"),
        ("anki", "Q/A markdown -> Anki TSV"),
    ):
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument("src", type=Path)
        sp.add_argument("dst", type=Path)
    args = p.parse_args()
    src, dst = args.src.expanduser(), args.dst.expanduser()
    dst.parent.mkdir(parents=True, exist_ok=True)
    if args.cmd == "docx":
        cmd_docx(src, dst)
    elif args.cmd == "canvas":
        cmd_canvas(src, dst)
    elif args.cmd == "anki":
        cmd_anki(src, dst)


if __name__ == "__main__":
    main()
