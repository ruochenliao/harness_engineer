# Harness Learning Lab

> 系统学习 LangChain Deep Agents 和 Claude Code SDK 的 Harness 实现

## 什么是 Harness？

**Agent = Model + Harness**

模型是 CPU，Harness 是操作系统。模型只提供能力，Harness 把状态、工具、反馈、约束串起来，才真正变成 Agent。

## 学习路线

### Part A：对比学习

用同一个任务，分别用两个框架实现，对比 Harness 各层设计差异：

| 模块 | Harness 层 | 内容 |
|------|-----------|------|
| [01_tool_dispatch](part_a_comparison/01_tool_dispatch/) | L2 工具系统 | 工具注册、调用、权限控制 |
| [02_context_management](part_a_comparison/02_context_management/) | L4 记忆状态 | 上下文压缩、逐出、重置 |
| [03_sub_agents](part_a_comparison/03_sub_agents/) | L3 执行编排 | 子 Agent 创建、委派、隔离 |
| [04_planning](part_a_comparison/04_planning/) | L3 执行编排 | 任务规划、分解、进度跟踪 |
| [05_guardrails](part_a_comparison/05_guardrails/) | L6 约束恢复 | 人在回路、权限门控、错误恢复 |
| [06_storage](part_a_comparison/06_storage/) | L4 记忆状态 | 存储后端、持久化、跨会话记忆 |

### Part C：实战驱动

递进难度的 5 个实战项目：

| Level | 项目 | 覆盖组件 |
|-------|------|---------|
| [Level 1](part_c_practice/level_1_basic_agent/) | 基础 Agent — Web 搜索 + 摘要 | 工具调用 |
| [Level 2](part_c_practice/level_2_context_aware/) | 上下文感知 — 长文档分析 | 上下文管理 |
| [Level 3](part_c_practice/level_3_multi_agent/) | 多 Agent 协作 — 研究+编码+审查 | 子 Agent 编排 |
| [Level 4](part_c_practice/level_4_resilient/) | 弹性 Agent — 错误恢复+重试 | 约束与恢复 |
| [Level 5](part_c_practice/level_5_full_harness/) | 完整 Harness — 全组件集成 | 六层架构 |

## 快速开始

```bash
# 1. 安装依赖
pip install -r requirements.txt
npm install -g @anthropic-ai/claude-code

# 2. 配置 API Key
cp .env.example .env
# 编辑 .env 填入你的 API Key

# 3. 从 Part A 第一个模块开始
cd part_a_comparison/01_tool_dispatch
python langchain_tools.py
python claude_tools.py
```

## 技术栈

| 框架 | 版本 | 用途 |
|------|------|------|
| [LangChain Deep Agents](https://github.com/langchain-ai/deepagents) | 0.5.x | Agent Harness 框架 |
| [Claude Code SDK](https://pypi.org/project/claude-code-sdk/) | latest | Claude 原生 Agent SDK |
| Python | 3.11+ | 运行环境 |

## Harness 六层架构

```
┌─────────────────────────────────────────┐
│  L1 信息边界层  Agent 该知道什么           │
├─────────────────────────────────────────┤
│  L2 工具系统层  怎么跟外部世界交互         │
├─────────────────────────────────────────┤
│  L3 执行编排层  多步骤任务怎么串起来       │
├─────────────────────────────────────────┤
│  L4 记忆状态层  中间结果怎么管理           │
├─────────────────────────────────────────┤
│  L5 评估观测层  怎么知道自己做对了         │
├─────────────────────────────────────────┤
│  L6 约束恢复层  出错了怎么兜底             │
└─────────────────────────────────────────┘
```

## 两框架核心对比

| 维度 | LangChain Deep Agents | Claude Code SDK |
|------|----------------------|----------------|
| 模型支持 | 模型无关（100+ 提供商） | 仅 Claude |
| 上下文管理 | 逐出(>20K)+摘要(>170K)+存储 | 自动压缩(~95%)+CLAUDE.md 锚点 |
| 子 Agent | task() 工具 + 字典配置 | Markdown 文件定义 + 内置类型 |
| 权限模型 | per-tool HITL | 6种模式 + 三级体系 |
| 存储 | 4种可插拔后端 | CLAUDE.md + memory 文件 |
| 部署 | 本地/远程沙箱/云 | 仅本地 |
