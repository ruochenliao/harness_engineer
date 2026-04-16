# 03 子 Agent 编排对比

## 学习目标
理解两个框架在 **L3 执行编排层** 中如何创建、委派和隔离子 Agent。

## 核心差异

| | Deep Agents | Claude Code SDK |
|--|------------|----------------|
| 定义方式 | 字典配置 / CompiledSubAgent | Markdown 文件（.claude/agents/） |
| 调用方式 | task() 内置工具 | Agent 自动识别和调用 |
| 上下文 | 不继承主 Agent 的 messages | 独立上下文窗口 |
| 递归 | 支持子 Agent 再生成子 Agent | 不支持 sub-sub-agent |
| 内置类型 | 无内置，全部自定义 | Explore/Plan/General-purpose |
| 模型 | 每个子 Agent 可用不同模型 | 可指定 sonnet/haiku/继承 |

## Deep Agents 子 Agent

```python
# 字典配置方式
subagents = [
    {
        "name": "researcher",
        "description": "用于深度研究的子Agent",
        "system_prompt": "你是一位研究员...",
        "tools": [web_search],
        "model": "openai:gpt-4o",  # 可以用不同模型
    }
]

agent = create_deep_agent(subagents=subagents)
# 主 Agent 调用 task(description="...", subagent_type="researcher")
```

## Claude Code SDK 子 Agent

```yaml
# .claude/agents/code-reviewer.md
---
name: code-reviewer
description: Reviews code for quality
tools: Read, Glob, Grep, Bash
model: sonnet
maxTurns: 10
permissionMode: dontAsk
---
You are a code reviewer...
```

## 运行

```bash
python langchain_subagents.py    # Deep Agents：task() + 多专业子Agent
python claude_subagents.py       # Claude Code SDK：Markdown 定义 + 内置类型
```
