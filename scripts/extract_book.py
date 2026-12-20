#!/usr/bin/env python3
"""Extract a book file into chapter-sized UTF-8 text for deep reading.

Stdlib only for EPUB / HTML / TXT. PDF uses pypdf or PyMuPDF if installed.

v2 adds: robust chapter splitting (bare "第N章" lines, TOC de-duplication,
over-split guard), source anchors, PDF page map, and a reading-progress ledger.
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
import re
import sys
import zipfile
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree as ET

HEADING_RE = re.compile(
    r"(?m)^(?:#{1,3}[ \t]+.+|"
    r"第[零〇一二三四五六七八九十百千0-9]+章[ \t　]*.+|"
    r"(?:CHAPTER|Chapter|CHAPTER)\s+[0-9IVXLC]+[.\s].+|"
    r"PART\s+[0-9IVXLC]+[.\s].+)$"
)

# 正文标题常是裸文本行「第1章」，标题在下一行；目录区则有「第1章　标题」。
BARE_CHAPTER_RE = re.compile(
    r"(?m)^\s*(第[零〇一二三四五六七八九十百千0-9]+章)\s*$"
)

CN_CHAPTER_RE = re.compile(
    r"(第[零〇一二三四五六七八九十百千0-9]+章[ \t　]*[^\n]{0,80})"
)

CN_DIGITS = {
    "零": 0, "〇": 0, "一": 1, "二": 2, "三": 3, "四": 4,
    "五": 5, "六": 6, "七": 7, "八": 8, "九": 9,
}
CN_UNITS = {"十": 10, "百": 100, "千": 1000}


def die(msg: str, code: int = 1) -> None:
    print(msg, file=sys.stderr)
    raise SystemExit(code)


def slugify(name: str) -> str:
    s = re.sub(r"[^\w\u4e00-\u9fff\-]+", "_", name, flags=re.UNICODE)
    return s.strip("_")[:80] or "book"


def unescape(text: str) -> str:
    return html_lib.unescape(text)


def cn_to_int(s: str) -> int | None:
    """中文数字转阿拉伯数字；混合或超出表则返回 None。"""
    if not s:
        return None
    if s.isdigit():
        return int(s)
    total, section, number = 0, 0, 0
    seen = False
    for ch in s:
        if ch in CN_DIGITS:
            number = CN_DIGITS[ch]
            seen = True
        elif ch in CN_UNITS:
            unit = CN_UNITS[ch]
            section += (number or 1) * unit
            number = 0
            seen = True
        else:
            return None
    return section + number if seen else None


def parse_chapter_no(title: str) -> int | None:
    """从标题里解析章号，用于目录/正文去重。前言等返回 None。"""
    m = re.search(r"第\s*([零〇一二三四五六七八九十百千0-9]+)\s*章", title)
    if m:
        return cn_to_int(m.group(1))
    m = re.search(r"\b(?:CHAPTER|Chapter|PART|Part)\s+([0-9IVXLC]+)\b", title)
    if m:
        token = m.group(1)
        if token.isdigit():
            return int(token)
        roman = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}
        total, prev = 0, 0
        for ch in reversed(token.upper()):
            v = roman.get(ch, 0)
            total += v if v >= prev else -v
            prev = max(prev, v)
        return total or None
    return None


def html_to_text(raw: str) -> str:
    raw = re.sub(r"(?is)<script[^>]*>.*?</script>", "", raw)
    raw = re.sub(r"(?is)<style[^>]*>.*?</style>", "", raw)
    raw = re.sub(r"(?i)<h1[^>]*>", "\n\n# ", raw)
    raw = re.sub(r"(?i)</h1>", "\n\n", raw)
    raw = re.sub(r"(?i)<h2[^>]*>", "\n\n## ", raw)
    raw = re.sub(r"(?i)</h2>", "\n\n", raw)
    raw = re.sub(r"(?i)<h3[^>]*>", "\n\n### ", raw)
    raw = re.sub(r"(?i)</h3>", "\n\n", raw)
    # 关键修复：只有 heading/chapter 类才升为章标题。
    # 旧版把 class 含 title 的 <p> 也升成 # ，导致「小节标题」被当成章，
    # 《纳瓦尔宝典》被切成 153 个几十字的碎片。
    raw = re.sub(
        r'(?i)<p[^>]*class="[^"]*(?:heading|chapter)[^"]*"[^>]*>',
        "\n\n# ",
        raw,
    )
    raw = re.sub(r"(?i)<br\s*/?>", "\n", raw)
    raw = re.sub(r"(?i)</p>", "\n\n", raw)
    raw = re.sub(r"(?i)</div>", "\n", raw)
    raw = re.sub(r"(?i)</(li|tr|h4|h5|h6)>", "\n", raw)
    raw = re.sub(r"<[^>]+>", "", raw)
    text = unescape(raw)
    text = text.replace("\xa0", " ").replace("\u3000", "　")
    text = re.sub(r"\r\n?", "\n", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def local_name(tag: str) -> str:
    return tag.split("}")[-1] if tag else tag


def parse_opf_spine(zf: zipfile.ZipFile) -> tuple[list[str], dict]:
    names = zf.namelist()
    opf_path = None
    meta: dict = {}
    try:
        container = zf.read("META-INF/container.xml")
        root = ET.fromstring(container)
        for el in root.iter():
            if local_name(el.tag) == "rootfile" and el.attrib.get("full-path"):
                opf_path = el.attrib["full-path"]
                break
    except KeyError:
        pass
    if not opf_path:
        for n in names:
            if n.lower().endswith(".opf"):
                opf_path = n
                break
    if not opf_path:
        htmls = [
            n
            for n in names
            if n.lower().endswith((".html", ".xhtml", ".htm"))
            and "meta-inf" not in n.lower()
        ]
        htmls.sort()
        return htmls, meta

    opf = ET.fromstring(zf.read(opf_path))
    opf_dir = str(Path(opf_path).parent).replace("\\", "/")
    if opf_dir == ".":
        opf_dir = ""

    id_to_href: dict[str, str] = {}
    for el in opf.iter():
        ln = local_name(el.tag)
        if ln == "item" and el.attrib.get("id") and el.attrib.get("href"):
            id_to_href[el.attrib["id"]] = el.attrib["href"]
        elif ln == "title" and el.text and "title" not in meta:
            meta["title"] = el.text.strip()
        elif ln == "creator" and el.text:
            meta.setdefault("creators", []).append(el.text.strip())
        elif ln == "language" and el.text:
            meta["language"] = el.text.strip()

    spine: list[str] = []
    for el in opf.iter():
        if local_name(el.tag) == "itemref":
            href = id_to_href.get(el.attrib.get("idref", ""))
            if not href:
                continue
            full = f"{opf_dir}/{href}" if opf_dir else href
            full = full.replace("\\", "/")
            while "/./" in full:
                full = full.replace("/./", "/")
            spine.append(full)
    return spine, meta


def extract_epub(path: Path) -> tuple[str, dict]:
    with zipfile.ZipFile(path) as zf:
        spine, meta = parse_opf_spine(zf)
        chunks: list[str] = []
        for href in spine:
            lower = href.lower()
            if not lower.endswith((".html", ".xhtml", ".htm", ".xml")):
                continue
            try:
                data = zf.read(href)
            except KeyError:
                alt = href.replace("%20", " ")
                try:
                    data = zf.read(alt)
                except KeyError:
                    continue
            try:
                raw = data.decode("utf-8")
            except UnicodeDecodeError:
                raw = data.decode("utf-8", errors="replace")
            piece = html_to_text(raw)
            if piece:
                chunks.append(piece)
        text = "\n\n".join(chunks)
        meta["format"] = "epub"
        meta["spine_html_files"] = len(chunks)
        return text, meta


def extract_txt(path: Path) -> tuple[str, dict]:
    data = path.read_bytes()
    for enc in ("utf-8", "utf-8-sig", "gb18030", "big5", "latin-1"):
        try:
            return data.decode(enc), {"format": "txt", "encoding": enc}
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace"), {"format": "txt", "encoding": "utf-8-replace"}


def extract_html(path: Path) -> tuple[str, dict]:
    text, meta = extract_txt(path)
    return html_to_text(text), {**meta, "format": "html"}


def extract_pdf(path: Path) -> tuple[str, dict]:
    page_map: list[dict] = []
    try:
        from pypdf import PdfReader  # type: ignore
    except ImportError:
        PdfReader = None  # type: ignore
    if PdfReader is not None:
        reader = PdfReader(str(path))
        pages, cursor = [], 0
        for i, page in enumerate(reader.pages):
            t = page.extract_text() or ""
            page_map.append({"page": i + 1, "start": cursor, "end": cursor + len(t)})
            pages.append(t)
            cursor += len(t) + 2  # "\n\n".join 的分隔
        text = "\n\n".join(pages)
        return text, {
            "format": "pdf", "engine": "pypdf", "pages": len(pages),
            "page_map": page_map,
        }
    try:
        import fitz  # type: ignore
    except ImportError:
        die(
            "PDF extraction needs pypdf or PyMuPDF. Install one of:\n"
            "  pip install pypdf\n  pip install pymupdf"
        )
    doc = fitz.open(str(path))
    pages, cursor = [], 0
    for i, page in enumerate(doc):
        t = page.get_text()
        page_map.append({"page": i + 1, "start": cursor, "end": cursor + len(t)})
        pages.append(t)
        cursor += len(t) + 2
    return "\n\n".join(pages), {
        "format": "pdf", "engine": "pymupdf", "pages": len(pages),
        "page_map": page_map,
    }


def collect_anchors(text: str) -> list[dict]:
    """收集章标题候选，含正文裸行「第N章」。"""
    anchors: list[dict] = []
    for m in HEADING_RE.finditer(text):
        title = re.sub(r"\s+", " ", m.group(0)).strip(" #")
        anchors.append({
            "pos": m.start(), "title": title,
            "no": parse_chapter_no(title), "kind": "heading",
        })
    for m in BARE_CHAPTER_RE.finditer(text):
        tail = text[m.end(): m.end() + 200]
        nxt = re.search(r"[^\n\s][^\n]{0,80}", tail)
        title = m.group(1)
        if nxt and nxt.group(0).strip() and parse_chapter_no(nxt.group(0)) is None:
            title = title + "　" + nxt.group(0).strip()
        anchors.append({
            "pos": m.start(), "title": title[:120],
            "no": parse_chapter_no(m.group(1)), "kind": "bare",
        })
    anchors.sort(key=lambda a: a["pos"])
    return anchors


def dedupe_anchors(anchors: list[dict], text_len: int) -> list[dict]:
    """同一章号在目录区和正文各出现一次时，保留正文那次（到下一锚点更远）。"""
    for i, a in enumerate(anchors):
        a["gap"] = (anchors[i + 1]["pos"] if i + 1 < len(anchors) else text_len) - a["pos"]
    groups: dict[int, list[dict]] = {}
    for a in anchors:
        if a["no"] is not None:
            groups.setdefault(a["no"], []).append(a)
    keep: set[int] = set()
    for items in groups.values():
        if len(items) == 1:
            keep.add(id(items[0]))
            continue
        best = max(items, key=lambda a: (a["gap"], a["pos"]))
        keep.add(id(best))
    return [a for a in anchors if a["no"] is None or id(a) in keep]


def drop_toc_clusters(anchors: list[dict]) -> list[dict]:
    """删掉连成一串、间距极小的目录残留锚点。"""
    if len(anchors) < 6:
        return anchors
    gaps = sorted(a["gap"] for a in anchors[:-1] if a["gap"] > 0)
    median = gaps[len(gaps) // 2]
    threshold = max(60, median * 0.08)
    kept = [a for i, a in enumerate(anchors) if a["gap"] >= threshold or i == len(anchors) - 1]
    return kept if len(kept) >= 2 else anchors


def build_chapters(anchors: list[dict], text_len: int) -> list[dict]:
    chapters = []
    for i, a in enumerate(anchors):
        start = a["pos"]
        end = anchors[i + 1]["pos"] if i + 1 < len(anchors) else text_len
        chapters.append({
            "id": i + 1,
            "anchor": f"ch{i + 1:03d}",
            "title": a["title"][:120],
            "start": start,
            "end": end,
            "char_count": end - start,
            "source_kind": a["kind"],
        })
    return chapters


def fixed_chunks(text: str, size: int = 12000) -> list[dict]:
    chapters = []
    for i in range(0, len(text), size):
        piece = text[i: i + size]
        chapters.append({
            "id": i // size + 1,
            "anchor": f"ch{i // size + 1:03d}",
            "title": f"Section {i // size + 1}",
            "start": i, "end": i + len(piece),
            "char_count": len(piece), "source_kind": "fixed-chunk",
        })
    return chapters


def split_chapters(text: str) -> tuple[list[dict], str]:
    """返回 (chapters, strategy)，strategy 便于自检。"""
    anchors = drop_toc_clusters(dedupe_anchors(collect_anchors(text), len(text)))
    strategy = "headings"

    if len(anchors) < 2:
        return fixed_chunks(text), "fixed-chunk (no headings found)"

    chapters = build_chapters(anchors, len(text))

    # 自检 1：过度切章 —— 中位章长太短，说明把小节标题当章了。
    lengths = sorted(c["char_count"] for c in chapters)
    median_len = lengths[len(lengths) // 2]
    if len(chapters) >= 15 and median_len < 1500:
        chapters = fixed_chunks(text)
        strategy = f"fixed-chunk (over-split guard: median {median_len} chars)"

    # 自检 2：切不动 —— 第一章吞掉绝大部分正文，说明正文裸章号没被识别。
    elif len(chapters) >= 2 and chapters[0]["char_count"] > len(text) * 0.6:
        bare = drop_toc_clusters(dedupe_anchors(
            [a for a in collect_anchors(text) if a["kind"] == "bare"], len(text)
        ))
        if len(bare) >= 2:
            chapters = build_chapters(bare, len(text))
            strategy = "bare-chapter-lines (first-chapter swallow guard)"
        else:
            chapters = fixed_chunks(text)
            strategy = "fixed-chunk (swallow guard, no bare lines)"

    return chapters, strategy


def write_progress(out_dir: Path, meta: dict, chapters: list[dict], source: Path) -> None:
    title = str(meta.get("title") or source.stem).replace("|", "\\|")
    lines = [
        f"# 阅读进度 · 《{title}》",
        "",
        f"- 源文件：`{source}`",
        f"- 总章数：{len(chapters)}　总字数：{meta.get('char_count', 0)}",
        f"- 最后更新：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "| 章 | 标题 | 锚点 | 字数 | 状态 | 略读原因 |",
        "|---|---|---|---|---|---|",
    ]
    for ch in chapters:
        t = ch["title"].replace("|", "\\|")[:60]
        lines.append(
            f"| {ch['id']:03d} | {t} | {ch['anchor']} | {ch['char_count']} | 未读 | |"
        )
    (out_dir / "progress.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_outputs(out_dir: Path, text: str, meta: dict, source: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    chapters, strategy = split_chapters(text)
    page_map = meta.pop("page_map", None)
    meta = {
        **meta,
        "source": str(source),
        "char_count": len(text),
        "chapter_count": len(chapters),
        "split_strategy": strategy,
    }
    (out_dir / "full_text.txt").write_text(text, encoding="utf-8")
    (out_dir / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out_dir / "chapters.json").write_text(
        json.dumps(chapters, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if page_map:
        (out_dir / "page_map.json").write_text(
            json.dumps(page_map, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    write_progress(out_dir, meta, chapters, source)

    chap_dir = out_dir / "chapters"
    chap_dir.mkdir(exist_ok=True)
    previews = [f"# Chapter preview\n\n- split strategy: `{strategy}`\n"]
    for ch in chapters:
        body = text[ch["start"]: ch["end"]]
        num = f"{ch['id']:03d}"
        safe = slugify(ch["title"])
        (chap_dir / f"{num}_{safe}.txt").write_text(body, encoding="utf-8")
        head = body[:800].replace("\n", " ").strip()
        tail = body[-500:].replace("\n", " ").strip() if len(body) > 1300 else ""
        previews.append(
            f"\n## {ch['id']}. {ch['title']}\n"
            f"- anchor: {ch['anchor']}   chars: {ch['char_count']}\n"
            f"- file: chapters/{num}_{safe}.txt\n"
            f"- head: {head}\n"
            + (f"- tail: {tail}\n" if tail else "")
        )
    (out_dir / "preview.md").write_text("\n".join(previews), encoding="utf-8")
    print(json.dumps({"ok": True, "out_dir": str(out_dir), **meta}, ensure_ascii=False))


def main() -> None:
    p = argparse.ArgumentParser(description="Extract a book into chapter text files.")
    p.add_argument("source", help="Path to .epub / .pdf / .txt / .html")
    p.add_argument("--out-dir", required=True, help="Directory for extract outputs")
    args = p.parse_args()
    source = Path(args.source).expanduser()
    if not source.is_file():
        die(f"not a file: {source}")
    suffix = source.suffix.lower()
    if suffix in {".epub", ".mobi", ".azw3"}:
        if suffix != ".epub":
            die(f"{suffix} needs a converter to EPUB first (e.g. calibre ebook-convert)")
        text, meta = extract_epub(source)
    elif suffix == ".pdf":
        text, meta = extract_pdf(source)
    elif suffix in {".html", ".htm", ".xhtml"}:
        text, meta = extract_html(source)
    else:
        text, meta = extract_txt(source)
    if len(text.strip()) < 200:
        die("extracted text is too short; check the file or encoding")
    write_outputs(Path(args.out_dir), text, meta, source)


if __name__ == "__main__":
    main()
