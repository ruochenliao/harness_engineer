# Level 1：基础 Agent — Web 搜索 + 摘要

## 学习目标
理解 Agent 的基本工作循环：**接收用户输入 → 选择工具 → 调用工具 → 处理结果 → 生成回复**

这是 Harness **L2 工具系统层** 的最基础应用。

## 核心概念

Agent 的基本循环（Agentic Loop）：
```
用户输入
  ↓
LLM 判断：需要调用工具吗？
  ├─ 是 → 选择工具 → 执行 → 结果送回 LLM → 再次判断
  └─ 否 → 直接生成回复
```

## 两框架对比

| | Deep Agents | Claude Code SDK |
|--|------------|----------------|
| 工具定义 | Python 函数 + 类型标注 | 内置工具 + MCP 扩展 |
| 工具注册 | `tools=[func]` | `allowed_tools=["WebSearch"]` |
| 调用方式 | `agent.invoke(messages)` | `async for msg in query(prompt)` |
| 返回格式 | `result["messages"][-1].content` | 迭代 message 流 |

## 运行

```bash
python langchain_basic.py    # Deep Agents 版
python claude_basic.py       # Claude Code SDK 版
```
