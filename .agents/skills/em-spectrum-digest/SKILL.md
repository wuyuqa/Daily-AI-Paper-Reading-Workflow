---
name: em-spectrum-digest
description: Run the daily Unmanned-Platform Electromagnetic Spectrum Situational Awareness & Fusion paper digest workflow end-to-end (fetch unseen candidates with --profile em-spectrum, web-search 1-3 day frontier news, verify dedup, fulltext deep-read 3 papers in plain Chinese, archive markdown under profiles/em-spectrum/digests, send via Gmail CLI with unattended draft fallback, record state, and commit/push to main).
---

# Daily EM-Spectrum Paper Digest Skill (v2.3 — Cloud & Local Ready)

执行面向 **《基于无人平台的多电磁频谱空间的态势感知与融合》** 的每日精读定时任务（每天早上 **07:30 `Asia/Shanghai`**）。

所有命令均在仓库根目录（包含 `pyproject.toml`）下通过 `uv run python -m src.paper_digest --profile em-spectrum ...` 运行，**严禁硬编码个人本地路径**。

严格遵守：**主攻方向绝对优先（尽量 0 篇方法迁移）、通俗易懂又精炼、严格去重、读完删 PDF、绝不编造数据、执行完毕推送回 `main` 持久化去重状态**。

---

## Step 1：同步最新状态 + 读取配置 + 拉取多源未读候选

1. 先拉取远端最新 `main`（确保拿到最新去重记录 `profiles/em-spectrum/state/seen_papers.json`）：
   ```bash
   git pull --rebase origin main || true
   ```
2. 运行配置检查并记下返回的 `today`（已按 `Asia/Shanghai` 解析好的 `YYYY-MM-DD`，**后续文件名、YAML frontmatter、邮件标题一律使用此 `today`**）和 `email.recipient`：
   ```bash
   uv run python -m src.paper_digest --profile em-spectrum config
   ```
   - 幂等性检查：若 `profiles/em-spectrum/digests/<today>.md` 已存在且非明确要求重跑，先检查是否已有今日归档再决定是否跳过或补发。
3. 运行多源并发抓取（OpenAlex + Crossref + arXiv + HackerNews + GitHub + HuggingFace，自动剔除历史已发论文与新闻）：
   ```bash
   uv run python -m src.paper_digest --profile em-spectrum fetch --output profiles/em-spectrum/cache/candidates.json
   ```
4. 读取 `profiles/em-spectrum/cache/candidates.json`。
5. **全网实时前沿检索（不限于论文）**：使用内置网页搜索工具做 2 次简短检索，抓取近 **1~3 天**真实发生的重磅进展（排除纯融资八卦）：
   - 1 次查 **无人平台与电磁/通感前沿**（无人机集群协同、低空空域监测与反无人机感知、6G/ISAC 通感一体化、动态频谱共享、开源 SDR / GNU Radio / RF 数据集与工具更新）
   - 1 次查 **AI 与大模型现状**（多模态/时序/科学 AI、主流大模型发布与科研 Agent 开源生态新动态）
6. （可选增强）若当前会话已挂载 **Undermind MCP** 且 Tier 1 候选偏少，可顺带调用补搜 1 次；否则直接继续。

---

## Step 2：3 篇高相关好论文精准筛选（主攻方向绝对优先，尽量 0 篇【方法迁移】）

**固定为 3 篇全文精读（无速览）**，互相不重复且从未发过，**高度相关（无人平台 + 电磁频谱态势感知与多源融合）永远绝对优先**：

- **第 1 篇（近 1 年顶刊/顶会，`role: "core_top_venue"`）**：从 `buckets.core_top_venue` 挑选最契合主攻方向的 `tier1` 顶刊/顶会论文（如 JSAC / TWC / TCOM / TCCN / TMC / IoT-J / TVT / TSP / TAES / JSTSP / TSIPN / TGRS / Information Fusion / T-RO / INFOCOM / DySPAN / MobiCom / ICASSP / FUSION / ICRA / IROS；若 `core_top_venue_window_relaxed` 为 `true` 简短注明放宽至近 2 年）。
- **第 2~3 篇（近期好论文，`role: "core_recent"`）**：从 `buckets.core_recent` 挑选 **2 篇**近期（优先近 30~90 天，若 `core_recent_window_relaxed` 为 `true` 则已自动放宽至近 180 天）、与主攻方向**高度相关且质量过硬**（有清晰建模/算法、实测或仿真硬指标、真实数据或开源代码）的 `tier1` 论文，严拒水文。

