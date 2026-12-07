# Second Brain · 长脑子

[English](README.md) · [竞品对比](#竞品对比) · [快速体验](#恢复一条决策) · [安装](#安装) · [v0.4.0 发布](https://github.com/stancsz/second-brain/releases/tag/v0.4.0)

换一个编程 Agent，接手的人可能照搬旧决策，却找不到后来改了什么、依据在哪里。
**Second Brain 让接手的 Agent 从你自己的 Markdown 文件里恢复修正后的决策和来源。**

本地核心使用 MIT 许可证，支持 Python 3.10+，无需账号或模型 API 密钥。Markdown 保存原始记录，SQLite 索引可以从这些文件重建。

## 竞品对比

### 本地性能实测

| 本地工具 | 检索 / 恢复正确数 | 单次检索 ↓ | 50 次修正 ↓ | 恢复到可用 ↓ |
| --- | ---: | ---: | ---: | ---: |
| **Second Brain** | 1,200/1,200 · 1,200/1,200 | **14.55 ms** | **3.72 s** | **0.70 s** |
| Basic Memory 1.0.0（混合检索） | 1,200/1,200 · 1,200/1,200 | 293.87 ms | 17.96 s | 60.42 s |
| Engram 3.7.2 | 1,200/1,200 · 1,200/1,200 | 20.31 ms | 9.80 s | 2.67 s |
| 纯 Markdown（文件对照组） | 1,200/1,200 · 1,200/1,200 | 8.73 ms | 0.017 s | 0.34 s |

实测使用 Second Brain 的早期发布候选版本，在 Windows 上串行跑了四轮，每轮使用 300 个留出的合成用例。表中为中位耗时，越低越好。相比 Engram，Second Brain **检索少用 28% 时间**、**50 次修正少用 62%**、**恢复到可用少用 74%**。修正和恢复四轮都领先两款同类工具，检索领先三轮。空闲条件复测完成了一轮。纯 Markdown 文件对照组耗时最短。

[首轮实测与恢复复查（英文）](docs/market-position.md#practical-benchmark) · [各轮成绩、空闲复测与复现方法（英文）](docs/market-position.md#serial-performance)

### 产品与费用对比

| 产品 | 适用场景 | 存储与费用 | 参与实测 |
| --- | --- | --- | --- |
| **Second Brain** | 换编程 Agent 后找回修正过的决策和来源 | 本地 Markdown，SQLite 索引可重建。MIT，核心免费，无需账号或模型密钥。 | 是 |
| Basic Memory | 建立 Agent 可查询的 Markdown 知识图谱 | 本地 Markdown，本地版免费，可选托管云服务。 | 是 |
| Engram | 通过 MCP、CLI 或终端界面保存和检索开发记录 | 本地 SQLite，支持 JSON 导出。本地版免费，可选云服务。 | 是 |
| Obsidian | 在桌面或手机上写笔记、建立双向链接 | 本地 Markdown，编辑器免费，可选付费同步和发布。 | 否 |
| Mem0 | 通过 SDK 给应用接入记忆 | 开源版可配置模型和存储，也提供托管方案。 | 否 |
| Letta | 运行能跨会话保持身份和记忆的 Agent | 提供本地后端，以及免费和付费的托管方案。 | 否 |
| Zep | 从时序知识图谱查询历史上下文 | 托管图谱，有免费额度和付费方案。 | 否 |
| Notion | 团队协作维护 Wiki、文档和数据库 | 云端工作区，有免费和付费方案。 | 否 |

[完整工作流、价格与来源（英文）](docs/market-position.md#which-tool-fits-which-job)

## 恢复一条决策

给 Agent 一个任务：“保存 Atlas 项目的存储决策和来源，修正这条决策，然后重建索引，把修正后的记录找回来。”

装好 Git 和 Python 3.10+ 后，克隆这个版本并运行示例。已经有仓库的话，运行最后一行即可。

```sh
git clone --branch v0.4.0 --depth 1 https://github.com/stancsz/second-brain.git
cd second-brain
python examples/recover_decision.py
```

示例使用两个临时配置。它先保存并修正决策，再仅把 Markdown Bundle 复制到第二个配置。新的 CLI 进程重建 SQLite，并核验修正后的正文、来源和原始记录 ID。

输出示例，ID 由本次运行生成：

```text
Atlas storage decision
Markdown is the source of truth. SQLite is the search index.
Source: https://example.com/decisions/atlas
Verified the same Concept ID after rebuilding SQLite: <generated ID>
```

[可运行示例](examples/recover_decision.py) · [Codex 到 Claude 的真实 MCP 交接记录（英文）](benchmarks/evidence/serial-performance/optimized-confirmation/live-mcp-handoff.json)

## 安装

- **Agent Skill 或 MCP**　[宿主安装指南（英文）](docs/HOST_SETUP.md) 提供 Claude Code、Codex、Gemini CLI、OpenCode 和 Cline 的安装位置、配置方式，以及如何在新会话中检查是否加载成功。
- **仅用 CLI**　在虚拟环境中进入发布版仓库，运行 `python -m pip install .`，也可以安装[发布页的 wheel](https://github.com/stancsz/second-brain/releases/tag/v0.4.0)。运行 `brain --help` 确认安装成功。[命令指南（英文）](docs/USAGE.md) 包含配置路径、备份、恢复和回滚准备。

Windows 安装测试把 Skill 复制到了 `.agents` 和 `.claude`，其中 `.agents` 的副本在隔离环境里通过了 CLI 保存和搜索。Gemini CLI、OpenCode 与 Cline 在新会话中的原生加载仍待验证。已有记录的跨客户端交接使用了 Codex 和 Claude Code。Obsidian 的实测范围是 Markdown 格式导入导出。云备份的实测情况因后端而异。[兼容性与证据（英文）](docs/COMPATIBILITY.md)

## 管理本地文件

```mermaid
flowchart TD
    A["Agent Skill、MCP 或 CLI"] --> B["Markdown Bundle"]
    B -->|索引丢失后重建| C["SQLite 搜索索引"]
    B -->|保留恢复副本| D["经过校验的快照"]
```

- [通过 CLI 或 MCP 修正和检索决策（英文）](docs/USAGE.md#core-workflow)
- [与 Obsidian 互换 Markdown（英文）](docs/USAGE.md#obsidian-compatibility)
- [通过 Git 同步（英文）](docs/USAGE.md#git-sync)，或[备份、恢复经过校验的快照（英文）](references/storage.md)
- [远程同步前保护私密笔记（英文）](docs/USAGE.md#security-before-remote-sync)

## 证据与反馈

参见[基准复现说明（英文）](benchmarks/README.md)、[项目方向（英文）](NORTHSTAR.md)和[未发表的研究稿（英文）](paper/main.pdf)。更新现有安装前，先查看 [v0.4.0 变更记录](CHANGELOG.md)和[升级与回滚步骤（英文）](docs/RELEASE_CHECKLIST.md#upgrade-and-rollback)。

报告问题时，请提供版本、操作系统或宿主、最小合成复现、预期结果和实际结果。`python scripts/brain_doctor.py --json` 可以生成只读诊断报告。分享前请脱敏，只保留复现所需的片段。[提交问题](https://github.com/stancsz/second-brain/issues) · [私下报告安全问题（英文）](SECURITY.md) · [贡献指南（英文）](CONTRIBUTING.md) · [MIT 许可证](LICENSE)
