---
name: deep-book-notes
description: Deep-read a book into an Obsidian-ready markdown note — extract EPUB/PDF/TXT, map every chapter from the actual text, gather public reviews, and write independent thinking. Use whenever the user asks to 读书, 通读, 仔细阅读, 阅读笔记, 书评, 把握主要内容, 结合评价写思考, 用尽办法读完一本书, generate a .md for Obsidian, or understand a book from a local file (even if they never say "skill" or "Obsidian").
---

# Deep Book Notes

Turn a book file (or a clearly identified title) into one Obsidian vault note: argument map, chapter-level reading, public reception, and the user's own thinking. The note is a guide, not a pirate copy of the book.

Match the user's language. Default to Chinese if they wrote in Chinese.

## Do this, in order

1. Locate the source.
2. Extract text with `scripts/extract_book.py` (do not reinvent unzip/grep).
3. Build a chapter map from the extract, then read in batches.
4. Collect public reviews and bibliographic facts from the web.
5. Write independent thinking that is not a restatement of the summary.
6. Write one Obsidian markdown file and tell the user how to open it.

If a later turn says 「继续」, resume from existing extracts and the partial note. Never restart extraction from scratch unless the extract is missing or corrupt.

## 1. Source

Prefer a local file the user attached or named (`.epub`, `.pdf`, `.txt`, `.html`, `.mobi`, `.azw3`).

- EPUB is a zip of XHTML. Tag-aware extraction beats grepping raw HTML.
- On Windows, `python3` may not exist. Try `python`, then `py -3`.
- If only a title is given, say clearly that there is no full text, then work from legally available summaries, author pages, and reviews. Do not fetch pirated copies.

Create a working directory next to the output note (default: the user's workspace):

```text
_book_extract/<slug>/
```

Run the bundled script from this skill directory:

```bash
python scripts/extract_book.py "/absolute/path/to/book.epub" --out-dir "_book_extract/<slug>"
```

Read `meta.json` and `chapters.json` first. Use `preview.md` to map structure. Open `chapters/NNN.txt` only for the batch you are reading now.

Do not commit extracts, EPUBs, or full text to git.

## 2. Extraction pitfalls

These waste turns. Avoid them:

- Grepping `<h1>` in EPUB HTML often returns nothing; titles may live in `<p class="kindle-cn-heading1">` or similar.
- Chinese chapter heads may use a fullwidth space (`　`), not ASCII space. Concatenated TOCs are common.
- A failed chapter regex is not a reason to rerun the same command. Change the heuristic or split on the script's heading markers.
- Do not load 300k–1M characters into one prompt. Batch by chapter groups (about 3–6 chapters, or ~15–25k characters of source per pass).
- Keep running notes in the output `.md` or a scratch `chapter_notes.md` so a context reset does not destroy the read.

If the script fails, read its stderr, fix the invocation, and continue. Fall back to `zipfile` + HTML-to-text only after the script is genuinely unusable.

## 3. How to read

Goal: know what the book argues, how it is built, and where it is weak. Not a page-by-page recap.

For each batch, capture:

- The claim of the section (one or two sentences)
- The load-bearing examples, terms, or people
- A short quote only when the wording itself matters (fair use, a few lines)
- Tension with earlier chapters

After all batches, write a map of 3–5 arcs, not a dump of the table of contents. Tell a skimming reader which chapters are enough.

If the book has a manifesto list, laws, or framework (the thing people screenshot), transcribe it carefully from the source text and keep it as its own section.

## 4. Web context

Search after you understand the book's own argument, so reviews do not replace reading.

Look for, and name, sources:

- Author site, preface, later interviews
- Wikipedia / encyclopedia entries (EN and the book's language)
- Library or publisher pages (ISBN, year, translator)
- Aggregators: Douban for Chinese editions, Goodreads for English, plus 1–2 long reviews
- A serious criticism, not only praise

Record numbers with date and source (e.g. Douban 8.6 / 17k ratings). If a fetch 404s or times out, try another URL. Do not invent ratings.

Separate:

- What the book claims
- What admirers use it for
- What critics say is missing (politics, rigor, dated tech, translation quality)

## 5. Thinking

Section 「我的思考」 must add something the book and the reviews did not already say. Useful moves:

- What aged well vs. what the years contradicted
- Where two of the author's principles collide
- What the book would look like as an ethic, not a forecast
- What a skeptical expert in one of its fields would reject
- Three sentences the reader can actually take away

Do not write fan mail. Do not write a takedown that ignores what the book got right.

## 6. Output file

Write **one** markdown file in the user's workspace (or the path they named):

```text
《短标题》_阅读笔记.md
```

Use UTF-8. Follow `assets/note-template.md`. Required pieces:

- YAML frontmatter (`title`, `aliases`, `tags`, `author`, `source`, `created`)
- Obsidian callouts: `> [!abstract]`, `> [!quote]`
- Wikilink suggestions for vault topics
- A final section 「用 Obsidian 打开」 with the **absolute path** and the two usual methods (open the folder as a vault, or copy the file into an existing vault)
- A copyright / ethics line: this is a reading guide; it is not a substitute for the book; do not paste the full text

Keep quotes short. Do not reproduce chapters.

YAML example:

```yaml
---
title: 书名
aliases:
  - 短名
  - English title
tags:
  - 读书笔记
author: 作者
year: 1994
source: EPUB 通读 + 公开书评
created: 2026-08-25
---
```

## 7. Done means

- The note exists on disk.
- Chapter coverage matches the extract (no silent skips). If a stretch was skimmed, say so.
- Reviews include at least one critical voice.
- Thinking is distinct from summary.
- The user can open the file in Obsidian without guessing the path.

## Anti-patterns

- Summarizing from memory or marketing copy when the EPUB is sitting on disk
- Repeating the same broken extraction command
- A 20-section TOC paraphrase with no argument
- Dumping the whole book into chat or into the note
- Publishing copyrighted full text into a git repo
- Asking the user to paste chapters that you can extract yourself
