# Part C：实战驱动

通过递进难度的 5 个实战项目，从简单到复杂掌握 Harness 的所有组件。

## 学习路线

```
Level 1 ──→ Level 2 ──→ Level 3 ──→ Level 4 ──→ Level 5
工具调用    上下文管理   多Agent协作   约束与恢复   完整Harness
(L2)       (L4)        (L3)         (L6)        (L1-L6)
```

## Level 详情

| Level | 项目 | 覆盖 Harness 层 | 核心学习目标 |
|-------|------|-----------------|------------|
| 1 | 基础 Agent | L2 工具系统 | 工具注册、调用、结果处理 |
| 2 | 上下文感知 Agent | L4 记忆状态 | 上下文压缩、大输出管理、多轮记忆 |
| 3 | 多 Agent 协作 | L3 执行编排 | 子 Agent 委派、上下文隔离、任务协调 |
| 4 | 弹性 Agent | L6 约束恢复 | 权限控制、错误恢复、检查点、预算管理 |
| 5 | 完整 Harness | L1-L6 全部 | 六层架构整合 + 从零手写 Harness |

## 运行方式

每个 Level 包含：
- `langchain_*.py` — Deep Agents 实现
- `claude_*.py` — Claude Code SDK 实现
- `README.md` — 学习目标和要点

Level 5 额外包含：
- `custom_harness.py` — 从零手写简易 Harness（加深本质理解）

```bash
# 从 Level 1 开始
cd level_1_basic_agent
python langchain_basic.py
python claude_basic.py

# 逐级递进...
cd ../level_5_full_harness
python custom_harness.py    # 最重要：手写 Harness
```

## 每级核心收获

- **Level 1**：理解 Agent 的基本工作循环（接收输入 → 选工具 → 调用 → 返回）
- **Level 2**：理解 Harness 如何自动管理上下文，防止 Agent 在长任务中"变笨"
- **Level 3**：理解子 Agent 如何实现分工和上下文隔离，保持主 Agent 清醒
- **Level 4**：理解 Harness 如何在 Agent 犯错时兜底（权限、恢复、预算）
- **Level 5**：融会贯通——六层架构如何协同工作，以及亲手实现的深层理解
