# Daily AI & Embodied Security Paper Reading Workflow

面向 **《具身智能逻辑漏洞挖掘FUZZ（ROS2 / DDS）》与漏洞自动修补** 的极简每日精读与前沿动态定时推送系统（v2.2，支持 **Antigravity 云端 Automations** 与本地双模式）。

## 设计理念

采用 **“极简确定性管道 + 薄 Agent 层”**：
- **确定性管道**（`src/sources.py` + `src/paper_digest.py`）：免费免 API Key 并发抓取 **OpenAlex、Crossref、USENIX Security 官方技术会议页、arXiv、HackerNews、GitHub 热门开源、HuggingFace Daily Papers**；执行 **Tier 1/2 相关性分级、硬排除纯防御架构、5 层严格去重（ID/DOI/arXiv/URL/模糊标题）、时区感知日期解析（`Asia/Shanghai`）**，并在精读完成后**自动删除临时 PDF** 防止磁盘爆满。
- **智能精读层**（Antigravity 云端 Automations + `.agents/skills/daily-paper-digest/SKILL.md`）：每天早上 **07:00（`Asia/Shanghai`）** 自动唤醒云端 Agent，结合网页搜索补全近 1~3 天全网具身智能与大模型动态，对 **3 篇论文**全文精读并输出超精炼卡片，归档至 `digests/YYYY-MM-DD.md`、经官方 Gmail 插件发至 Outlook（无人值守受限时自动回退草稿），并自动 `git commit && git push` 回 `main` 持久化去重记录。

## 每日报告结构（约 3 分钟轻松读完）

1. **近 1 年顶会精读（1 篇）**：220~300 字通俗精炼卡片（一句话看懂 → 故事与动机 → 核心做法与创新/Oracle → 战果与 ROS2/DDS 迁移启发）。
2. **近期高相关论文精读（2 篇）**：优先近 30~60 天高度相关好论文（Tier 1 优先 ROS2/DDS/具身逻辑漏洞挖掘与自动修补，不足时以 Tier 2 标 `【方法迁移】` 补位，坚决排除纯防御架构与水文）。
3. **具身智能前沿 & 大模型现状简报**：不限于论文，覆盖全网近 1~3 天重磅发布、开源项目与技术趋势（各 2~3 条大白话快讯，过滤融资八卦，同样做去重）。

## Antigravity 云端定时任务（Automations）配置（支持多 Profile）

仓库已内置云端自动化所需的全部配置，并在 `main` 分支支持多研究方向并行（共用管道、状态与归档完全隔离）：
- `.agents/environment.json`：每次云端定时任务启动新环境时自动执行 `uv sync --frozen` 安装依赖。
- **默认方向（`default`）**：`《具身智能逻辑漏洞挖掘FUZZ（ROS2 / DDS）》`
  - 技能：`.agents/skills/daily-paper-digest/SKILL.md`
  - 归档与状态：`digests/`、`state/seen_papers.json`
  - 私密配置优先级：`DIGEST_RECIPIENT` 环境变量 → `config.local.yaml` → `/home/antigravity/upload/config.local.yaml`
  - **Schedule**：`CRON_TZ=Asia/Shanghai 0 7 * * *`（每天 07:00 北京时间）
  - **Prompt**：
    ```text
    请使用仓库自带的 daily-paper-digest 技能（.agents/skills/daily-paper-digest/SKILL.md）完成今日《具身智能逻辑漏洞挖掘FUZZ（ROS2 / DDS）》每日论文精读与前沿简报全流程：拉取最新 main、检索与筛选 3 篇未读高相关论文并全文精读、生成归档至 digests/YYYY-MM-DD.md、经 gmail CLI 发至配置的 Outlook 收件箱（若 AGY_UNATTENDED 拦截则自动创建草稿）、登记 state/seen_papers.json 并清理缓存 PDF，最后 commit 并 push 回 main 分支。
    ```
- **第二方向（`--profile em-spectrum`）**：`《通信受限下多无人平台自适应比特分配与协同干扰源定位 / SINR 估计》`
  - 技能：`.agents/skills/em-spectrum-digest/SKILL.md`
  - 配置、归档与状态：`profiles/em-spectrum/config.yaml`、`profiles/em-spectrum/digests/`、`profiles/em-spectrum/state/seen_papers.json`
  - 私密配置优先级（与默认方向完全隔离）：`DIGEST_EM_SPECTRUM_RECIPIENT` 环境变量 → `profiles/em-spectrum/config.local.yaml` → `/home/antigravity/upload/config.em-spectrum.local.yaml`
  - **Schedule**：`CRON_TZ=Asia/Shanghai 30 7 * * *`（每天 07:30 北京时间）
  - **Prompt**：
    ```text
    请使用仓库自带的 em-spectrum-digest 技能（.agents/skills/em-spectrum-digest/SKILL.md）完成今日《通信受限下多无人平台自适应比特分配与协同干扰源定位 / SINR 估计》每日论文精读与前沿简报全流程：拉取最新 main，调用 --profile em-spectrum config/fetch 并结合网页搜索筛选 3 篇未读高相关论文全文精读（紧扣受限通信多参数自适应比特分配、协同干扰源方位/距离定位与 SINR 估计，剔除纯 ISAC 波束赋形/RIS，尽量 0 篇方法迁移），归档至 profiles/em-spectrum/digests/<today>.md，经 gmail CLI 发送至配置收件箱（若 AGY_UNATTENDED 拦截外发则自动创建草稿），登记 profiles/em-spectrum/state/seen_papers.json 并清理缓存 PDF，最后 commit 并 push 回 main 分支。
    ```

## 本地快速配置与常用命令

1. 复制本地配置并填入你的收件邮箱（`config*.local.yaml` 已被 `.gitignore` 忽略）：
   ```bash
   cp config.local.yaml.example config.local.yaml
   ```
2. 调整关键词、排除词或顶刊/顶会清单：编辑 `config.yaml` 或 `profiles/em-spectrum/config.yaml`。
3. 常用命令：
   ```bash
   uv sync --frozen
   uv run pytest -v
   uv run python -m src.paper_digest config
   uv run python -m src.paper_digest --profile em-spectrum config
   uv run python -m src.paper_digest fetch --output cache/candidates.json
   uv run python -m src.paper_digest --profile em-spectrum fetch
   uv run python -m src.paper_digest cleanup
   ```

## 可选增强：接入 Undermind Remote MCP

Undermind 官方提供 Remote MCP Server（`https://mcp.undermind.ai/mcp`，Streamable HTTP + OAuth 2.0 登录）。若在 Antigravity 中配置并登录了 Undermind MCP，定时 Agent 可在筛选阶段顺带调用补搜引文链；未配置或登录过期时自动走免费底座，不影响每日 07:00 推送。
