# Level 4：弹性 Agent — 错误恢复与约束

## 学习目标
理解 Harness 如何在 Agent 犯错时兜底：权限控制、错误恢复、检查点、预算管理（L6 约束与恢复层）。

## 核心问题
Agent 会犯错：执行危险命令、超出预算、陷入无限循环、修改不该改的文件。
Harness L6 层的职责就是预设规则拦截错误，失败时提供重试或回滚。

## 两框架的约束对比

| | Deep Agents | Claude Code SDK |
|--|------------|----------------|
| 权限控制 | interrupt_on（per-tool） | 6种 permission_mode + 三级体系 |
| 决策类型 | approve/reject/edit | allow/deny（分类器自动） |
| 检查点 | checkpointer（MemorySaver） | session resume |
| 预算控制 | 无内置 | max_budget_usd |
| 轮次限制 | 无内置（但可通过 LangGraph 实现） | max_turns |
| 安全沙箱 | 无内置 | OS 级沙箱 |
| Hooks | 无 | PreToolUse/PostToolUse/Stop |

## 运行

```bash
python langchain_resilient.py    # interrupt_on + checkpointer
python claude_resilient.py       # permission_mode + max_budget_usd
```
