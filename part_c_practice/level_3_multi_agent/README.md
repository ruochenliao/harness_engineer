# Level 3：多 Agent 协作 — 研究+编码+审查

## 学习目标
理解子 Agent 如何实现分工协作和上下文隔离（L3 执行编排层）。

## 核心问题
单个 Agent 处理复杂任务时：上下文膨胀、角色切换混乱、能力不专业。
解决方案：将任务委派给专业子 Agent，每个子 Agent 有独立上下文。

## 两框架的子 Agent 对比

| | Deep Agents | Claude Code SDK |
|--|------------|----------------|
| 定义方式 | Python 字典 / CompiledSubAgent | Markdown 文件 (.claude/agents/*.md) |
| 调用方式 | task() 内置工具 | Agent 内置支持 |
| 上下文 | 独立（不继承 messages） | 独立上下文窗口 |
| 递归 | 支持（子Agent可有子Agent） | 不支持 sub-sub-agent |
| 内置类型 | 无 | Explore/Plan/General-purpose |
| 模型选择 | 每个子Agent可指定不同模型 | 内置类型有默认模型 |

## 运行

```bash
python langchain_multi.py    # 三专业子Agent协作
python claude_multi.py       # 并发实例协作
```
