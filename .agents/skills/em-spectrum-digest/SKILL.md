---
name: em-spectrum-digest
description: Run the daily Rate-Constrained Multi-UAV Adaptive Bit Allocation & Cooperative Jammer Localization / SINR Estimation paper digest workflow end-to-end (fetch unseen candidates with --profile em-spectrum, web-search 1-3 day frontier news, verify dedup, fulltext deep-read 3 papers in plain Chinese, archive markdown under profiles/em-spectrum/digests, send via Gmail CLI with unattended draft fallback, record state, and commit/push to main).
---

# Daily EM-Spectrum Paper Digest Skill (v2.4 — Cloud & Local Ready)

执行面向 **《通信受限下多无人平台自适应比特分配与协同干扰源定位 / SINR 估计》** 的每日精读定时任务（每天早上 **07:30 `Asia/Shanghai`**）。

> **核心研究问题画像（选篇与“启发”写作的唯一准绳）**：
> 两台或多台无人机/接收机同时监听通信信号与干扰信号。每台机从本地观测能估计什么、又必须从队友那里传什么，才能在**机间通信比特预算严格受限**的前提下，既少传数据又算准**各机 SINR** 以及 **干扰源的方位角与距离**？进一步，在有限总比特预算下如何对多参数（方位角、功率等）做**联合最优比特分配**，并在**复杂动态/非平稳环境**（原有静态分配失效时）实现**在线自适应比特分配**？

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
3. 运行多源并发抓取（OpenAlex + Crossref + arXiv + HackerNews + GitHub + HuggingFace；**启动时自动只读同步 Gmail 发件箱历史并合并进 `profiles/em-spectrum/state/seen_papers.json`**，即使前一天 `git push` 失败也绝不重复推荐已发论文与新闻）：
   ```bash
   uv run python -m src.paper_digest --profile em-spectrum fetch --output profiles/em-spectrum/cache/candidates.json
   ```
4. 读取 `profiles/em-spectrum/cache/candidates.json`。
5. **全网实时前沿检索（不限于论文）**：使用内置网页搜索工具做 2 次简短检索，抓取近 **1~3 天**真实发生的重磅进展（排除纯融资八卦）：
   - 1 次查 **无人平台协同感知与抗干扰/定位前沿**（无人机集群受限通信协同、干扰源测向定位与抗干扰、任务导向压缩/量化通信、开源 SDR 测向工具与数据集更新）
   - 1 次查 **AI 与大模型现状**（多模态/时序/科学 AI、主流大模型发布与科研 Agent 开源生态新动态）
6. （可选增强）若当前会话已挂载 **Undermind MCP** 且 Tier 1 候选偏少，可顺带调用补搜 1 次；否则直接继续。

---

## Step 2：3 篇高相关好论文精准筛选（紧扣三大核心支柱，尽量 0 篇【方法迁移】）

**固定为 3 篇全文精读（无速览）**，互相不重复且从未发过，**紧密贴合研究问题画像的论文永远绝对优先**：

- **第 1 篇（近 1 年顶刊/顶会，`role: "core_top_venue"`）**：从 `buckets.core_top_venue` 挑选最契合主攻方向的 `tier1` 顶刊/顶会论文（如 IEEE TSP / TSIPN / SPL / TAES / JSTSP / TIT / JSAC / TWC / TCOM / TCCN / TMC / IoT-J / TVT / Information Fusion / ICASSP / SPAWC / FUSION / INFOCOM / DySPAN / GLOBECOM / ICC；若 `core_top_venue_window_relaxed` 为 `true` 简短注明放宽至近 2 年）。
- **第 2~3 篇（近期好论文，`role: "core_recent"`）**：从 `buckets.core_recent` 挑选 **2 篇**近期（优先近 30~90 天，若 `core_recent_window_relaxed` 为 `true` 则已自动放宽至近 180 天）、与研究问题**高度相关且质量过硬**（有清晰的数学建模/最优分配/估计推导、CRLB 或误差硬指标、实测或仿真验证）的 `tier1` 论文，严拒水文。

### 相关性三大支柱与严控【方法迁移】铁律（必须严格执行！）
1. **Priority 1（最高优先，`tier1` 核心直击）**：直接面向 **通信/速率/带宽受限下的分布式参数估计、量化协同定位与多参数比特分配**，包括：
   - 量化/比特受限下的多接收机/多无人机/传感器网络**联合参数比特分配**（如为 AOA/DOA 方位角、RSS/接收功率、TDOA 分配量化比特）
   - 基于 **CRLB / Fisher 信息矩阵（FIM）/ 速率-失真（Rate-Distortion）/ MSE** 的任务导向量化（Task-Oriented Quantization）与**动态/非平稳环境下的在线自适应比特分配**
   - 通信受限下的**协同干扰源/辐射源定位（方位角 + 距离）**与 **SINR / 干扰功率估计**
