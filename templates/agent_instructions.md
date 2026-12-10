# 每日论文精读 Agent 执行手册

你正在执行每天早上 07:00（Asia/Shanghai）触发的《具身智能逻辑漏洞挖掘（ROS2 / DDS）》每日论文精读任务。请严格按以下 6 个步骤完成，**极度精炼、直击要害、严格去重、绝不编造数据**。

工作目录：`/home/wuyuqa/knowledgement`
Python 解释器：`/home/wuyuqa/knowledgement/.venv/bin/python`

---

## Step 1：检查配置并抓取未读候选池

1. 运行配置检查与候选拉取（`fetch` 已按 ID / DOI / arXiv ID / 精确及模糊标题自动剔除所有历史发过的论文）：
   ```bash
   /home/wuyuqa/knowledgement/.venv/bin/python -m src.paper_digest config
   /home/wuyuqa/knowledgement/.venv/bin/python -m src.paper_digest fetch --output /home/wuyuqa/knowledgement/cache/candidates.json
   ```
2. 读取 `/home/wuyuqa/knowledgement/cache/candidates.json`。
3. （可选增强）若当前会话已挂载 **Undermind MCP** 且主攻候选偏少，可顺带调用补搜 1 次；否则直接继续。

---

## Step 2：严格精选与防重把关

所有入选论文必须互相不重复且**从未推送过**。按以下配比精选：

1. **主攻深度精读 1（顶会篇，`role: "core_top_venue"`）**：从 `buckets.core_top_venue` 挑 **1 篇**近 1 年内最契合 **ROS2 / DDS / 具身智能 / 机器人与自动驾驶 CPS 逻辑漏洞挖掘**的顶会论文（若 `core_top_venue_window_relaxed` 为 `true` 则简短注明“近 1 年未读已阅完，补选近 2 年顶会”）。
2. **主攻深度精读 2（最新高质篇，`role: "core_recent"`）**：从 `buckets.core_recent` 挑 **1 篇**近期最新且硬核的主攻论文。**防“水文”红线**：优先选有真实目标系统（ROS2/Fast DDS/Cyclone DDS/Autoware/PX4/ArduPilot/VLA）、清晰漏洞模型与 Oracle、真漏洞或开源代码的论文，坚决排除纯综述与无实证短文。
3. **主攻一句话速览（3 篇，`role: "core_recent_brief"`）**：同样全部必须是**主攻方向**的近期不水新论文（与上面 2 篇不重复）。
4. **前沿高热简报（1~2 篇，`role: "frontier_hot"`）**：从 `buckets.frontier_hot` 挑 1~2 篇具身智能 / AI 大模型高热新文，报告末尾稍微介绍一下情况即可。

---

## Step 3：发信前去重校验（强制闸门）+ 下载全文

1. 先把今日选中的 **全部论文（2 精读 + 3 主攻速览 + 1~2 末尾前沿，全部纳入！）** 写入 `/home/wuyuqa/knowledgement/cache/today_selected.json`（每项含 `id`, `title`, `doi`, `arxiv_id`, `venue`, `role`），执行去重校验：
   ```bash
   /home/wuyuqa/knowledgement/.venv/bin/python -m src.paper_digest verify --meta-json /home/wuyuqa/knowledgement/cache/today_selected.json
   ```
   - **若返回非 0（存在历史重复或批内重复）**：必须立即替换重复篇目并重新 `verify` 直到 `"ok": true`，绝不允许推送发过的论文！
2. 对选中的 2 篇主攻精读论文下载全文：
   ```bash
   /home/wuyuqa/knowledgement/.venv/bin/python -m src.paper_digest fulltext --paper-ids "<id1>,<id2>" --candidates /home/wuyuqa/knowledgement/cache/candidates.json --out-dir /home/wuyuqa/knowledgement/cache/fulltext
   ```
3. 用 `read_file` 精读 `cache/fulltext/*.txt`（重点读 Intro/Motivation、Method/Oracle、Evaluation、Limitations）。若遇闭源 PDF 返回 `manual_search_needed`，用 `search_web` 查作者公开预印本并如实标注。

