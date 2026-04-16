# Level 2：上下文感知 Agent — 长文档分析

## 学习目标
理解 Harness 如何自动管理上下文，防止 Agent 在长任务中"变笨"（L4 记忆与状态层）。

## 核心问题
当 Agent 处理大量信息时，上下文窗口会被填满，导致：
- 幻觉增多、推理质量下降（>40% 利用率进入 Dumb Zone）
- 忘记之前的指令和发现
- 格式混乱、兜圈子

## 两框架的解决方案

| | Deep Agents | Claude Code SDK |
|--|------------|----------------|
| 触发时机 | 工具输出>20K token / 上下文>85% | 上下文达~95-98% |
| 大输出处理 | 写入文件系统+路径引用 | MCP 输出限制 25K |
| 历史压缩 | LLM 摘要+完整消息存文件 | 自动摘要+保留最近消息 |
| 锚点机制 | 无 | CLAUDE.md（不受压缩影响） |
| 压缩信号 | 无明确信号 | compact_boundary 消息 |

## 运行

```bash
python langchain_context.py    # 观察三层渐进式压缩
python claude_context.py       # 观察自动压缩和 compact_boundary
```
