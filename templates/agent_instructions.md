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
2. 运行配置检查与多源抓取（OpenAlex + Crossref + USENIX Security + arXiv + HackerNews + GitHub + HuggingFace；**自动只读同步 Gmail 发件箱历史并合并进 `state/seen_papers.json`**，即使前一天 `git push` 失败也绝不重复）：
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

## Step 2：3 篇高相关好论文精准筛选（双硬门槛 + 纵向深挖主攻 + 跨桶借位保纯度）

**固定为 3 篇全文精读（无速览）**，互相不重复且从未发过，**必须紧扣「FUZZ / 模糊测试 + 具身智能（ROS2 / DDS 中间件）软件逻辑漏洞挖掘」**：

- **第 1 篇（近 1~3 年顶会，`role: "core_top_venue"`）**：从 `buckets.core_top_venue` 挑选最契合主攻双硬门槛的 `tier1` 顶会主会论文（脚本已按 **1 年 → 2 年 → 3 年** 纵向深挖主攻；若 `core_top_venue_window_days > 365`，在卡片元信息里简短注明如“放宽至近 2 年”或“放宽至近 3 年”）。
- **第 2~3 篇（近期主攻论文，`role: "core_recent"`）**：从 `buckets.core_recent` 挑选 **2 篇**近期主攻双硬门槛 `tier1` 论文（脚本已按 **90 天 → 180 天 → 365 天** 纵向深挖主攻，优先其中较新的、有真实系统目标与实证/真漏洞或开源代码的论文）。

### 双硬门槛与纵向优先铁律（必须严格执行！）
1. **主攻双硬门槛（Axis 1 ∧ Axis 2，缺一不可！）**：
   - **Axis 1（目标系统）**：**ROS2 / ROS 2 / DDS / RTPS / SROS2 / Fast DDS / Cyclone DDS / Zenoh** 及具身/机器人/自动驾驶/飞控软件栈（**Nav2 / MoveIt2 / Autoware / Apollo / Isaac Sim / Gazebo / PX4 / ArduPilot / MAVLink** 等）。
   - **Axis 2（核心方法，Fuzzing 永远最优先！）**：**Fuzzing / 模糊测试**（Stateful / Protocol / Directed / Semantic / Coverage-guided / LLM-driven Fuzzing / 行为 Oracle），以及**软件级逻辑漏洞挖掘**（动静态分析、LLM 找洞、软件缺陷检测与自动修补/补丁验证）。
2. **先纵向拉长时间窗、再跨桶借位，绝不横向扩圈凑数**：
   - 宁可挑近 2~3 年顶会或近 180~365 天里真正做 **ROS2 / DDS / 机器人 Fuzzing & 逻辑漏洞挖掘** 的好文，也**绝不**为了追“近 30 天”而去选不做 Fuzzing 的偏题论文！
   - **跨桶借位保纯度**：如果某天顶会桶合格未读主攻不足 1 篇，但近期桶有 ≥3 篇高质主攻（或反之），**优先跨桶借位全选 3 篇主攻**，不强行塞入不相关的顶会论文。
3. **定向网页补搜闸门（选任何 Tier 2 之前必须先执行！）**：
   - 若放宽时间窗后两个桶合计合格未读主攻仍 < 3 篇，必须先用内置网页搜索做 1~2 次定向补搜（例如 `("ROS 2" OR "ROS2" OR "Fast DDS" OR "Cyclone DDS" OR "RTPS" OR "Autoware" OR "Nav2" OR "PX4" OR "ArduPilot" OR "robotic") ("fuzzing" OR "fuzzer" OR "logic bug" OR "logic flaw" OR "vulnerability discovery" OR "program repair") 2024..2026`），优先补齐真正的未读主攻论文并纳入 `today_selected.json` 走去重校验。
4. **最后兜底（Tier 2 `【方法迁移】`，仅限强 Fuzzing 协议/逻辑漏洞，至多 1 篇）**：
   - **目标每日 0 篇 `【方法迁移】`**。只有当三级时间窗 + 跨桶借位 + 定向网页补搜全部耗尽、实在凑不够 3 篇时，才允许选 **至多 1 篇** **强 Fuzzing 相关性**的顶会方法迁移论文（协议状态机 Fuzzing、通用逻辑漏洞 Fuzzing、LLM 驱动 Fuzzing 或自动漏洞修补）；标题前必须加 `【方法迁移】`，并注明“当日主攻未读候选已耗尽，故以强 Fuzzing 方法迁移补位”以及具体怎么搬到 ROS2/DDS/具身场景。
5. **坚决排除（即使被脚本标成 `tier1` 也必须人工踢除！）**：
   - ❌ **VLA 视觉/物理环境对抗攻击、提示词注入、立体视觉/深度估计对抗、后门投毒**（如 `EnvTrap`、物理摆件陷阱、视觉对抗补丁——这些不是 Fuzzing 也不是中间件/软件逻辑洞！）
   - ❌ **控制理论安全滤波器（CBF）对抗与纯底层车载总线形式化验证/取证**（如 `CAN XL` 纯模型检测、`Not an Accident` 控制滤波器攻击、UAV 事后取证）
   - ❌ **非安全纯工程/纯算法论文**（纯实时调度优化、纯 VLA 性能提升、纯硬件机械维修、纯 ROS1→ROS2 迁移评估）
   - ❌ **纯防御架构 / 隔离沙箱 / TEE / 入侵检测 / 物理信号欺骗（声波/电磁/激光/镜面/GPS）/ 纯文本越狱水文 / Survey 综述**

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

## Step 4：按“大白话 + 核心方法形象拆解”模板撰写报告与归档

