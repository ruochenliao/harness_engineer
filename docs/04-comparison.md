# Deep Agents vs Claude Code SDK 对比

## 核心差异

| 维度 | LangChain Deep Agents | Claude Code SDK |
|------|----------------------|----------------|
| **定位** | 模型无关的开放 Harness 框架 | Claude 深度集成的 Agent SDK |
| **模型** | 100+ 提供商 | 仅 Claude |
| **开源** | MIT（完全开源） | SDK 开源，核心引擎闭源 |

## 六层架构对比

### L1 信息边界层

| | Deep Agents | Claude Code SDK |
|--|------------|----------------|
| 系统提示 | `system_prompt` 参数 | `system_prompt` + `append_system_prompt` |
| 持久指令 | Skills (SKILL.md) + Memory (AGENTS.md) | CLAUDE.md（每轮重读） |
| 加载策略 | Skills 按需懒加载；AGENTS.md 始终注入 | CLAUDE.md 每轮重读，不受压缩影响 |
| 分层覆盖 | 后加载覆盖同名（Last One Wins） | 无分层 |

**L1 深度对比 — 持久指令机制：**

```
Deep Agents:
  AGENTS.md ──────► 始终注入系统提示（类似 CLAUDE.md）
  SKILL.md  ──────► 按需发现 → 匹配描述 → 才读取完整内容（懒加载）
                    适合大量指令，节省 token

Claude Code SDK:
  CLAUDE.md ──────► 每轮重读，永远不会被压缩丢掉
                    简单直接，但无懒加载优化
```

### L2 工具系统层

| | Deep Agents | Claude Code SDK |
|--|------------|----------------|
| 注册方式 | 函数 + 类型标注 + docstring | MCP 协议 + allowedTools |
| 调度 | 中间件 + 内置工具 | Tool Registry → Dispatcher → Implementation |
| 并行 | 无明确区分 | 只读并发，修改顺序 |
| 权限 | per-tool HITL | 三级体系 + 6种模式 |
| 作用域 | 无 | 支持 `Bash(npm:*)` 粒度 |

### L3 执行编排层

| | Deep Agents | Claude Code SDK |
|--|------------|----------------|
| 子 Agent | task() 工具 + 字典/CompiledSubAgent | Markdown 文件定义 + 内置类型 |
| 规划 | write_todos（内置工具） | 无内置规划工具 |
| 上下文隔离 | 子 Agent 不继承 messages | 独立上下文窗口 |
| 递归 | 支持（子 Agent 可有子 Agent） | 不支持 sub-sub-agent |

### L4 记忆与状态层

| | Deep Agents | Claude Code SDK |
|--|------------|----------------|
| 上下文管理 | 三层渐进式（卸载→截断→摘要） | 自动压缩（~95%触发） |
| 压缩信号 | 无明确信号 | `compact_boundary` 消息 |
| 持久记忆 | 4种可插拔后端 | CLAUDE.md + memory 文件 |
| 跨会话 | StoreBackend / CompositeBackend | session resume |

### L5 评估与观测层

| | Deep Agents | Claude Code SDK |
|--|------------|----------------|
| 可观测性 | LangSmith 原生追踪/评估 | CLI 日志 |
| 调试 | LangSmith Studio 可视化 | 无可视化调试 |
| Hooks | 无 | PreToolUse/PostToolUse/Stop 等 |

### L6 约束与恢复层

| | Deep Agents | Claude Code SDK |
|--|------------|----------------|
| 人在回路 | interrupt_on + checkpointer | permission_mode（6种） |
| 决策类型 | approve/reject/edit | allow/deny（分类器自动） |
| 安全沙箱 | 无内置 | OS 级沙箱 |
| 预算控制 | 无 | max_budget_usd |

## 选择建议

- **模型灵活性** → Deep Agents
- **Claude 深度集成** → Claude Code SDK
- **生产级可观测** → Deep Agents（LangSmith）
- **细粒度权限安全** → Claude Code SDK
- **自定义存储架构** → Deep Agents（可插拔后端）
- **快速原型** → Claude Code SDK（开箱即用）
