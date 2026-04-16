# Part A：对比学习

通过同一个任务，分别用 LangChain Deep Agents 和 Claude Code SDK 实现，对比 Harness 各层设计差异。

## 模块列表

| 模块 | Harness 层 | 学习目标 |
|------|-----------|---------|
| 01_tool_dispatch | L2 工具系统 | 理解工具注册、调用、权限的差异 |
| 02_context_management | L4 记忆状态 | 理解上下文压缩、逐出、重置的差异 |
| 03_sub_agents | L3 执行编排 | 理解子 Agent 创建、委派、隔离的差异 |
| 04_planning | L3 执行编排 | 理解任务规划、分解、跟踪的差异 |
| 05_guardrails | L6 约束恢复 | 理解权限控制、错误恢复的差异 |
| 06_storage | L4 记忆状态 | 理解存储后端、持久化的差异 |
| 07_skills_system | L1 信息边界 | 理解 Skills/SKILL.md vs CLAUDE.md 持久指令机制 |

## 运行方式

每个模块包含：
- `langchain_*.py` — Deep Agents 实现
- `claude_*.py` — Claude Code SDK 实现
- `README.md` — 对比分析文档

```bash
cd 01_tool_dispatch
python langchain_tools.py    # 运行 Deep Agents 版
python claude_tools.py       # 运行 Claude Code SDK 版
```
