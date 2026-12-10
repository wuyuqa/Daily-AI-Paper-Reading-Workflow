# Daily AI & Embodied Security Paper Reading Workflow

面向 **《具身智能逻辑漏洞挖掘（ROS2 / DDS）》与漏洞自动修补** 的极简每日精读与前沿动态定时推送系统（v2）。

## 设计理念

采用 **“极简确定性管道 + 薄 Agent 层”**：
- **确定性管道**（`src/sources.py` + `src/paper_digest.py`）：免费免 API Key 并发抓取 **OpenAlex、Crossref、USENIX Security 官方技术会议页、arXiv、HackerNews、GitHub 热门开源、HuggingFace Daily Papers**；执行 **Tier 1/2 相关性分级、硬排除纯防御架构、5 层严格去重（ID/DOI/arXiv/URL/模糊标题）**，并在精读完成后**自动删除临时 PDF** 防止磁盘爆满。
- **智能精读层**（Antigravity 原生定时任务 + `templates/agent_instructions.md`）：每天早上 **07:00（Asia/Shanghai）** 自动唤醒 Agent，结合 `search_web` 补全近 1~3 天全网具身智能与大模型动态，对 5 篇论文全文精读并输出超精炼卡片，归档至 `digests/YYYY-MM-DD.md` 并经官方 Gmail 插件发至 Outlook。

## 每日报告结构（约 4 分钟读完）

1. **近 1 年顶会精读（2 篇）**：每篇 220~300 字超精炼卡片（元信息与定位 → 故事与动机 → 创新贡献与方法/Oracle → 战果与 ROS2/DDS 迁移启发）。
2. **近期高质论文精读（3 篇）**：同上精炼卡片；均优先 **Tier 1（ROS2/DDS/具身逻辑漏洞挖掘与修补）**，不足时以 **Tier 2（顶会状态机/逻辑漏洞挖掘与修补，标 `【方法迁移】`）** 补位，坚决排除纯防御架构与水文。
3. **具身智能前沿 & 大模型现状简报**：不限于论文，覆盖全网近 1~3 天重磅发布、开源项目与技术趋势（各 2~3 条快讯，过滤融资八卦，同样做去重）。

## 快速配置

1. 复制本地配置并填入你的 Outlook 收件邮箱（`config.local.yaml` 已被 `.gitignore` 忽略）：
   ```bash
   cp config.local.yaml.example config.local.yaml
   ```
2. 调整关键词、排除词或顶会清单：编辑 `config.yaml`。
3. 常用命令：
   ```bash
   uv run pytest -v
   uv run python -m src.paper_digest config
   uv run python -m src.paper_digest fetch --output cache/candidates.json
   uv run python -m src.paper_digest cleanup
   ```

## 可选增强：接入 Undermind Remote MCP

Undermind 官方提供 Remote MCP Server（`https://mcp.undermind.ai/mcp`，Streamable HTTP + OAuth 2.0 登录）。若在 Antigravity 中配置并登录了 Undermind MCP，定时 Agent 可在筛选阶段顺带调用补搜引文链；未配置或登录过期时自动走免费底座，不影响每日 07:00 推送。
