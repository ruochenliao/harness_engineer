# Level 5：完整 Harness — 六层架构融合

## 学习目标
把 L1-L6 六层架构在一个 Agent 中全部打通，理解各层如何协同工作。
**最终目标：手写一个简易但完整的 Harness，不依赖 Deep Agents 或 Claude Code SDK。**

## 六层回顾

```
L1 信息边界  ──  系统提示 + CLAUDE.md + 人类输入的入口控制
L2 工具系统  ──  工具注册、分发、结果格式化
L3 执行编排  ──  子 Agent 委派、并发协调
L4 记忆状态  ──  上下文压缩、多轮记忆、大输出驱逐
L5 观测评估  ──  中间件 / Hooks 拦截、日志追踪
L6 约束恢复  ──  权限控制、错误恢复、检查点、预算
```

## 本级内容

| 文件 | 说明 |
|------|------|
| `langchain_full.py` | Deep Agents 六层全覆盖演示 |
| `claude_full.py` | Claude Code SDK 六层全覆盖演示 |
| `custom_harness.py` | **核心文件**：从零手写 Harness |

## custom_harness.py 设计

从零手写 Harness 是本项目最重要的部分。它只依赖 `langchain` 的 ChatModel（作为 LLM 接口），
其余所有 Harness 功能均手写实现：

```
┌─────────────────────────────────────────┐
│            CustomHarness                 │
│                                          │
│  L1  SystemPromptManager                │
│       ↓                                  │
│  L2  ToolRegistry + ToolDispatcher      │
│       ↓                                  │
│  L3  SubAgentOrchestrator               │
│       ↓                                  │
│  L4  ContextManager (压缩 + 记忆)        │
│       ↓                                  │
│  L5  MiddlewareChain (拦截 + 日志)       │
│       ↓                                  │
│  L6  GuardrailsEngine (权限 + 恢复)      │
│       ↓                                  │
│  🔄 Agent Loop (核心循环)                │
└─────────────────────────────────────────┘
```

## 运行

```bash
# 框架演示
python langchain_full.py     # Deep Agents 六层全覆盖
python claude_full.py        # Claude Code SDK 六层全覆盖

# 从零手写（最重要！）
python custom_harness.py     # 自制 Harness 完整运行
```

## 核心收获

- 理解六层 Harness 不是独立模块，而是一个流水线——每个请求都要经过所有层
- Deep Agents 和 Claude Code SDK 只是六层的不同实现，底层模式是一样的
- 手写 Harness 后你会真正理解：Agent = Model + Harness，框架只是封装了这些层
