# 每日论文精读 Agent 执行手册（v2.2 — 云端 / 本地通用版）

你正在执行每天早上 07:00（`Asia/Shanghai`）触发的《具身智能逻辑漏洞挖掘FUZZ（ROS2 / DDS）》每日精读任务。严格执行以下 6 步：**高度相关优先、通俗易懂又精炼、严格去重、读完删 PDF、绝不编造数据、执行完毕推送回 `main` 持久化去重状态**。

- 工作目录：当前仓库根目录（含 `pyproject.toml` 与 `config.yaml`，不要硬编码个人绝对路径）
- 运行方式：统一使用 `uv run python -m src.paper_digest ...`
- 配套仓库技能：`.agents/skills/daily-paper-digest/SKILL.md`（与本手册保持同步）

---

## Step 1：同步最新状态 + 读取配置 + 拉取多源未读候选

1. 先拉取远端 `main`，确保拿到最新去重记录 `state/seen_papers.json`：
   ```bash
   git pull --rebase origin main || true
   ```
2. 运行配置检查与多源抓取（OpenAlex + Crossref + USENIX Security + arXiv + HackerNews + GitHub + HuggingFace，已自动剔除历史已发论文与新闻）：
   ```bash
   uv run python -m src.paper_digest config
   uv run python -m src.paper_digest fetch --output cache/candidates.json
   ```
   - 记下 `config` 输出里的 `today`（已按 `Asia/Shanghai` 解析的 `YYYY-MM-DD`，后续归档路径、标题与 frontmatter 均以此为准）和 `email.recipient`（自动按「环境变量 `DIGEST_RECIPIENT` > 仓库 `config.local.yaml` > 云端项目资源 `/home/antigravity/upload/config.local.yaml`」解析）。
3. 读取 `cache/candidates.json`。
4. **全网实时前沿检索（不限于论文）**：用内置网页搜索工具做 2 次简短检索，抓取近 **1~3 天**真实发生的重磅进展（排除纯融资八卦）：
   - 1 次查 **具身智能前沿**（头部机器人厂商/实验室发布、开源 VLA/世界模型/仿真器、ROS2 生态重要更新）
   - 1 次查 **大模型现状**（主流模型发布、Agent/Coding/推理能力与开源生态新动态）
5. （可选增强）若当前会话已挂载 **Undermind MCP** 且 Tier 1 候选偏少，可顺带调用补搜 1 次；否则直接继续。

---

## Step 2：3 篇高相关好论文精准筛选（主攻方向绝对优先，尽量 0 篇【方法迁移】）

**固定为 3 篇全文精读（无速览）**，互相不重复且从未发过，**高度相关（ROS2 / DDS / 具身 / 机器人漏洞挖掘与修补）永远绝对优先**：

- **第 1 篇（近 1 年顶会，`role: "core_top_venue"`）**：从 `buckets.core_top_venue` 挑选最契合主攻方向的 `tier1` 顶会主会论文（若 `core_top_venue_window_relaxed` 为 `true` 简短注明放宽至近 2 年）。
- **第 2~3 篇（近期好论文，`role: "core_recent"`）**：从 `buckets.core_recent` 挑选 **2 篇**近期（优先近 30~90 天，若 `core_recent_window_relaxed` 为 `true` 则已自动放宽至近 180 天）、与主攻方向**高度相关且质量过硬**（有真实系统目标、实证结果/真漏洞或开源代码）的 `tier1` 论文，严拒水文。

