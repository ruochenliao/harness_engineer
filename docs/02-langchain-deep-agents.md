# LangChain Deep Agents 架构解析

## 概览

Deep Agents 是 LangChain 推出的 Agent Harness 框架（20.8k Star），基于 LangGraph 构建。

**核心 API：**
```python
agent = create_deep_agent(
    model="anthropic:claude-sonnet-4-6",   # 模型（支持 100+ 提供商）
    tools=[my_tool],                        # 自定义工具
    system_prompt="你是...",                # 系统提示
    subagents=[...],                        # 子代理配置
    backend=...,                            # 存储后端
    interrupt_on={...},                     # 人机协作
    checkpointer=MemorySaver(),             # 状态持久化
    middleware=[...],                       # 中间件
)
```

## 三个默认中间件

| 中间件 | 功能 |
|--------|------|
| TodoListMiddleware | 规划：write_todos 工具 |
| FilesystemMiddleware | 文件系统 + 上下文管理 |
| SubAgentMiddleware | 子代理生成 + 上下文隔离 |

## 上下文管理（三层渐进式）

```
第一层：工具结果卸载
  工具输出 > 20K token → 写入文件 → 替换为路径引用 + 前10行预览

第二层：工具输入卸载
  上下文 > 85% 容量 → 截断旧的文件写入/编辑内容 → 替换为磁盘指针

第三层：摘要化
  卸载仍不够 → LLM 生成结构化摘要 + 完整消息写入文件系统
```

## 子 Agent 机制

- 主 Agent 通过 `task()` 工具委派任务
- 子 Agent 有独立上下文窗口（不继承 messages/todos）
- 完成后返回单个摘要给主 Agent
- 支持字典配置和 CompiledSubAgent 两种方式

## 存储后端（4种可插拔）

| 后端 | 持久性 | 用途 |
|------|--------|------|
| StateBackend | 单线程 | 临时草稿 |
| FilesystemBackend | 永久（磁盘） | 本地项目 |
| StoreBackend | 跨线程 | 长期记忆 |
| CompositeBackend | 混合路由 | 分层存储 |

## 人在回路（HITL）

```python
interrupt_on = {
    "delete_file": True,                                    # 完全中断
    "send_email": {"allowed_decisions": ["approve","reject"]},  # 不允许编辑
    "read_file": False,                                     # 不中断
}
```

决策类型：approve（批准）、reject（拒绝）、edit（修改参数后执行）