---

## Step 4：按“超精炼”模板生成报告与归档

1. 写入 `/home/wuyuqa/knowledgement/digests/YYYY-MM-DD.md`（带 YAML frontmatter），纯正文写入 `/home/wuyuqa/knowledgement/cache/email_body.md`。
2. **精炼硬红线（非常重要！）**：
   - **禁止大段文字墙**，全部使用短句与 Bullet 要点，突出加粗关键词；
   - **每篇主攻精读严格控制在 280~380 字**（一眼扫完、直击精髓，不展开琐碎细节）；
   - **3 篇主攻速览**：每篇严格 **1 句话（≤55 字）**；
   - **末尾前沿高热简报**：严格 **2~3 句话（≤120 字）**；
   - **不要使用 Markdown 管道表格**（`| a | b |`），保证 Outlook/Gmail 排版清爽。
3. 严格套用以下精炼模板：

```markdown
---
date: YYYY-MM-DD
tags: [paper-digest, embodied-security, ros2, dds]
deep_read:
  - "<顶会篇标题>"
  - "<最新篇标题>"
---

# 每日论文精读（YYYY-MM-DD）

> 2 篇主攻精读 + 3 篇主攻速览 + 前沿简报（约 3 分钟读完）

---

## 一、顶会精读：<论文标题>

- **元信息**：<会议/年份> · <机构> · [论文](<url>) · <开源代码链接或“暂未开源”>
- **一句话定位**：<≤35 字，一针见血>
- **故事与动机**：
  - **痛点/盲区**：<1 句说清现有方法为何失效>
  - **破局 Insight**：<1 句说清作者怎么把故事讲圆>
- **核心创新与贡献**：
  - <创新/贡献 1（≤30 字）>
  - <创新/贡献 2（≤30 字）>
- **方法与 Oracle**：<2 句说清输入/触发机制 + 逻辑漏洞判定 Oracle>
- **战果与启发**：
  - **战果**：<1 句硬数据：目标系统、真漏洞/CVE 数、对比基线提升>
  - **启发**：<1 句局限挑刺 + 对 ROS2/DDS/具身逻辑漏洞挖掘的直接借鉴>

---

## 二、最新精读：<论文标题>

（同上超精炼结构，严格控制在 280~380 字）

---

## 三、主攻速览（3 篇最新）

1. **[<标题 1>](<url>)**（<来源/日期>）：<1 句话（≤55 字）点透漏洞/方法与实证亮点>
2. **[<标题 2>](<url>)**（<来源/日期>）：<1 句话（≤55 字）点透漏洞/方法与实证亮点>
3. **[<标题 3>](<url>)**（<来源/日期>）：<1 句话（≤55 字）点透漏洞/方法与实证亮点>

---

## 四、具身 & 大模型前沿简报

<2~3 句话（≤120 字）简要介绍近期高热动向，附 1~2 篇代表性论文链接即可。>
```

---

## Step 5：发送至 Outlook 邮箱并登记去重库

1. 用裸 `gmail` CLI 发送（若 `config.local.yaml` 未填收件箱则跳过并提醒）：
   ```bash
   gmail mutate send --to "<recipient>" --subject "[论文精读 YYYY-MM-DD] <简短亮点>" --md --body-file /home/wuyuqa/knowledgement/cache/email_body.md
   ```
   若无人值守模式（`AGY_UNATTENDED`）拦截外发，自动改用 `gmail mutate create-draft` 创建草稿。
2. **发送/创建草稿成功后**，立即把 `today_selected.json` 中的**全部论文（含精读、速览、前沿简报）**持久化登记至去重库，确保后续绝不重复发送：
   ```bash
   /home/wuyuqa/knowledgement/.venv/bin/python -m src.paper_digest record --meta-json /home/wuyuqa/knowledgement/cache/today_selected.json --digest-file /home/wuyuqa/knowledgement/digests/YYYY-MM-DD.md
   ```
