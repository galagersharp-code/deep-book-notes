---
name: deep-book-notes
description: Deep-read a book into an Obsidian-ready knowledge package — extract EPUB/PDF/TXT, track reading progress chapter by chapter, quote with source anchors, build a knowledge map, read critically, explain hard ideas Feynman-style, resume across sessions, and export Markdown / Word / mind map / review questions. Use whenever the user asks to 读书, 通读, 仔细阅读, 精读, 阅读笔记, 书评, 把握主要内容, 结合评价写思考, 用尽办法读完一本书, 费曼, 复习题, 思维导图, generate a .md for Obsidian, or understand a book from a local file (even if they never say "skill" or "Obsidian").
license: MIT
compatibility: Works with any agent that reads the Agent Skills open standard (SKILL.md). Python 3.9+; optional pandoc/python-docx for Word export.
---

# Deep Book Notes

把一本书变成一个**可追溯、可续读、可复习**的 Obsidian 知识包：逐章精读 + 原文溯源 + 知识框架 + 批判性阅读 + 费曼解释 + 多格式输出。笔记是导读与思考，不是原书的盗版复制。

匹配用户语言；中文提问就用中文写。术语第一次出现给一句白话解释。

## 八项能力速览

| 能力 | 落点 | 产物 |
|---|---|---|
| 全书通读 | 阶段 2 阅读台账，逐章标记状态 | `_book_extract/<slug>/progress.md` |
| 逐章精读 | 阶段 3 五要素卡片 | 主笔记第 3 节 + 逐章附录 |
| 原文溯源 | 阶段 3 锚点引用 | `【chNNN@offset】`，PDF 带页码 |
| 知识体系 | 阶段 4 章节关系图 | 主笔记第 2 节 + Canvas |
| 批判性阅读 | 阶段 4 假设/局限/争议 | 主笔记第 6 节 |
| 深度理解 | 阶段 5 费曼解释 | 主笔记第 7 节 |
| 长期记忆 | 阶段 0 续读协议 | progress.md + 部分笔记 |
| 成果输出 | 阶段 6 导出 | md / docx / canvas / 复习题 |

## 工作流总览

```
0 定位与续读检查 → 1 提取与切章 → 2 建阅读台账
→ 3 逐章精读(带锚点) → 4 知识体系+批判阅读 → 5 费曼解释
→ 6 输出(md/docx/canvas/复习题) → 7 自检
```

任何一步中断，下次用户说「继续」都从 `progress.md` 恢复，不重来。

## 落盘约定（按环境探测，别写死）

优先级：用户当次明确指定的路径 > 用户已有的 Obsidian vault > 当前工作目录。

- **笔记成品**写到 Obsidian vault。若本机存在 `D:\Obsidian\我的笔记\心隙随笔\`（仓库作者的本机默认），用它；否则探测 vault 位置或问用户。
  - 命名：`《书名》_阅读笔记.md`；系列书用 `《书名》_全系列阅读笔记.md`
  - 逐章附录同库，命名 `《书名》_逐章精读.md`，主笔记用 `[[《书名》_逐章精读]]` 链接
- **中间产物**放 vault 内 `_book_extract/<slug>/`（slug 用短名，如 `dxp`、`wly-1`）。
- 没有 vault 就写到当前工作目录，并在结尾说明可移入 vault。
- 提取的全文、EPUB 不要提交 git。

## 阶段 0：定位与续读检查（长期记忆）

1. 优先用用户附加/点名的本地文件（`.epub` `.pdf` `.txt` `.html` `.mobi` `.azw3`）。
2. 检查 `_book_extract/<slug>/progress.md` 是否已存在：
   - 存在 → 读它，从第一个未读章继续；已写的笔记段落保留，不要覆盖。
   - 不存在 → 新建（阶段 2）。
3. 只有标题没有全文时，明确告知无全文，只用合法公开摘要/作者页/书评，不找盗版。

## 阶段 1：提取与切章

在本 skill 目录下运行（Windows 上 `python3` 可能不存在，依次试 `python` / `py -3`）：

```bash
python scripts/extract_book.py "/absolute/path/to/book.epub" --out-dir "<_book_extract/<slug>>"
```

产物：`full_text.txt`、`meta.json`、`chapters.json`（含 `anchor` 定位字段）、`page_map.json`（PDF）、`preview.md`、`chapters/NNN_*.txt`、`progress.md`。

**先读 `meta.json` 和 `preview.md` 判断切章质量，再看 `chapters.json`。**

### 两个已知切章坑（脚本已修，但仍要自检）

- **过度切章**：`<p class="...title...">` 被一律升成 `# `，导致几十字一章（如《纳瓦尔宝典》153 碎片）。脚本已改为只对 `heading|chapter` 类升级；若仍出现中位章长 < 1500 字，判定为过度切章。
- **切不动**：正文标题是裸文本行 `第1章`（标题在下一行），目录区才有 `第1章　标题`，结果全文吞进第一章（如《邓小平时代》）。脚本已用「章号去重 + 目录区过滤」处理；若第一章 char_count 占全文 > 60%，判定为切不动。

