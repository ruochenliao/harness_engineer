# 04 规划系统对比

## 学习目标
理解两个框架在 **L3 执行编排层** 中如何进行任务规划、分解和进度跟踪。

## 核心差异

| | Deep Agents | Claude Code SDK |
|--|------------|----------------|
| 内置工具 | write_todos（内置规划工具） | 无内置规划工具 |
| 规划方式 | Agent 自动调用 write_todos | 依赖 system_prompt 引导 |
| 状态跟踪 | pending → in_progress → completed | 无内置状态跟踪 |
| 可视化 | LangSmith Studio 显示进度 | 无可视化 |
| 持久化 | 在 Agent 状态中持久化 | 无持久化 |
| plan 模式 | 无（但可通过 system_prompt 实现） | 内置 permission_mode="plan" |

## 运行

```bash
python langchain_planning.py    # Deep Agents：write_todos 内置规划
python claude_planning.py       # Claude Code SDK：system_prompt 引导 + plan 模式
```
