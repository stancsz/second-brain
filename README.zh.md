# Second Brain · 长脑子

[English](README.md) | **简体中文** · [中文官网](https://stancsz.github.io/second-brain/zh/) · [v0.4.0 发布](https://github.com/stancsz/second-brain/releases/tag/v0.4.0)

**换个智能体接手，不用把昨天改过的方案再讲一遍。**

Second Brain 把决定和出处保存在本地 Markdown 文件里，用 Obsidian 就能改。在 Atlas 示例里，换个全新的环境也能找回更正后的存储方案和出处。原文存在 Markdown 里，SQLite 只负责索引。

[免密钥试用](#找回-atlas-的存储决策) · [安装](#安装) · [反馈宿主兼容性](https://github.com/stancsz/second-brain/issues/new?template=host_compatibility.yml)

## 找回 Atlas 的存储决策

让编程 Agent **从 Markdown 恢复 Atlas 的存储决策，列出更正后的原文、来源和笔记 ID**。下载仓库后，用 Python 3.10 或更高版本在仓库根目录运行。无需安装依赖、注册账号或配置 API 密钥。

```sh
python examples/recover_decision.py
```

<picture>
  <source media="(max-width: 640px)" srcset="assets/atlas-zh-mobile.svg">
  <img src="assets/atlas-zh.svg" alt="Atlas 最初选用 SQLite 作为主存储。找回的笔记写明以 Markdown 为准，SQLite 用作搜索索引。" />
</picture>

[示例脚本](examples/recover_decision.py)先写入「用 SQLite 作为主存储」（原文为 “Use SQLite as the primary store.”），再更正这条记录。它只把 Markdown 文件集复制到另一个临时环境，重建 SQLite 索引后会输出以下英文结果。

> **Atlas storage decision**<br>
> Markdown is the source of truth. SQLite is the search index.<br>
> Source: `https://example.com/decisions/atlas`<br>
> Verified the same Concept ID after rebuilding SQLite: `<generated ID>`

最后一行确认**重建前后的笔记 ID 一致**。每次运行都会生成新 ID。网址是示例数据，两个临时环境会自动清理。

## 换个会话，接着用上次的决定

[接入编程 Agent](docs/HOST_SETUP.md) 后，可以选一条想长期保留的项目决策试试。CLI 默认把笔记保存在 `~/.secondbrain/`，会话结束后仍然保留。

1. **记录决定**。把决定和来源交给 Agent 保存，请它返回笔记的 Concept ID。
2. **更正原文**。方案变更时，让 Agent 按 ID 更新原笔记，保留来源。
3. **在新会话中提问**。例如「我们最后选了哪种存储方案？当时在哪里定的？」让 Agent [搜索并打开笔记](docs/USAGE.md#core-workflow)，再核对答案、来源和 ID。

### 让技能记住一次教训

桌面 Agent 已经发出按键指令，画面却没变。要再按一次吗？

在 [Open Computer Use 示例](docs/skill-memory.md#highlight-open-computer-use)中，Agent 会先重新截图。如果画面依然没变，它会报告「尚未确认」，避免重复按键。这个回放用的是模拟画面状态。

技能维护者可以按需接入 **Skill Memory**，保存验证过的做法，把失败案例写成回归测试。也可以主动选择通过 [OpenTelemetry](docs/skill-memory.md#export-explicitly) 导出哪些遥测数据。

## 学习团队的同一个记忆

一个经过审阅的学习循环把决定存进记忆而不是聊天记录。总体模型在 [AGENTS.md 注册表](https://github.com/stancsz/agents-md)里，Second Brain 保留持久的一侧：用户自己的笔记，以及每个技能自己的私有教训库。

```text
                    Stan
                      │
            Luna / Terra — Orchestrator
                      │
       ┌──────────────┼──────────────┐
       │              │              │
  Astra 6.3          Students      Student Memory
  Master             Workforce     & Qualification
       │              │              │
  Planning           Luna         Who learned what
  Taste              Terra        Quality history
  Demonstration      Sol          Proven competence
  Teaching           Specialists  Cost and efficiency
  Final judgment     QA           Failure patterns
       │              │              │
       └──────────────┴──────────────┘
                Continuous learning
```

各个角色的边界不互相越界：注册表管政策，Orchestrator 统一协调，Lite Skill 依据已签名的发布摘要决定资格，Offload 带回执行控会的有界委派，Spot Advisor 审查决定。Second Brain 保存留下的内容，而召回本身不会启动技能，也不会认定任何学习者。

## 安装

- **Agent Skill 或 MCP** — 按[宿主配置指南](docs/HOST_SETUP.md)接入 Claude Code、Codex、Gemini CLI、OpenCode 或 Cline。各宿主的实测范围见[兼容性矩阵](docs/COMPATIBILITY.md)。
- **CLI** — 激活 Python 虚拟环境，在仓库根目录运行 `python -m pip install .`，再运行 `brain --help`。也可以下载[预构建的 wheel 包](https://github.com/stancsz/second-brain/releases/tag/v0.4.0)。

## 笔记由你保管

Agent Skill、stdio MCP 服务和 CLI 共用一份本地 OKF Markdown 文件集。笔记保存在这些文件里，SQLite 只负责检索，索引可以重建。本地核心采用 MIT 许可证，可以离线使用，无需账号或模型 API 密钥。

- [与 Obsidian 交换 Markdown 笔记](docs/USAGE.md#obsidian-compatibility)
- [用 Git 同步修改](docs/USAGE.md#git-sync)，或[从经过校验的快照恢复笔记](references/storage.md)
- [远程同步前保护私密笔记](docs/USAGE.md#security-before-remote-sync)

## 本地性能

在 [Windows 上的四轮测试](docs/market-position.md#optimized-four-round-confirmation)中，每轮使用 300 个合成案例。四种工作流的检索和恢复核验分别都通过了 **1,200/1,200** 次。恢复后首次得到可核验正确答案的中位耗时，Second Brain 预发布版为 **0.70 秒**，Engram 为 2.67 秒，Basic Memory 为 60.42 秒。纯 Markdown 对照组最快，为 **0.34 秒**。

这些结果只反映这组本地任务的耗时。整体检索质量和易用性需要单独评估。可以[复现测试](benchmarks/README.md#serial-performance)，或[比较各工具的用途和费用](docs/market-position.md#which-tool-fits-which-job)。

## 兼容性

Windows 安装测试将技能复制到 `.agents` 和 `.claude`。其中，隔离的 `.agents` 副本通过了 CLI 保存和检索测试。Gemini CLI、OpenCode 和 Cline 能否自动发现技能仍待验证。已记录的[跨客户端 MCP 交接](docs/market-position.md#live-handoff-and-secondary-checks)使用了 Codex 和 Claude Code。

Obsidian 已验证的范围是 Markdown 导入和导出。项目未提供原生插件或实时双向同步。[云备份的验证范围因服务商而异](docs/COMPATIBILITY.md)。

上文链接的技术文档为英文。[项目目标](NORTHSTAR.md) · [变更记录](CHANGELOG.md) · [升级与回滚](docs/RELEASE_CHECKLIST.md#upgrade-and-rollback) · [未发表的研究稿](paper/main.pdf)

## 反馈

报告问题时，请提供版本、操作系统或宿主、最小模拟案例，以及预期和实际结果。运行 `python scripts/brain_doctor.py --json` 可生成诊断报告。只分享必要的脱敏片段，请勿附上凭据或私人笔记。

[提交问题](https://github.com/stancsz/second-brain/issues) · [私下报告安全问题](SECURITY.md) · [贡献指南](CONTRIBUTING.md) · [MIT 许可证](LICENSE)