**兜底解法（不信 chapters.json，自己切）**：从 `full_text.txt` 用正则取正文偏移，按相邻偏移切片：

```python
import re
t = open(r'<full_text.txt>', encoding='utf-8').read()
pats = [r"\n(第\d{1,2}章)\n", r"\n前\u3000言\n", r"\n导\u3000言\n", r"\n注\u3000释\n"]
pts = []
for p in pats:
    pts += [m.start() for m in re.finditer(p, t)]
pts = sorted(set(pts))
# 相邻 pts 切片即章；字数总和应等于 len(t)
```

自检通过后才能进入精读。切章失败不要反复跑同一条命令，换策略。

## 阶段 2：全书通读台账

`progress.md` 由脚本初始化，格式：

```markdown
# 阅读进度 · 《书名》

- 源文件：<path>
- 总章数：<N>　总字数：<M>
- 最后更新：<YYYY-MM-DD HH:MM>

| 章 | 标题 | 锚点 | 字数 | 状态 | 略读原因 |
|---|---|---|---|---|---|
| 001 | … | ch001 | 8200 | 未读 | |
```

每读完一批，立刻把对应行改成 `已精读` / `已略读`（略读必须填原因）。重复同一条命令、跳过章节而不记录，都是禁止的。

**分批原则**：每批 3–6 章或约 15–25k 字；绝不把 30 万字塞进一次提示。只打开当前批次的 `chapters/NNN_*.txt`。

**超长篇（>100 万字 / 900+ 章）**：默认分批不可行，改走「并行分片逐章精读法」——见文末专节。仍要逐章读，不允许只挑设定章交差。

## 阶段 3：逐章精读（原文溯源）

每章一张五要素卡片：

1. **核心观点**（1–2 句，这章到底主张什么）
2. **论证逻辑**（作者怎么推出来的：前提 → 推理 → 结论）
3. **案例 / 关键细节**（承载论证的例子、人物、数字）
4. **术语**（首次出现给白话解释）
5. **与前后章的关系**（呼应、转折、张力）

**溯源格式（强制）**：每个观点、案例、金句后标锚点：

```
作者认为制度是增长之源【ch007@128450】
```

- `chNNN` = `chapters.json` 里的 `anchor`；`@offset` = 该章在 `full_text.txt` 的起始字符偏移，可加局部偏移。
- PDF 另标页码：`【ch007@128450 · p.42】`，页码查 `page_map.json`。
- 引用只取几句原文（合理使用），**其余全部转述**。不确定就写「（待考）」，绝不编造页码或原文。
- 允许对注水章节一笔带过，但必须在台账标「略读」并在笔记里说明。

## 阶段 4：知识体系 + 批判性阅读

### 知识体系

1. 把全书收成 3–5 条**论证弧**（不是目录复述），每条写：章节范围 → 回答的问题 → 结论。
2. 画**章节关系**：用 Obsidian Canvas 或 Mermaid 表示「哪些章互为前提 / 哪些章反驳前文」。主笔记第 2 节放文字版，Canvas 由导出脚本生成。
3. 若书里有「定律 / 原则 / 步骤」清单，逐条按原文结构抄清，标出处章节。

### 批判性阅读

专门一节写三件事：

- **作者的隐含假设**：他默认什么成立？换一个前提结论还站得住吗？
- **局限性**：样本、时代、学科、译文的问题。
- **争议**：至少一位严肃批评者的意见（和阶段 5 的公开评价分开，这里评的是书本身）。

区分三层，不要混：书自己怎么 claim / 拥趸拿它做什么 / 批评者说它缺什么。

## 阶段 5：深度理解（费曼学习法）

挑 3–5 个**最难懂、最常被误读**的概念，每个写一张费曼卡：

```
### 概念：<术语>
1. 大白话：用一句话讲给完全不懂的人（不许用术语）
2. 类比：用一个生活场景打比方（奶茶店 / 交通 / 做饭…）
3. 讲一遍：假设讲给 10 分钟听众的完整表述
4. 卡壳点：哪里最容易讲不清？回头补原文【锚点】
5. 检验题：出一道能测出「是否真懂」的问题
```

