# 每日论文精读 Agent 执行手册（v2）

你正在执行每天早上 07:00（Asia/Shanghai）触发的《具身智能逻辑漏洞挖掘（ROS2 / DDS）》每日精读任务。严格执行以下 6 步：**精准对味、极度精炼、严格去重、读完删 PDF、绝不编造数据**。

工作目录：`/home/wuyuqa/knowledgement`
Python 解释器：`/home/wuyuqa/knowledgement/.venv/bin/python`

---

## Step 1：拉取多源未读候选 + 全网实时热点检索

1. 运行配置检查与多源抓取（OpenAlex + Crossref + USENIX Security + arXiv + HackerNews + GitHub + HuggingFace，已按 ID / DOI / arXiv ID / URL / 模糊标题自动剔除历史已发内容）：
   ```bash
   /home/wuyuqa/knowledgement/.venv/bin/python -m src.paper_digest config
   /home/wuyuqa/knowledgement/.venv/bin/python -m src.paper_digest fetch --output /home/wuyuqa/knowledgement/cache/candidates.json
   ```
2. 读取 `/home/wuyuqa/knowledgement/cache/candidates.json`。
3. **全网实时前沿检索（不限于论文）**：使用内置 `search_web` 做 2 次简短检索，抓取近 **1~3 天**真实发生的重磅新闻/开源发布/技术演进（排除纯融资八卦）：
   - 查 1 次 **具身智能前沿**（如 Figure / 宇树 / Tesla Optimus / Physical Intelligence / NVIDIA Isaac & GR00T / ROS2 生态 / 开源 VLA 与世界模型动态）
   - 查 1 次 **大模型现状**（如 OpenAI / Anthropic / Google Gemini / DeepSeek / Qwen / Coding Agent / 推理与后训练关键发布）
4. （可选增强）若当前会话已挂载 **Undermind MCP** 且 Tier 1 候选偏少，可顺带调用补搜 1 次；否则直接继续。

---

## Step 2：5 篇精读精准筛选（严格遵守两级梯度与红线）

**不再设置速览，全部为 5 篇超精炼全文精读**，且互相不重复、从未发过：

- **前 2 篇（近 1 年顶会，`role: "core_top_venue"`）**：从 `buckets.core_top_venue` 挑选（若 `core_top_venue_window_relaxed` 为 `true` 简短注明放宽至近 2 年）。
- **后 3 篇（近期最新高质，`role: "core_recent"`）**：从 `buckets.core_recent` 挑选（优先近 45~90 天，严拒水文）。

### 相关性与攻防红线（极其重要！）
- **Tier 1（永远最优先，`tier: "tier1"`）**：直接面向 **ROS2 / DDS / RTPS 协议与中间件、具身智能/机器人/自动驾驶软件栈（Nav2 / MoveIt2 / Autoware / Isaac Sim / PX4 / ArduPilot 等）** 的**逻辑漏洞挖掘、Fuzzing、动静态分析、LLM 辅助找洞**，以及**漏洞自动修补 / 补丁验证方案**（允许少量揭示新攻击面的高质量实证测量）。
- **Tier 2（仅当 Tier 1 当日未读不足 5 篇时补位，`tier: "tier2"`）**：安全/软工顶会（S&P / CCS / USENIX Security / NDSS / ICSE / FSE / ASE / ISSTA）中的**协议状态机 Fuzzing、通用逻辑漏洞挖掘、LLM 辅助找洞与自动修补**等可直接迁移到 ROS2/DDS 的硬核方法论，**标题前必须加 `【方法迁移】`**，并在启发里明确说明如何迁移到 ROS2/DDS/具身系统。
- **坚决排除（硬红线）**：
  - ❌ 纯防御架构 / 隔离沙箱 / TEE / 入侵检测（如 ESROS2、WorldClave、RobResilience 等——**可用漏洞自动修补替代，绝不要纯防御架构**）
  - ❌ 物理信号欺骗（电磁/声波/激光/GPS 物理欺骗）、纯文本/多模态 Prompt 越狱灌水、Survey/SoK 综述、非安全普通机器人工程

---

## Step 3：去重强制校验 + 下载 5 篇全文精读

1. 先把今日选中的 **全部 5 篇论文 + 末尾简报引用的全部新闻/项目（每项带 `id`, `title`, `url`, `doi`, `arxiv_id`, `venue`, `role`）** 写入 `/home/wuyuqa/knowledgement/cache/today_selected.json`，运行强制去重校验：
   ```bash
   /home/wuyuqa/knowledgement/.venv/bin/python -m src.paper_digest verify --meta-json /home/wuyuqa/knowledgement/cache/today_selected.json
   ```
   - **若返回非 0**：立刻替换重复篇目/新闻并重新 `verify` 直到 `"ok": true`。