2. **Priority 2（次优先，`tier1` 强相关域内）**：
   - 多接收机 / 多无人机协同**干扰源或辐射源定位（AOA + RSS / TDOA 混合定位、仅测角/测功率协同定位）**、局部观测可观测性分析与信息互补融合；
   - 复杂动态干扰环境下的**分布式 SINR / 干扰功率估计**、抗干扰状态跟踪与受限回传分布式滤波（如事件触发量化、自适应量化卡尔曼/贝叶斯融合）。
3. **定向网页补搜闸门（选 Tier 2 之前必须先执行！）**：
   - 若 `candidates.json` 某桶中真正合格的未读 `tier1` 论文不足（顶会桶合格 `tier1` < 1 篇，或近期桶合格 `tier1` < 2 篇），**绝不要凑数选 ISAC 波束赋形或直接选 Tier 2 `【方法迁移】`**！
   - 必须先用内置网页搜索做 1~2 次定向补搜（例如 `("bit allocation" OR "adaptive quantization" OR "quantized localization" OR "rate-constrained") ("distributed estimation" OR "jammer localization" OR "emitter localization" OR "AOA" OR "RSS" OR "SINR" OR "Cramer-Rao" OR "Fisher information") 2024..2026`），优先补齐未读 `tier1` 论文并纳入 `today_selected.json` 走去重校验。
4. **Tier 2（`【方法迁移】`，仅限真正耗尽时的最后兜底）**：
   - **目标每日 0 篇 `【方法迁移】`**。只要还有合格的未读 `tier1` 论文（含放宽时间窗与定向补搜结果），**一律禁止选 Tier 2**。
   - 仅当所有 `tier1` 渠道均已耗尽、**实在凑不够 3 篇**时，才允许选 **至多 1 篇** 顶刊/顶会通用“受限通信分布式状态估计 / 速率失真量化融合”论文补位；标题前必须加 `【方法迁移】`，并在卡片中注明“当日未读 Tier 1 候选已耗尽，故以方法迁移补位”及如何具体迁移到方位角/功率多参数自适应比特分配。
5. **坚决排除（即使被脚本标成 `tier1` 也要人工踢除！）**：
   - ❌ **纯 ISAC 发射端波形设计 / 混合波束赋形 / RIS 智能反射面 / 纯无人机航迹功耗优化**（无量化比特分配、无受限通信分布式参数估计核心的一律踢除！）
   - ❌ **纯单节点 AMC 调制分类 / SEI 射频指纹识别 / 纯物理层加密防窃听（Eavesdropper / Wiretap）/ 纯大范围频谱地图图像补全**
   - ❌ **大模型权重压缩量化（LLM / Neural Network Weight Quantization）**——注意不要和无线测量比特量化混淆！
   - ❌ **纯射频硬件/天线/微波电路、纯信道编码、纯 Survey/Review 综述**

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

## Step 4：按“大白话 + 讲透直觉”模板撰写报告与归档

1. 写入 `profiles/em-spectrum/digests/<today>.md`（带 YAML frontmatter），纯正文（不含 frontmatter）写入 `profiles/em-spectrum/cache/email_body.md`。
2. **大白话可读性 5 条铁律（极其重要，写完逐条自检！）**：
   - **① 严禁“压缩包文言文”，篇幅放宽至 320~420 字/篇**：宁可多花两句把逻辑讲顺，也不要为了凑短把句子压成一串听不懂的专业名词；整封邮件仍保持在 3~4 分钟轻松读完，禁止大段文字墙。
   - **② 必须给一个“生活化直觉比喻”**：每篇都要用一句普通人 3 秒就能脑补出画面的例子讲透核心巧思（例如“自己已经大概知道是 7 点左右，队友只需报‘25 分’省掉报小时的比特”；“先派质检员把被高楼挡歪的假信号挑出去”）。
   - **③ 禁用陌生英文缩写与论文私造黑话**：像 `RWLS-SDP`、`GOSPA`、`MLMS`、`PMBM`、`DeepMTL`、`SWaP`、`MANET`、`RAG`、`预填充` 这类小众算法名、指标缩写和工程黑话**一律不要直接甩给读者**，全部翻译成直白中文（如“传统定位方法”、“综合定位误差”、“多目标跟踪算法”、“超轻低功耗模块”）。仅保留课题核心通用词（如 `UAV`、测向角 `AOA`、接收功率 `RSS`、`TDOA`、`SINR`、理论精度上限 `CRLB`），且首次出现顺手配中文。
   - **④ 禁止裸甩数学符号和渐近公式**：绝不要写 `Ω(1/(nk²))`、`O(ln(nk²)/(nk²))`、`1/√n`、`k 阶斜率约 -2` 这类读着卡壳的公式！必须翻译成直观人话（如“本地多测一会儿、队友多传 1 比特，两边省误差的效果不是简单相加，而是相乘放大——队友每多传 1 比特，精度就能再翻一番”）。
   - **⑤ “核心做法”按动作顺序讲人话**：每条讲清“谁先干什么 → 传给谁什么 → 怎么算出结果”，不要堆叠名词；**不要使用 Markdown 管道表格**（`| a | b |`）；末尾简报同样遵守“禁黑话、说人话”，每条 1~2 句。

