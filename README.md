# Daily Embodied Security Paper Digest

面向 **《具身智能逻辑漏洞挖掘（ROS2 / DDS 漏洞挖掘）》** 的极简每日论文精读与定时推送系统。

## 设计理念

采用 **“极简确定性管道 + 薄 Agent 层”**：
- **确定性管道**（`src/sources.py` + `src/paper_digest.py`）：免费免 API Key 并发抓取 OpenAlex、Crossref、USENIX Security 官方技术会议页、arXiv、HuggingFace Daily Papers，4 层严格去重并下载全文 PDF / ar5iv。
- **智能精读层**（Antigravity 原生定时任务 + `templates/agent_instructions.md`）：每天早上 **07:00（Asia/Shanghai）** 自动唤醒 Agent，防“水文”筛选、全文精读并输出精炼报告（突出**故事、动机、创新点与贡献、Oracle 与实证**），归档至 `digests/YYYY-MM-DD.md` 并经官方 Gmail 插件发至 Outlook。

## 每日报告结构

1. **主攻方向深度精读（2 篇）**：1 篇近 1 年顶会 + 1 篇近期最新高质论文（精炼呈现故事/动机/创新点/贡献/方法与 Oracle/战果与启发）
2. **主攻方向一句话速览（3 篇）**：同样聚焦主攻方向的近期不水新论文
3. **前沿高热简报（末尾）**：简短介绍近期具身智能 / AI 大模型高热动向

## 快速配置

1. 复制本地配置并填入你的 Outlook 收件邮箱（该文件已被 `.gitignore` 忽略）：
   ```bash
   cp config.local.yaml.example config.local.yaml
   ```
2. 调整关键词或顶会清单：直接编辑 `config.yaml`。
3. 常用命令：
   ```bash
   uv run pytest -v
   uv run python -m src.paper_digest config
   uv run python -m src.paper_digest fetch --output cache/candidates.json
   ```

## 可选增强：接入 Undermind Remote MCP

Undermind 官方提供 Remote MCP Server（`https://mcp.undermind.ai/mcp`，Streamable HTTP + OAuth 2.0 登录）。若你在 Antigravity 中配置并登录了 Undermind MCP，定时 Agent 可在候选检索阶段顺带用它补搜引文链；未配置或登录过期时会自动使用免费底座，不影响每日 07:00 推送。