1. 写入 `digests/<today>.md`（带 YAML frontmatter），纯正文写入 `cache/email_body.md`。
2. **可读性与“核心方法讲透”5 条铁律（极其重要，写完逐条自检！）**：
   - **① 放宽篇幅至 350~480 字/篇，把字数重点花在「核心方法与创新」**：不要再把核心做法硬压成 35 字的“黑话电报”；多用两三句把**怎么输入/变异 → 怎么引导往深处测 → 怎么判定真出逻辑漏洞（Oracle）或怎么修补**讲形象、讲连贯（整封邮件仍约 3~4 分钟轻松读完，禁止大段文字墙）。
   - **② 必须用生活化比喻 / 具体动作画面讲机制**：像师兄早上站在白板前给你讲论文一样——先用 1 句大白话+小例子说清痛点，再在核心方法里用具体画面把抽象算法落地（如“存成游戏存档树”“玩冷热寻宝游戏”“盯紧仪表盘和实际轨迹对不对得上”）。
   - **③ 拒绝陌生缩写堆砌，遇到专业词随手点透**：像 `CEM`、`UCB`、`MTL`、`CPG`、`SDG`、`F2P/P2P`、`nuXmv`、`LLVM 符号表` 这类缩写或技术词，**绝不要不解释直接甩**——要么直接换成直白中文，要么括号里用 6~12 字人话点透它在干嘛。仅 ROS2/DDS/Fuzz 常用词（如 `ROS2`、`DDS`、`RTPS`、`Nav2`、`MoveIt2`、`Autoware`、`PX4`、`Oracle`）可直接用，并在首次出现时确保上下文一目了然。
   - **④ 讲清“为什么旧方法不行、新方法到底改了哪一环”**：不要只列名词（如“构建 XX 图 + YY 调度”），每条必须写成 **“小标题：具体干什么 + 形象解释/例子 + 解决什么卡点”** 的完整动作句。
   - **⑤ 排版与简报同样清爽说人话**：**不要使用 Markdown 管道表格**（`| a | b |`）；末尾简报分 **「具身智能前沿」** 和 **「大模型现状」** 两小块，各 2~3 条超短快讯（每条 1~2 句人话 + 来源链接，过滤融资八卦，避免英文缩写堆砌）。

> **「核心方法与创新」写法自检对照（反面 vs 正面）**：
> - ❌ **难懂反面**：“按 Epoch 交替执行‘前缀树扩展—AFL++ 联合变异 State ID 与载荷—最小化剪枝’，保护前置握手序列不被破坏。”
> - ✅ **好懂正面**：“**把合法握手存成‘游戏存档树’（防改坏开头）**：测有状态协议最头疼一乱改就把开头握手改废，永远进不去深层代码。作者在收发包点插一行钩子，把走通的历史交互存成前缀树并给每个状态编‘存档号’；Fuzz 时让引擎同时决定‘从哪个存档点继续打’和‘改哪段消息内容’，既保住前面握手不炸，又能专攻深层逻辑，每跑完一轮还自动删掉重复存档提速。”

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

> 3 篇全文精读（1 篇近 1~3 年顶会 + 2 篇近期主攻高相关论文）+ 具身智能与大模型动态（约 3~4 分钟轻松读完）

---

## 一、近 1 年顶会精读（1 篇）

### 1. <论文标题（如属 Tier 2 加前缀【方法迁移】）>
- **元信息**：<顶会/年份（如放宽时间窗简注“放宽至近2年/3年”）> · <机构> · [论文](<url>) · <代码链接或“暂未开源”>
- **一句话看懂**：<≤32 字大白话，零陌生缩写，说清解决什么事>
- **故事与动机**：<2~3 句直白讲清：现有做法哪里卡壳（举一个 10~20 字具体小例子，如“风吹偏了程序却以为到了”）+ 作者怎么换思路破局>
- **核心做法与创新（形象拆解）**：
  - **<第 1 步小标题（如“怎么造/改输入”或“怎么建状态模型”）>**：<55~80 字大白话 + 形象比喻/具体动作，讲清输入长啥样、怎么一步步逼近漏洞或生成补丁>
  - **<第 2 步小标题（如“怎么引导往深处测”或“怎么抓隐蔽逻辑洞/Oracle”）>**：<55~80 字大白话 + 形象比喻/具体动作，讲清反馈怎么引导搜索、或者程序没崩溃时靠什么自动判“真出逻辑错/真修好了”>
  - （可选第 3 条，如论文确有独立关键创新再补 1 条 45~70 字，否则保持 2 条精炼清晰）
- **战果与启发**：**战果** <1 句直白硬数据：测了啥真实系统、挖出/修了多少洞或提速多少，不甩陌生指标缩写>；**启发** <1 句局限 + 具体能怎么用到你的 ROS2 / DDS 中间件或具身智能逻辑漏洞 Fuzzing>。

---

## 二、近期高相关论文精读（2 篇）

### 2. <论文标题>
（同上 350~480 字大白话形象精读卡片）

### 3. <论文标题>
（同上 350~480 字大白话形象精读卡片）

---

## 三、具身智能前沿 & 大模型现状简报

**具身智能前沿**
- **[<动态标题 1>](<url>)**：<1~2 句大白话说清出了什么新东西、为什么重要（禁堆英文黑话）>
- **[<动态标题 2>](<url>)**：<1~2 句大白话说清出了什么新东西、为什么重要（禁堆英文黑话）>

**大模型现状**
- **[<动态标题 1>](<url>)**：<1~2 句大白话说清模型/Agent/开源有什么新变化（禁堆英文黑话）>
- **[<动态标题 2>](<url>)**：<1~2 句大白话说清模型/Agent/开源有什么新变化（禁堆英文黑话）>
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
