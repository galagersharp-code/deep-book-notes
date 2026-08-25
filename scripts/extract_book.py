#!/usr/bin/env python3
"""Extract a book file into chapter-sized UTF-8 text for deep reading.

Stdlib only for EPUB / HTML / TXT. PDF uses pypdf or PyMuPDF if installed.
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

HEADING_RE = re.compile(
    r"(?m)^(?:#{1,3}[ \t]+.+|"
    r"第[零〇一二三四五六七八九十百千0-9]+章[ \t　]*.+|"
    r"(?:CHAPTER|Chapter|CHAPTER)\s+[0-9IVXLC]+[.\s].+|"
    r"PART\s+[0-9IVXLC]+[.\s].+)$"
)

CN_CHAPTER_RE = re.compile(
    r"(第[零〇一二三四五六七八九十百千0-9]+章[ \t　]*[^\n]{0,80})"
)


def die(msg: str, code: int = 1) -> None:
    print(msg, file=sys.stderr)
    raise SystemExit(code)


def slugify(name: str) -> str:
    s = re.sub(r"[^\w\u4e00-\u9fff\-]+", "_", name, flags=re.UNICODE)
    return s.strip("_")[:80] or "book"


def unescape(text: str) -> str:
    return html_lib.unescape(text)


def html_to_text(raw: str) -> str:
    raw = re.sub(r"(?is)<script[^>]*>.*?</script>", "", raw)
    raw = re.sub(r"(?is)<style[^>]*>.*?</style>", "", raw)
    raw = re.sub(r"(?i)<h1[^>]*>", "\n\n# ", raw)
    raw = re.sub(r"(?i)</h1>", "\n\n", raw)
    raw = re.sub(r"(?i)<h2[^>]*>", "\n\n## ", raw)
    raw = re.sub(r"(?i)</h2>", "\n\n", raw)
    raw = re.sub(r"(?i)<h3[^>]*>", "\n\n### ", raw)
    raw = re.sub(r"(?i)</h3>", "\n\n", raw)
    raw = re.sub(
        r'(?i)<p[^>]*class="[^"]*(?:heading|title|chapter)[^"]*"[^>]*>',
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
                # some EPUBs encode spaces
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
    try:
        from pypdf import PdfReader  # type: ignore
    except ImportError:
        PdfReader = None  # type: ignore
    if PdfReader is not None:
        reader = PdfReader(str(path))
        pages = []
        for i, page in enumerate(reader.pages):
            t = page.extract_text() or ""
            pages.append(t)
        return "\n\n".join(pages), {"format": "pdf", "engine": "pypdf", "pages": len(pages)}
    try:
        import fitz  # type: ignore
    except ImportError:
        die(
            "PDF extraction needs pypdf or PyMuPDF. Install one of:\n"
            "  pip install pypdf\n  pip install pymupdf"
        )
    doc = fitz.open(str(path))
    pages = [page.get_text() for page in doc]
    return "\n\n".join(pages), {"format": "pdf", "engine": "pymupdf", "pages": len(pages)}


def split_chapters(text: str) -> list[dict]:
    matches = list(HEADING_RE.finditer(text))
    if len(matches) < 3:
        matches = list(CN_CHAPTER_RE.finditer(text))

    if len(matches) < 2:
        size = 12000
        chunks = []
        for i in range(0, len(text), size):
            piece = text[i : i + size]
            chunks.append(
                {
                    "id": i // size + 1,
                    "title": f"Section {i // size + 1}",
                    "start": i,
                    "end": i + len(piece),
                    "char_count": len(piece),
                }
            )
        return chunks

    starts = [m.start() for m in matches]
    titles = [re.sub(r"\s+", " ", m.group(0)).strip(" #") for m in matches]
    if starts[0] > 0:
        starts = [0] + starts
        titles = ["Front matter"] + titles

    chapters = []
    for i, start in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else len(text)
        body = text[start:end]
        chapters.append(
            {
                "id": i + 1,
                "title": titles[i][:120],
                "start": start,
                "end": end,
                "char_count": len(body),
            }
        )
    return chapters


def write_outputs(out_dir: Path, text: str, meta: dict, source: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    chapters = split_chapters(text)
    meta = {
        **meta,
        "source": str(source),
        "char_count": len(text),
        "chapter_count": len(chapters),
    }
    (out_dir / "full_text.txt").write_text(text, encoding="utf-8")
    (out_dir / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out_dir / "chapters.json").write_text(
        json.dumps(chapters, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    chap_dir = out_dir / "chapters"
    chap_dir.mkdir(exist_ok=True)
    previews = ["# Chapter preview\n"]
    for ch in chapters:
        body = text[ch["start"] : ch["end"]]
        num = f"{ch['id']:03d}"
        safe = slugify(ch["title"])
        (chap_dir / f"{num}_{safe}.txt").write_text(body, encoding="utf-8")
        head = body[:800].replace("\n", " ").strip()
        tail = body[-500:].replace("\n", " ").strip() if len(body) > 1300 else ""
        previews.append(
            f"\n## {ch['id']}. {ch['title']}\n"
            f"- chars: {ch['char_count']}\n"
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
    if suffix == ".epub":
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
