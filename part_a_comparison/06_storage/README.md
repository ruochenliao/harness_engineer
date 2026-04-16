# 06 存储后端对比

## 学习目标
理解两个框架在 **L4 记忆与状态层** 中如何持久化数据：短期状态、长期记忆、跨会话存储。

## 核心差异

| | Deep Agents | Claude Code SDK |
|--|------------|----------------|
| 架构 | 4种可插拔后端 + BackendProtocol | CLAUDE.md + memory 文件 |
| 短期存储 | StateBackend（LangGraph 状态） | 会话内消息历史 |
| 持久存储 | StoreBackend（跨线程/会话） | CLAUDE.md（每轮重读） |
| 文件系统 | FilesystemBackend（本地磁盘） | 通过 Write/Edit 工具 |
| 混合路由 | CompositeBackend（路径路由） | 无 |
| 自定义 | BackendProtocol（完全自定义） | 无 |
| 跨会话 | StoreBackend + LangGraph Store | session resume |

## 运行

```bash
python langchain_storage.py    # Deep Agents：4种可插拔后端
python claude_storage.py       # Claude Code SDK：CLAUDE.md + session resume
```
