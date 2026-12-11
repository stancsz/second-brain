# Second Brain · 长脑子

[English](README.md) · [v0.4.0 发布](https://github.com/stancsz/second-brain/releases/tag/v0.4.0)

在项目中途切换编程 Agent，接手的 Agent 可能重复旧决定，却不知道后来改了什么、依据又在哪里。**Second Brain 让新 Agent 仍能找回修正后的决定和来源。**

**给你的 Agent 和 Skills 一份免费的 Markdown 长期记忆。** 用标准 OKF Markdown 文件，为 Agent 和 Skills 构建本地 LLM 知识库。你也可以用 Obsidian 或其他 Markdown 编辑器直接阅读这些笔记。

本地核心采用 MIT 许可证，支持 Python 3.10+，无需账号或模型 API 密钥。同一份本地知识库可通过 Agent Skill、stdio MCP server 或 CLI 使用。Markdown Bundle 是事实来源；SQLite 是可从这些文件重建的检索索引。

## 和你的编码 Agent 一起试用

**调用者和请求** —— 在仓库根目录告诉你的编码 Agent：

> 运行本地恢复示例。向我展示更正后的 Atlas 存储决策、它的示例来源，以及新配置重建 SQLite 后核验的 Concept ID。

**运行命令**

```sh
python examples/recover_decision.py
```

**预期输出**

```text
Atlas storage decision
Markdown is the source of truth. SQLite is the search index.
Source: https://example.com/decisions/atlas
Verified the same Concept ID after rebuilding SQLite: <generated ID>
```

示例会创建两个临时配置，只复制 Markdown Bundle，再重建 SQLite，并核对更正后的正文、示例来源 URI 和同一个 Concept ID。来源 URI 是测试用占位地址；每次运行都会生成新的 ID，脚本会直接检查两边的记录是否一致。

<picture>
  <source media="(max-width: 640px)" srcset="docs/assets/decision-survives-move-zh-mobile.svg">
  <img src="docs/assets/decision-survives-move-zh.svg" alt="三步演示：更正 Atlas 存储决策并保留来源；仅将 Markdown Bundle 移到新配置；重建 SQLite 后找回更正后的决策和同一个 Concept ID。" />
</picture>

*请核对更正后的决策、示例来源 URI，以及 SQLite 重建后的同一个 Concept ID；示例脚本会逐项断言。*

## Agent 和 Skills 能得到什么

- **一份本地长期记忆：** Agent Skill、MCP 和 CLI 使用同一份本地知识库，保存、修正和检索项目知识。
- **你能直接检查的文件：**标准 OKF Markdown Bundle 是事实来源；SQLite 加速本地检索，也可以从这些文件重建。
- **免费的本地核心：**MIT 许可；使用核心功能无需账号或模型 API 密钥。Agent 宿主可能仍有自己的安装和账号要求。
- **Obsidian 可读的 Markdown：**笔记保持普通 Markdown 格式。仓库在格式层面测试了 Obsidian 导入和导出；支持范围见[兼容性说明](docs/COMPATIBILITY.md)（英文）。

**个人 Agent 记忆**让 Agent 在协作过程中，把选定的目标、项目决策和学到的知识保存到用户自己的知识库。以后换一个会话，Agent 也能查到之前做过什么、为什么这么做，以及依据是什么。

**Second Brain for Agent Skills** 是 Skill 开发者可选择接入的记忆与可观测性组件。接入后的工具可以保存技能专属的运行记录和经验证的 Markdown 经验，供维护者定位问题、改进 Skill，并把典型故障转成回归用例。维护者可通过 OpenTelemetry 协议（OTLP）显式导出选定的日志、指标和追踪。[查看 Open Computer Use 案例](docs/skill-memory.md#highlight-open-computer-use)（英文）。

## 安装

- **Agent Skill 或 MCP：**按[宿主安装指南](docs/HOST_SETUP.md)（英文）为 Claude Code、Codex、Gemini CLI、OpenCode 或 Cline 配置。该指南提供各宿主的路径和检查步骤。[兼容性矩阵](docs/COMPATIBILITY.md)（英文）分别说明了包验证、注册和实际加载的证据。
- **仅用 CLI：**在仓库根目录的虚拟环境中运行 `python -m pip install .`，然后运行 `brain --help`。[命令指南](docs/USAGE.md)（英文）介绍配置路径、备份、恢复和回滚准备。也可以从 [v0.4.0 发布页](https://github.com/stancsz/second-brain/releases/tag/v0.4.0)下载 wheel。

## 文件如何工作

Agent Skill、MCP server 和 CLI 都读写同一份本地 OKF Markdown Bundle。SQLite 是可丢弃的检索索引，可以从 Bundle 重建。Git 提供双向文件同步；经过校验的快照用于独立的备份和恢复。

- [通过 CLI 或 MCP 修正、注明来源并检索决策](docs/USAGE.md#core-workflow)（英文）
- [与 Obsidian 交换 Markdown](docs/USAGE.md#obsidian-compatibility)（英文）
- [通过 Git 同步](docs/USAGE.md#git-sync)（英文），或[备份和恢复经过校验的快照](references/storage.md)（英文）
- [远程同步前保护私密笔记](docs/USAGE.md#security-before-remote-sync)（英文）

## 性能实测

### 本地性能

| 本地工具 | 检索 / 恢复正确数 | 单次检索 ↓ | 50 次修正 ↓ | 恢复到可用 ↓ |
| --- | ---: | ---: | ---: | ---: |
| **Second Brain** | 1,200/1,200 · 1,200/1,200 | **14.55 ms** | **3.72 s** | **0.70 s** |
| Basic Memory 1.0.0（混合检索） | 1,200/1,200 · 1,200/1,200 | 293.87 ms | 17.96 s | 60.42 s |
| Engram 3.7.2 | 1,200/1,200 · 1,200/1,200 | 20.31 ms | 9.80 s | 2.67 s |
| 纯 Markdown（文件工作流对照组） | 1,200/1,200 · 1,200/1,200 | 8.73 ms | 0.017 s | 0.34 s |

这组数据来自 Second Brain 的早期发布候选版本：Windows 上串行运行四轮，每轮 300 个留出的合成用例。表格列出中位耗时，越低越快。相比 Engram，Second Brain 的**单次检索耗时少 28%**、**50 次修正少 62%**、**恢复到可用少 74%**。四轮中，修正和恢复都快于两款记忆工具；检索有三轮更快。空闲条件下完成了一轮复测。纯 Markdown 文件工作流的对照组耗时最短。

这些结果只说明固定本地任务上的表现，不能代表整体检索质量或易用性。查看[首轮对比与恢复复查](docs/market-position.md#practical-benchmark)、[各轮数据和复现方式](docs/market-position.md#serial-performance)以及[基准复现指南](benchmarks/README.md)（均为英文）。

### 产品与费用对比

| 产品 | 适用场景 | 存储与费用 | 参与实测 |
| --- | --- | --- | --- |
| **Second Brain** | 换编程 Agent 后找回修正过的决策和来源 | 本地 Markdown，SQLite 索引可重建。MIT，$0，核心无需账号或模型密钥。 | 是 |
| Basic Memory | 建立 Agent 可查询的 Markdown 知识图谱 | 本地 Markdown，本地版免费，可选托管云服务。 | 是 |
| Engram | 通过 MCP、CLI 或终端界面保存和检索开发记录 | 本地 SQLite，支持 JSON 导出。本地版免费，可选云服务。 | 是 |
| Obsidian | 在桌面或手机上写笔记、建立双向链接 | 本地 Markdown，编辑器免费，可选付费 Sync 和 Publish。 | 否 |
| Mem0 | 通过 SDK 给应用接入记忆 | 开源版可配置模型和存储，也提供托管方案。 | 否 |
| Letta | 运行能跨会话保持身份和记忆的 Agent | 提供本地后端，以及免费和付费的托管方案。 | 否 |
| Zep | 从时序知识图谱查询历史上下文 | 托管图谱，有免费额度和付费方案。 | 否 |
| Notion | 团队协作维护 Wiki、文档和数据库 | 云端工作区，有免费和付费方案。 | 否 |

[完整工作流、价格与来源](docs/market-position.md#which-tool-fits-which-job)（英文）。

## 兼容范围与证据边界

可移植的使用方式包括 Agent Skill、stdio MCP server 和 CLI。各宿主的新会话 Skill 加载及生命周期行为不同；[兼容性矩阵](docs/COMPATIBILITY.md)（英文）区分了仓库测试、包验证、文档目标和实时测试。

Windows 安装器冒烟检查将 Skill 复制到 `.agents` 和 `.claude`；隔离的 `.agents` 副本通过了 CLI 保存和检索。Gemini CLI、OpenCode、Cline 的原生 Skill 发现仍未验证。已记录的跨客户端 MCP 交接使用了 Codex 和 Claude Code。

Obsidian 已验证的支持范围是 Markdown 导入与导出。当前仓库没有经过验证的 Obsidian 原生插件或实时双向 vault 同步。云存储验证情况因后端而异；使用宿主或云服务前，请查看对应证据。

更多背景见[项目方向](NORTHSTAR.md)、[兼容性与证据](docs/COMPATIBILITY.md)和 [v0.4.0 变更记录](CHANGELOG.md)（英文）。更新现有安装前，请先查看[升级和回滚步骤](docs/RELEASE_CHECKLIST.md#upgrade-and-rollback)（英文）。仓库附带的[研究稿](paper/main.pdf)尚未发表。

## 反馈

报告问题时，请提供版本、操作系统或宿主、最小合成复现步骤、预期结果和实际结果。`python scripts/brain_doctor.py --json` 会生成只读诊断报告。只分享排查所需的脱敏片段；不要附上凭据或私密笔记内容。

[提交问题](https://github.com/stancsz/second-brain/issues) · [私下报告安全问题](SECURITY.md)（英文）· [贡献指南](CONTRIBUTING.md)（英文）· [MIT 许可证](LICENSE)