> **写法自检对照（反面 vs 正面）**：
> - ❌ **难懂反面**：“本地已有 n 个观测样本（误差约 1/√n），队友按本地不确定度周期循环取模编码，只回传段序号对 k 取模后的余数，本地用经验分布挑最近同余子区间中点，极小极大均方误差压缩至 Ω(1/(nk²))。”
> - ✅ **好懂正面**：“打个比方：你自己看表已经大概知道是 7 点左右，就不用队友把‘几点几分’全念一遍——队友只报‘25 分’（省掉报小时的比特），你结合自己心里的‘7 点’，立刻就能拼出精准的 7:25。论文把这招搬到两台机器合作估参数上：本地先靠自己测出大致范围，队友只传精细零头，既大幅省下通信比特，又让两边精度相乘着往上翻倍。”

3. 严格套用以下模板：

```markdown
---
date: <today>
profile: em-spectrum
tags: [paper-digest, em-spectrum, bit-allocation, quantized-localization, sinr-estimation]
deep_read:
  - "<顶刊/顶会篇标题>"
  - "<近期篇 1 标题>"
  - "<近期篇 2 标题>"
---

# 每日论文精读与前沿简报（<today>）

> 3 篇全文精读（1 篇近 1 年顶刊/顶会 + 2 篇近期高相关好论文）+ 无人平台协同定位与 AI 前沿（约 3~4 分钟轻松读完）

---

## 一、近 1 年顶刊 / 顶会精读（1 篇）

### 1. <论文标题（如属 Tier 2 加前缀【方法迁移】）>
- **元信息**：<顶刊/顶会与年份> · <机构> · [论文](<url>) · <代码/数据集链接或“暂未开源”>
- **一句话看懂**：<≤32 字大白话，零陌生缩写，说清解决什么事>
- **痛点与直觉比喻**：<2~3 句大白话：先说原来为什么算不准/费比特，再用一个生活化小比喻或具体例子点透作者的新思路>
- **具体怎么做的**：
  - <第 1 步（动作句，≤45 字）：讲清每台机本地干什么、或传给队友什么信息>
  - <第 2 步（动作句，≤45 字）：讲清怎么分配比特 / 过滤坏数据 / 合并算出最终结果>
- **效果与对你的启发**：**效果** <1 句直白数据：误差从多少降到多少、省了多少通信量或提速多少，不甩陌生指标缩写>；**启发** <1 句短板 + 直接点明能怎么借到你的“机间少传比特、方位角/功率自适应分配、干扰源定位或 SINR 估计”里>。

---

## 二、近期高相关论文精读（2 篇）

### 2. <论文标题>
（同上 320~420 字大白话精读卡片）

### 3. <论文标题>
（同上 320~420 字大白话精读卡片）

---

## 三、无人平台协同定位 & AI 前沿简报

**无人平台协同与抗干扰/定位前沿**
- **[<动态标题 1>](<url>)**：<1~2 句大白话说清出了什么新东西、为什么重要（禁堆英文黑话）>
- **[<动态标题 2>](<url>)**：<1~2 句大白话说清出了什么新东西、为什么重要（禁堆英文黑话）>

**AI 与大模型现状**
- **[<动态标题 1>](<url>)**：<1~2 句大白话说清模型/多模态/科研 AI 有什么新变化（禁堆英文黑话）>
- **[<动态标题 2>](<url>)**：<1~2 句大白话说清模型/多模态/科研 AI 有什么新变化（禁堆英文黑话）>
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