用户是理工科背景但非该领域专家，类比优先用工程/物理/生活场景。**如果自己写不出大白话，说明没读懂——回去重读那一章，不许硬编。**

## 阶段 6：成果输出

脚本在 skill 目录 `scripts/export_outputs.py`，用法见 `--help`。

### 6.1 先写主笔记（必做）

单个 UTF-8 Markdown，路径见「落盘约定」，严格按 `assets/note-template.md`：

- YAML frontmatter（title / aliases / tags / author / year / source / created）
- Obsidian callout：`> [!abstract]` `> [!quote]` `> [!warning]`
- 必含节：一句话、论证地图、知识体系、逐章精读（摘要级，链接到附录）、可抽出框架、公开评价（含批评）、批判性阅读、费曼解释、我的思考、人物速查、并列阅读、金句、复习题、用 Obsidian 打开、版权声明
- 笔记第 11 节「用 Obsidian 打开」必须写**库内绝对路径**和两种打开方法
- 版权声明：这是导读不是原书替代，引用回原书核对，不贴全文

### 6.2 逐章附录（长书必做）

`《书名》_逐章精读.md`：每章 `### 第N章 章名` + 五要素卡片 + 锚点。主笔记用 wikilink 链过去。

### 6.3 按需导出

```bash
python scripts/export_outputs.py docx   "<主笔记.md>" "<输出.docx>"   # 需 pandoc 或 python-docx
python scripts/export_outputs.py canvas "<主笔记.md>" "<输出.canvas>"  # Obsidian 原生思维导图
python scripts/export_outputs.py anki   "<复习题.md>" "<输出.tsv>"     # Anki 可导入
```

- Word：优先 pandoc，退而 python-docx，都没有就明确告诉用户装哪个，不要静默失败。
- Canvas：把标题层级转成节点，导入 Obsidian 即成思维导图。
- 复习题：由 agent 在笔记里先写好 Q/A（阶段 5 检验题 + 各章自测），脚本只做格式转换。
- 不强制全导出；用户没要的格式在结尾列一句「如需 docx / 思维导图 / Anki  cards 可继续生成」。

## 阶段 7：完成标准

- [ ] 笔记文件在约定路径存在，UTF-8
- [ ] `progress.md` 所有章都有状态，无静默跳过；略读有原因
- [ ] 关键观点带锚点，抽查 3 条能回到原文；PDF 有页码
- [ ] 章节关系图 + 3–5 论证弧，不是目录复述
- [ ] 批判性阅读含假设、局限、至少一条批评
- [ ] 费曼卡 3–5 张，每张有大白话 + 类比 + 检验题
- [ ] 公开评价至少含一个批评声音，数字带来源和日期
- [ ] 「我的思考」不是摘要复述
- [ ] 用户能按绝对路径在 Obsidian 打开

## 超长篇专节：并行分片逐章精读法（>100 万字）

1. 写 `read_range.py <起章> <止章> [片号 片长]` 到提取目录，按 12000 字符切片打印（单次输出别超 2 万字符）。
2. 若当前 agent 支持子任务/并行 worker，每人派 50–60 章，任务说明写明：绝对路径、读取命令、切片读法、**必须读完全部不许抽样**、落盘路径与格式（每章 `### 第N章 章名` + 五要素 + 锚点）、「只写原文写到的，不确定标（待考）」、每 20 章先落盘一次防上下文中断。不支持并行就自己按批次顺序读，不要跳过。
3. 若撞到 API `429 频率限制`，降低并发或换轻量模型；没有轻量模型选项就顺序处理。
4. 收齐后把逐章梗概合成**分幕连贯叙述**（各 5–7 千字）；有并行能力可分组同时合成，主笔记用这套叙述，逐章附录保留索引。
5. 拼装用 Python 脚本（head + acts + tail），不要在对话里重打几万字正文。
6. 电子版可能不全（如 z-library 残本）：联网核对官方目录章数，缺章逐条标可信度——【已核实≥2源】【仅一处来源】【说法冲突】【未能找到】，笔记里写明覆盖边界。

## 反模式

- 凭记忆/营销页写摘要，而全文就在磁盘上
- 反复跑同一条坏掉的提取命令
- 20 节目录复述，没有论证
- 把整本书倒进对话或笔记
- 章节跳过不记台账、引用不标锚点、页码靠猜
- 费曼卡写不出大白话还硬编
- 把版权全文提交到 git
- 让用户粘贴本来可以自己提取的章节