### 相关性分级与严控【方法迁移】铁律（必须严格执行！）
1. **Priority 1（最高优先，`tier1` 核心直击）**：直接面向 **ROS2 / ROS 2 / DDS / RTPS / SROS2 / Fast DDS / Cyclone DDS / Zenoh / Nav2 / MoveIt2 / Autoware / Isaac Sim / Gazebo / 具身智能（Embodied AI / VLA）** 的**逻辑漏洞挖掘、Fuzzing、动静态分析、行为 Oracle、安全/缺陷实证或漏洞自动修补**论文。只要存在合格未读篇目，必须首选！
2. **Priority 2（次优先，`tier1` 域内强相关）**：面向 **无人机/飞控（PX4 / ArduPilot / MAVLink）、自动驾驶（Apollo / CARLA / 无人车）、机械臂/机器人控制软件与 CPS** 的逻辑漏洞挖掘、状态机/语义 Fuzzing、规范/Oracle 生成与漏洞自动修补论文。
3. **定向网页补搜闸门（选 Tier 2 之前必须先执行！）**：
   - 若 `cache/candidates.json` 某桶中真正合格的未读 `tier1` 论文不足（例如顶会桶合格 `tier1` < 1 篇，或近期桶合格 `tier1` < 2 篇），**绝不要直接去选 Tier 2 `【方法迁移】`**！
   - 必须先用内置网页搜索做 1~2 次定向补搜（例如 `"ROS 2" OR "Fast DDS" OR "Cyclone DDS" OR Autoware OR Nav2 OR "embodied" OR PX4 ("vulnerability" OR "fuzzing" OR "logic bug" OR "logic flaw" OR "program repair") 2025 2026`），优先补齐未读的 `tier1` 论文并纳入 `today_selected.json` 走去重校验。
4. **Tier 2（`【方法迁移】`，仅限真正耗尽时的最后兜底）**：
   - **目标每日 0 篇 `【方法迁移】`**。只要还有合格的未读 `tier1` 论文（含放宽时间窗与定向补搜结果），**一律禁止选 Tier 2**。
   - 仅当所有 `tier1` 渠道均已耗尽、**实在凑不够 3 篇**时，才允许选 **至多 1 篇** 顶会/高质 Tier 2（协议状态机 Fuzzing、通用逻辑漏洞挖掘、自动漏洞修补）补位；标题前必须加 `【方法迁移】`，并在卡片中注明“当日未读 Tier 1 候选已耗尽，故以方法迁移补位”及如何直接落到 ROS2/DDS/具身场景。
5. **坚决排除（即使被脚本标成 `tier1` 也要人工踢除）**：
   - ❌ **非安全纯工程/纯算法论文**：如纯 ROS2 实时调度优化、纯 VLA 视觉/动作精度提升、纯硬件机械臂拆装维修、纯 ROS1→ROS2 代码迁移评估（无漏洞/缺陷挖掘或安全修补核心）
   - ❌ **纯防御架构 / 隔离沙箱 / TEE / 入侵检测**（可用漏洞自动修补/补丁验证替代，不要纯防御架构）
   - ❌ **物理信号欺骗（声波/电磁/激光/镜面/GPS）、纯文本越狱水文、Survey/SoK 综述**

---

## Step 3：去重强制校验 + 下载 3 篇全文精读

1. 把今日选中的 **全部 3 篇论文 + 末尾简报引用的全部新闻/项目（每项带 `id`, `title`, `url`, `doi`, `arxiv_id`, `venue`, `role`）** 写入 `cache/today_selected.json`，运行强制去重校验：
   ```bash
   uv run python -m src.paper_digest verify --meta-json cache/today_selected.json
   ```
   - **若返回非 0**：立刻替换重复篇目/新闻并重新 `verify` 直到 `"ok": true`。
2. 对选中的 **3 篇论文** 下载全文并提取文本：
   ```bash
   uv run python -m src.paper_digest fulltext --paper-ids "<id1>,<id2>,<id3>" --candidates cache/candidates.json --out-dir cache/fulltext
   ```
3. 读取并精读提取出的 `cache/fulltext/*.txt`。如遇闭源顶会返回 `manual_search_needed`，用网页搜索查作者公开版并如实标注。

---

## Step 4：按“精炼 + 通俗易懂”模板撰写报告与归档

