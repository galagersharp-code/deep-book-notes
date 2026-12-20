# deep-book-notes

A [ZCode](https://github.com) / agent **skill** that deep-reads a book and writes an Obsidian-ready knowledge package.

通读本地书籍（EPUB / PDF / TXT）→ 逐章精读 + 原文溯源 → 知识体系 + 批判性阅读 → 费曼解释 → 断点续读 → 导出 Markdown / Word / 思维导图 / 复习题。

License: **MIT**.

This repository is a reusable workflow. It does **not** include any copyrighted book text.

## 八项能力

| 能力 | 实现 |
|---|---|
| 全书通读 | `progress.md` 台账逐章标记状态，未读/已精读/已略读 + 略读原因 |
| 逐章精读 | 每章五要素卡片：核心观点 / 论证逻辑 / 案例细节 / 术语白话 / 前后章关系 |
| 原文溯源 | `【chNNN@offset】` 锚点，PDF 附 `page_map.json` 页码，不确定标（待考） |
| 知识体系 | 3–5 条论证弧 + 章节关系图（Mermaid / Obsidian Canvas） |
| 批判性阅读 | 隐含假设 / 局限性 / 至少一条严肃批评，与网评分开 |
| 深度理解 | 3–5 张费曼卡：大白话 + 类比 + 完整讲述 + 卡壳点 + 检验题 |
| 长期记忆 | 说「继续」从 `progress.md` 恢复；超长篇支持并行分片 + 分段落盘 |
| 成果输出 | Markdown / Word / Obsidian Canvas 思维导图 / Anki 复习题 TSV |

## What it does

当你要求「仔细阅读这本书并写成 Obsidian 笔记」，skill 让模型：

1. 用 `scripts/extract_book.py` 提取真实文本（EPUB-as-zip、标题感知、章文件）。
2. 自检切章质量：过度切章 / 第一章吞全文两类坑已内置守卫。
3. 建阅读台账，按章分批读（3–6 章或 15–25k 字一批），不塞爆上下文。
4. 每章标锚点溯源，画知识框架，做批判性阅读。
5. 挑难懂概念写费曼卡，检索公开评价（含批评），写独立思考。
6. 输出单个 UTF-8 笔记 + 逐章附录 + 按需导出其它格式。

## Works with every Agent Skills client

`SKILL.md` follows the open Agent Skills standard (agentskills.io): standard frontmatter, relative paths, no vendor-specific fields. One folder works in all agents below — the only difference is **where** each agent looks.

| Agent | Personal (global) path | Project path |
|---|---|---|
| Claude Code | `~/.claude/skills/` | `.claude/skills/` |
| OpenAI Codex | `~/.codex/skills/` | `.agents/skills/` |
| Cursor | `~/.cursor/skills/` | `.cursor/skills/`, `.agents/skills/` |
| Gemini CLI | `~/.gemini/skills/` | `.gemini/skills/`, `.agents/skills/` |
| GitHub Copilot / VS Code | `~/.copilot/skills/` | `.github/skills/`, `.agents/skills/` |
| Windsurf | `~/.codeium/windsurf/skills/` | `.windsurf/skills/` |
| WorkBuddy | `~/.workbuddy/skills/` | `.workbuddy/skills/` |
| ZCode | `~/.zcode/skills/` | `.zcode/skills/` |
| TRAE | `~/.trae/skills/` | `.trae/skills/` |
| OpenCode / Amp / Cline / Kiro / Antigravity | `~/.agents/skills/` | `.agents/skills/` |

`~/.agents/skills/` is the widely adopted shared convention — many agents read it.

## Install (one command, all agents)

Clone once, then link into every detected agent path:

```bash
git clone https://github.com/galagersharp-code/deep-book-notes.git ~/deep-book-notes
cd ~/deep-book-notes
bash scripts/install.sh          # macOS / Linux / Git Bash
```

On Windows PowerShell:

```powershell
git clone https://github.com/galagersharp-code/deep-book-notes.git "$env:USERPROFILE\deep-book-notes"
cd "$env:USERPROFILE\deep-book-notes"
powershell -ExecutionPolicy Bypass -File scripts\install.ps1
```

The installer prefers **symlinks / junctions** (one source of truth, edits propagate everywhere), falls back to copy, skips the source itself, and backs up anything it replaces. Preview first with `--dry-run` / `-DryRun`; force copies with `--copy` / `-Copy`.

For a single project, clone/copy straight into `<project>/.agents/skills/deep-book-notes/` (or the agent's own project path from the table). Restart the agent session so it rediscovers skills.

## Use

不需要念 skill 名，自然语言即可触发：

- `用尽办法仔细阅读这本书，结合网上评价写思考，生成 md 给我用 Obsidian 打开`
- `通读这个 EPUB，写一份阅读笔记，要有费曼解释和复习题`
- `Read this book and make an Obsidian note with reviews and my own take`
- `继续` —— 长书中断后，从 `progress.md` 恢复而不是重新提取

Extractor（agent 会自己跑）：

```bash
python scripts/extract_book.py "/path/to/book.epub" --out-dir "_book_extract/example"
```

Requires Python 3.9+。EPUB / HTML / TXT 用标准库；PDF 需要 `pypdf` 或 `pymupdf`；mobi/azw3 需先用 calibre 转 EPUB。

## Scripts

```bash
# 1. 提取：产物 full_text.txt / chapters.json(含 anchor) / page_map.json / progress.md / preview.md
python scripts/extract_book.py "<book>" --out-dir "<extract_dir>"

# 2. 分片读取（超长篇并行精读用）：某 agent 认领 50–60 章
python scripts/read_range.py "<extract_dir>" 1 58 --slice 12000 --from 1

# 3. 导出
python scripts/export_outputs.py docx   "<note.md>"     "<out.docx>"
python scripts/export_outputs.py canvas "<note.md>"     "<out.canvas>"   # Obsidian 思维导图
python scripts/export_outputs.py anki   "<review.md>"   "<out.tsv>"      # Anki 可导入
```

`docx` 优先 pandoc，退而 python-docx；两者都没有会明确提示安装命令，不静默失败。
`canvas` 把 Markdown 标题层级转成 Obsidian 原生思维导图节点。
`anki` 解析 `### Q: ...` + `A: ...` 结构的复习题，输出 Tab 分隔 TSV。

## Output

Markdown 主笔记：`《短标题》_阅读笔记.md`
逐章附录：`《短标题》_逐章精读.md`（主笔记用 wikilink 链接）

结构见 [`assets/note-template.md`](assets/note-template.md)：YAML、abstract callout、知识体系、逐章精读（溯源）、金句、公开评价、批判性阅读、费曼解释、独立思考、复习题、人物速查、并列阅读、Obsidian 打开路径、版权声明。

## What this is not

- Not a book piracy tool. Do not commit EPUBs or `full_text.txt` to git.
- Not a substitute for the book. The note is a guide.
- Not a generic “summarize this PDF” prompt. The point is *coverage + judgment + traceability*.

## Layout

```text
deep-book-notes/
├── SKILL.md                    # agent instructions
├── LICENSE                     # MIT
├── README.md
├── assets/note-template.md     # Obsidian note skeleton
└── scripts/
    ├── extract_book.py         # local extractor + anchor + progress ledger
    ├── read_range.py           # bounded slice reader for parallel deep-read
    ├── export_outputs.py       # docx / canvas / anki converter
    ├── install.sh              # one-command install for all agents (bash)
    └── install.ps1             # one-command install for all agents (Windows)
```

## Try these prompts

1. `仔细阅读 <path-to.epub>，把握主要内容，结合互联网评价写思考，生成 md 用 Obsidian 打开，附费曼解释和复习题`
2. `继续` — 长书中断后从 `_book_extract/` 与进度台账恢复。
3. `Read <path-to.pdf> and write an Obsidian note; I care more about what aged badly than a chapter list; export a Word version too`

## Contributing

Issues and PRs welcome. Keep `SKILL.md` under ~500 lines; put extra domain notes in `references/` if needed. Do not add copyrighted books or large extracts to the repo.