### 相关性分级与严控【方法迁移】铁律（必须严格执行！）
1. **Priority 1（最高优先，`tier1` 核心直击）**：直接面向 **多无人平台（UAV/无人机集群/USV/UGV）协同频谱感知、三维/时空频电磁频谱地图构建（REM / Spectrum Cartography）、辐射源定位与跟踪、宽带信号识别（AMC/SEI）与异常/干扰/欺骗检测、多域（时-频-空）多源电磁态势融合、以及无人平台通感一体化（ISAC）** 的高质论文。
2. **Priority 2（次优先，`tier1` 强相关域内）**：虽未显式部署在多无人机，但直接解决**电磁频谱地图重建、多节点协作频谱感知/融合、复杂电磁环境辐射源识别与抗干扰态势理解**的核心算法论文（可顺滑落到无人平台集群场景）。
3. **定向网页补搜闸门（选 Tier 2 之前必须先执行！）**：
   - 若 `candidates.json` 某桶中真正合格的未读 `tier1` 论文不足（顶会桶合格 `tier1` < 1 篇，或近期桶合格 `tier1` < 2 篇），**绝不要直接去选 Tier 2 `【方法迁移】`**！
   - 必须先用内置网页搜索做 1~2 次定向补搜（例如 `"UAV" OR "drone" ("radio environment map" OR "spectrum cartography" OR "cooperative spectrum sensing" OR "emitter localization" OR "electromagnetic situational awareness" OR "ISAC" fusion) 2025 2026`），优先补齐未读 `tier1` 论文并纳入 `today_selected.json` 走去重校验。
4. **Tier 2（`【方法迁移】`，仅限真正耗尽时的最后兜底）**：
   - **目标每日 0 篇 `【方法迁移】`**。只要还有合格的未读 `tier1` 论文（含放宽时间窗与定向补搜结果），**一律禁止选 Tier 2**。
   - 仅当所有 `tier1` 渠道均已耗尽、**实在凑不够 3 篇**时，才允许选 **至多 1 篇** 顶刊/顶会通用多源融合/时空图补全/异常检测论文补位；标题前必须加 `【方法迁移】`，并在卡片中注明“当日未读 Tier 1 候选已耗尽，故以方法迁移补位”及具体如何迁移到无人平台电磁频谱态势感知与融合。
5. **坚决排除（即使被脚本标成 `tier1` 也要人工踢除）**：
   - ❌ **纯射频硬件/天线/微波电路器件设计**（如贴片天线、超表面加工、功放/LNA/CMOS 电路、波导）
   - ❌ **纯底层信道编码 / 无感知融合的传统 MIMO 波束赋形与纯传输速率优化**
   - ❌ **纯光学/红外图像分割、医学/农林遥感、纯机械/飞控电池优化、Survey/Review/Tutorial 综述**

---

## Step 3：去重强制校验 + 下载 3 篇全文精读

1. 把今日选中的 **全部 3 篇论文 + 末尾简报引用的全部新闻/项目（每项带 `id`, `title`, `url`, `doi`, `arxiv_id`, `venue`, `role`）** 写入 `profiles/em-spectrum/cache/today_selected.json`，运行强制去重校验：
   ```bash
   uv run python -m src.paper_digest --profile em-spectrum verify --meta-json profiles/em-spectrum/cache/today_selected.json
   ```
   - **若返回非 0**：立刻替换重复篇目/新闻并重新 `verify` 直到 `"ok": true`。
2. 对选中的 **3 篇论文** 下载全文并提取文本：
   ```bash
   uv run python -m src.paper_digest --profile em-spectrum fulltext --paper-ids "<id1>,<id2>,<id3>" --candidates profiles/em-spectrum/cache/candidates.json --out-dir profiles/em-spectrum/cache/fulltext
   ```
3. 精读提取出的 `profiles/em-spectrum/cache/fulltext/*.txt`。如遇闭源 IEEE 期刊返回 `manual_search_needed`，用网页搜索查 arXiv 预印本或作者公开版 PDF 并如实标注。

---

## Step 4：按“精炼 + 通俗易懂”模板撰写报告与归档

1. 写入 `profiles/em-spectrum/digests/<today>.md`（带 YAML frontmatter），纯正文（不含 frontmatter）写入 `profiles/em-spectrum/cache/email_body.md`。
2. **精炼 & 易懂硬标准（非常重要！）**：
   - **说人话，少堆生僻黑话**：像同门师兄/师姐早上给你口头讲论文一样——先用 1 句大白话说清“这篇解决什么具体麻烦”（最好带个 10 字小例子，比如“多架无人机测的频谱有遮挡盲区怎么拼成一张完整地图”）；专业词（如 REM、TDOA、ISAC、张量补全、图融合）顺手用一句人话点透它在干嘛；
   - **每篇严格控制在 220~300 字**，全部短要点、禁止大段文字墙，整封邮件 **3 分钟内轻松读完**；
   - **不要使用 Markdown 管道表格**（`| a | b |`），保证 QQ 邮箱 / Outlook / Gmail 排版清爽；
   - 末尾简报分 **「无人平台与电磁/通感前沿」** 和 **「AI 与大模型现状」** 两小块，各 2~3 条超短快讯（每条 1~2 句人话 + 来源链接，过滤融资八卦）。