1. 写入 `digests/<today>.md`（带 YAML frontmatter），纯正文写入 `cache/email_body.md`。
2. **精炼 & 易懂硬标准（非常重要！）**：
   - **说人话，少堆生僻黑话**：像师兄早上给你口头讲论文一样——先用 1 句大白话说清“这篇解决什么具体麻烦”（最好带个 10 字小例子，比如“风吹偏了程序却以为到了”）；专业词（如 Oracle、状态机、切片）顺手点透它实际在干嘛；
   - **每篇严格控制在 220~300 字**，全部短要点、禁止大段文字墙，整封邮件 **3 分钟内轻松读完**；
   - **不要使用 Markdown 管道表格**（`| a | b |`），保证 Outlook 与 Gmail 排版清爽；
   - 末尾简报分 **「具身智能前沿」** 和 **「大模型现状」** 两小块，各 2~3 条超短快讯（每条 1~2 句人话 + 来源链接，过滤融资八卦）。
3. 严格套用以下模板：

```markdown
---
date: <today>
tags: [paper-digest, embodied-security, ros2, dds]
deep_read:
  - "<顶会篇标题>"
  - "<近期篇 1 标题>"
  - "<近期篇 2 标题>"
---

# 每日论文精读与前沿简报（<today>）

> 3 篇全文精读（1 篇近 1 年顶会 + 2 篇近期高相关好论文）+ 具身智能与大模型动态（约 3 分钟读完）

---

## 一、近 1 年顶会精读（1 篇）

### 1. <论文标题（如属 Tier 2 加前缀【方法迁移】）>
- **元信息**：<顶会/年份> · <机构> · [论文](<url>) · <代码链接或“暂未开源”>
- **一句话看懂**：<≤30 字大白话，说清解决什么事>
- **故事与动机**：<2 句直白讲清：现有做法哪里卡壳（可举一句小例子）+ 作者怎么换思路破局>
- **核心做法与创新**：
  - <创新/方法 1：用通俗语言说清怎么找洞或怎么修补（≤35 字）>
  - <创新/方法 2：说清怎么自动判断“真出逻辑错”（Oracle）或核心贡献（≤35 字）>
- **战果与启发**：**战果** <1 句硬数据：测了啥系统、挖出/修了多少洞>；**启发** <1 句局限 + 能怎么用到 ROS2/DDS/具身逻辑洞>。

---

## 二、近期高相关论文精读（2 篇）

### 2. <论文标题>
（同上 220~300 字通俗精炼卡片）

### 3. <论文标题>
（同上 220~300 字通俗精炼卡片）

---

## 三、具身智能前沿 & 大模型现状简报

**具身智能前沿**
- **[<动态标题 1>](<url>)**：<1~2 句大白话说清出了什么新东西、为什么重要>
- **[<动态标题 2>](<url>)**：<1~2 句大白话说清出了什么新东西、为什么重要>

**大模型现状**
- **[<动态标题 1>](<url>)**：<1~2 句大白话说清模型/Agent/开源有什么新变化>
- **[<动态标题 2>](<url>)**：<1~2 句大白话说清模型/Agent/开源有什么新变化>
```

---

## Step 5：发送至 Outlook 并登记去重 + 自动删 PDF

1. 用裸 `gmail` CLI 发送（若未配置收件箱则跳过并提醒）：
   ```bash
   gmail mutate send --to "<recipient>" --subject "<subject_prefix> <today> <2个核心关键词>" --md --body-file cache/email_body.md
   ```
   若无人值守（`AGY_UNATTENDED`）拦截外发，自动改用 `gmail mutate create-draft`：
   ```bash
   gmail mutate create-draft --to "<recipient>" --subject "<subject_prefix> <today> <2个核心关键词>" --md --body-file cache/email_body.md
   ```
2. **登记全部已发论文与新闻并自动删除缓存 PDF（防止磁盘爆满）**：
   ```bash
   uv run python -m src.paper_digest record --meta-json cache/today_selected.json --digest-file digests/<today>.md
   ```

---

## Step 6：推送归档与去重状态回 `main`（云端持久化必需）

```bash
git add digests/<today>.md state/seen_papers.json
git commit -m "chore(digest): archive <today> daily paper digest"
git pull --rebase origin main
git push origin main
```
