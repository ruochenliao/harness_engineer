# Claude Code SDK 架构解析

## 概览

Claude Code SDK 是 Anthropic 官方的 Agent SDK，深度集成 Claude 模型生态。

**Python 基本用法：**
```python
from claude_code_sdk import query, ClaudeCodeOptions

async for message in query(
    prompt="Fix the failing tests",
    options=ClaudeCodeOptions(
        system_prompt="You are an SRE expert",
        allowed_tools=["Bash", "Read", "WebSearch"],
        max_turns=5,
        permission_mode="acceptEdits",
    )
):
    if hasattr(message, 'result') and message.subtype == "success":
        print(message.result)
```

## Agent Loop 核心架构

```
CLI / REPL (用户交互层)
─────────────────────────
MCP 协议 · Sub-agents (扩展层)
─────────────────────────
API Client · Session 管理 (通信层)
─────────────────────────
System Prompt · Config (上下文层)
─────────────────────────
Agent Loop · Tools · Permissions (核心层)
```

**核心循环伪代码：**
```
messages.append(user_input)
while True:
    response = api.stream(system_prompt, messages)
    messages.append(response)
    tool_calls = extract_tools(response)
    if not tool_calls: break          # 无工具调用 → 结束
    for tool in tool_calls:
        if authorize(tool) == Allow:
            result = execute(tool)
        else:
            result = deny_reason
        messages.append(result)
```

**关键设计：Messages = 唯一状态；错误即反馈；模型决定终止。**

## 上下文管理

- **自动压缩**：token 达 ~95-98% → 摘要较早历史
- **CLAUDE.md 锚点**：关键信息存 CLAUDE.md，每轮重读，不受压缩影响
- **Prompt Caching**：system prompt、工具定义等跨轮次缓存
- **Sub-agent 隔离**：子任务独立上下文，不污染主会话

## 工具调度

**三层结构：** Tool Registry → Dispatcher → Implementation

**并行策略：**
- 只读工具（Read, Glob, Grep）→ 并发执行
- 修改工具（Edit, Write, Bash）→ 顺序执行

**三级权限：**
- Tier 1（自动）：只读操作
- Tier 2（确认）：状态修改
- Tier 3（阻止）：高风险系统操作

## 6 种权限模式

| 模式 | 行为 |
|------|------|
| default | 未覆盖工具触发审批 |
| acceptEdits | 自动批准文件编辑 |
| plan | 仅输出计划，不执行 |
| dontAsk | 预批准的运行，其余拒绝 |
| auto | Sonnet 分类器自动审批 |
| bypassPermissions | 跳过所有权限（CI 用） |

## Sub-agent

**Markdown 文件定义：**
```yaml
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

**内置类型：**
| 类型 | 模型 | 工具 | 用途 |
|------|------|------|------|
| Explore | Haiku | 只读 | 快速代码搜索 |
| Plan | 继承 | 只读 | 规划研究 |
| General-purpose | 继承 | 全部 | 复杂多步任务 |

## Hooks 系统

| Hook | 时机 | 用途 |
|------|------|------|
| PreToolUse | 工具执行前 | 验证/阻止 |
| PostToolUse | 工具返回后 | 审计 |
| PreCompact | 压缩前 | 归档 |
| Stop | Agent 完成 | 验证结果 |