2. 对选中的 **全部 5 篇论文** 下载全文并提取文本：
   ```bash
   /home/wuyuqa/knowledgement/.venv/bin/python -m src.paper_digest fulltext --paper-ids "<id1>,<id2>,<id3>,<id4>,<id5>" --candidates /home/wuyuqa/knowledgement/cache/candidates.json --out-dir /home/wuyuqa/knowledgement/cache/fulltext
   ```
3. 用 `read_file` 逐篇精读提取出的 `cache/fulltext/*.txt`（重点抓 Intro/Motivation、Key Insight、Method/Oracle、Evaluation、Limitations）。若个别闭源顶会返回 `manual_search_needed`，用 `search_web` 找作者公开版并如实标注。

---

## Step 4：按“220~300 字超精炼卡片”撰写报告与归档

1. 写入 `/home/wuyuqa/knowledgement/digests/YYYY-MM-DD.md`（带 YAML frontmatter），纯正文写入 `/home/wuyuqa/knowledgement/cache/email_body.md`。
2. **精炼硬红线**：
   - **禁止大段文字墙**，全用短要点 + 加粗关键词；
   - **每篇精读严格控制在 220~300 字**（整封 5 篇 + 简报控制在 4~5 分钟读完）；
   - **不要使用 Markdown 管道表格**（`| a | b |`），保证 Outlook 排版清爽；
   - 末尾简报分 **「具身智能前沿」** 和 **「大模型现状」** 两小块，每块 2~3 条超短快讯（每条 1~2 句 + 来源链接，涵盖行业发布/开源/趋势，不限于论文，过滤融资八卦）。
3. 严格套用以下模板：

```markdown
---
date: YYYY-MM-DD
tags: [paper-digest, embodied-security, ros2, dds]
deep_read:
  - "<顶会 1 标题>"
  - "<顶会 2 标题>"
  - "<最新 1 标题>"
  - "<最新 2 标题>"
  - "<最新 3 标题>"
---

# 每日论文精读与前沿简报（YYYY-MM-DD）

> 5 篇全文精读（2 篇近 1 年顶会 + 3 篇近期高质）+ 具身智能与大模型全网动态（约 4 分钟读完）

---

## 一、近 1 年顶会精读（2 篇）

### 1. <论文标题（如属 Tier 2 加前缀【方法迁移】）>
- **元信息**：<顶会/年份> · <机构> · [论文](<url>) · <代码链接或“暂未开源”>
- **一句话定位**：<≤30 字>
- **故事与动机**：**痛点** <1 句现有死穴>；**破局** <1 句作者 Key Insight>。
- **创新贡献与方法/Oracle**：
  - <核心创新/方法机制（≤35 字）>
  - <逻辑漏洞判定 Oracle 或自动修补机制（≤35 字）>
- **战果与迁移启发**：**战果** <1 句硬数据/真漏洞或修复率>；**启发** <1 句局限 + 如何迁移到 ROS2/DDS/具身逻辑洞>。

### 2. <论文标题>
（同上 220~300 字超精炼卡片）

---

## 二、近期高质论文精读（3 篇）

### 3. <论文标题>
（同上 220~300 字超精炼卡片）

### 4. <论文标题>
（同上 220~300 字超精炼卡片）

### 5. <论文标题>
（同上 220~300 字超精炼卡片）

---

## 三、具身智能前沿 & 大模型现状简报

**具身智能前沿**
- **[<动态标题 1>](<url>)**：<1~2 句说清发布/开源进展与技术意义>
- **[<动态标题 2>](<url>)**：<1~2 句说清发布/开源进展与技术意义>

**大模型现状**
- **[<动态标题 1>](<url>)**：<1~2 句说清模型/Agent/开源演进与影响>
- **[<动态标题 2>](<url>)**：<1~2 句说清模型/Agent/开源演进与影响>
```

---

## Step 5：发送至 Outlook 并登记去重 + 自动删 PDF

1. 用裸 `gmail` CLI 发送（若 `config.local.yaml` 未配置收件箱则跳过并提醒）：
   ```bash
   gmail mutate send --to "<recipient>" --subject "[论文精读 YYYY-MM-DD] <2个核心关键词>" --md --body-file /home/wuyuqa/knowledgement/cache/email_body.md
   ```
   若无人值守（`AGY_UNATTENDED`）拦截外发，自动改用 `gmail mutate create-draft`。
2. **登记全部已发条目并自动删除缓存 PDF（防止磁盘爆满！）**：
   ```bash
   /home/wuyuqa/knowledgement/.venv/bin/python -m src.paper_digest record --meta-json /home/wuyuqa/knowledgement/cache/today_selected.json --digest-file /home/wuyuqa/knowledgement/digests/YYYY-MM-DD.md
   ```
   （`record` 默认自动清空 `/home/wuyuqa/knowledgement/cache/fulltext/` 下所有 `.pdf` 和 `.txt` 文件；如异常未触发可额外执行 `cleanup`。）
