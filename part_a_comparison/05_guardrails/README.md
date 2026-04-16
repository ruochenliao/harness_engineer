# 05 约束与恢复对比

## 学习目标
理解两个框架在 **L6 约束与恢复层** 中如何控制 Agent 行为、防止危险操作、处理错误恢复。

## 核心差异

| | Deep Agents | Claude Code SDK |
|--|------------|----------------|
| 核心机制 | interrupt_on + checkpointer | 6种 permission_mode |
| 决策类型 | approve / reject / edit | allow / deny |
| 预算控制 | 无 | max_budget_usd |
| Hooks | 无 | PreToolUse/PostToolUse/Stop |
| 安全分类器 | 无 | Sonnet 分类器（auto 模式） |
| 状态恢复 | checkpointer 保存/恢复 | session resume |
| 沙箱 | 无内置 | OS 级沙箱 |

## 运行

```bash
python langchain_guardrails.py    # Deep Agents：interrupt_on + checkpointer
python claude_guardrails.py       # Claude Code SDK：permission_mode + Hooks
```