3. 严格套用以下模板：

```markdown
---
date: <today>
profile: em-spectrum
tags: [paper-digest, em-spectrum, uav, situational-awareness, fusion]
deep_read:
  - "<顶刊/顶会篇标题>"
  - "<近期篇 1 标题>"
  - "<近期篇 2 标题>"
---

# 每日论文精读与前沿简报（<today>）

> 3 篇全文精读（1 篇近 1 年顶刊/顶会 + 2 篇近期高相关好论文）+ 无人平台电磁/通感与 AI 前沿（约 3 分钟读完）

---

## 一、近 1 年顶刊 / 顶会精读（1 篇）

### 1. <论文标题（如属 Tier 2 加前缀【方法迁移】）>
- **元信息**：<顶刊/顶会与年份> · <机构> · [论文](<url>) · <代码/数据集链接或“暂未开源”>
- **一句话看懂**：<≤30 字大白话，说清解决什么事>
- **故事与动机**：<2 句直白讲清：现有做法哪里卡壳（可举一句小例子）+ 作者怎么换思路破局>
- **核心做法与创新**：
  - <创新/方法 1：用通俗语言说清怎么感知、建模或融合（≤35 字）>
  - <创新/方法 2：说清关键算法/协同机制或核心亮点（≤35 字）>
- **战果与启发**：**战果** <1 句硬数据：在什么场景/数据集测的、精度/误差/定位或抗干扰提升了多少>；**启发** <1 句局限 + 能怎么用到无人平台多电磁频谱态势感知与融合>。

---

## 二、近期高相关论文精读（2 篇）

### 2. <论文标题>
（同上 220~300 字通俗精炼卡片）

### 3. <论文标题>
（同上 220~300 字通俗精炼卡片）

---

## 三、无人平台电磁/通感 & AI 前沿简报

**无人平台与电磁/通感前沿**
- **[<动态标题 1>](<url>)**：<1~2 句大白话说清出了什么新东西、为什么重要>
- **[<动态标题 2>](<url>)**：<1~2 句大白话说清出了什么新东西、为什么重要>

**AI 与大模型现状**
- **[<动态标题 1>](<url>)**：<1~2 句大白话说清模型/多模态/科研 AI 有什么新变化>
- **[<动态标题 2>](<url>)**：<1~2 句大白话说清模型/多模态/科研 AI 有什么新变化>
```

---

## Step 5：经 Gmail 插件发至收件箱（无人值守自动落草稿）+ 登记去重并删 PDF

1. 使用 Step 1 读取到的 `email.recipient` 和 `email.subject_prefix`（默认 `[电磁频谱精读]`）。若 `recipient` 为空则跳过发信并在汇报中提醒。
2. 优先尝试直接发送（务必带 `--md`）：
   ```bash
   gmail mutate send --to "<recipient>" --subject "<subject_prefix> <today> <2个核心关键词>" --md --body-file profiles/em-spectrum/cache/email_body.md
   ```
   **无人值守兜底**：若命令行因 `AGY_UNATTENDED` 拦截外发返回错误，立即自动改用 `create-draft` 创建草稿：
   ```bash
   gmail mutate create-draft --to "<recipient>" --subject "<subject_prefix> <today> <2个核心关键词>" --md --body-file profiles/em-spectrum/cache/email_body.md
   ```
3. **登记全部已发论文与新闻并自动删除缓存 PDF（防止磁盘爆满）**：
   ```bash
   uv run python -m src.paper_digest --profile em-spectrum record --meta-json profiles/em-spectrum/cache/today_selected.json --digest-file profiles/em-spectrum/digests/<today>.md
   ```

---

## Step 6：云端状态持久化（提交并推送回 `main`）

云端定时任务每次都在全新环境启动，**必须**把今日新增日报和去重状态写回 GitHub `main` 分支（切勿提交 `cache/` 或任何 `config*.local.yaml`）：

```bash
git add profiles/em-spectrum/digests/<today>.md profiles/em-spectrum/state/seen_papers.json
git commit -m "chore(digest): archive <today> em-spectrum daily paper digest"
git pull --rebase origin main
git push origin main
```

最后在对话中简洁汇报：今日 3 篇精读标题、前沿简报条数、邮件状态（已直发 / 已存 Gmail 草稿）、以及 `git push` 归档结果。
