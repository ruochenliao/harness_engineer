# 02 上下文管理对比

## 学习目标
理解两个框架在 **L4 记忆与状态层** 中如何管理上下文：当对话越来越长、工具输出越来越大时，Harness 如何防止上下文窗口溢出。

## 核心差异

| | Deep Agents | Claude Code SDK |
|--|------------|----------------|
| 策略 | 三层渐进式压缩 | 自动压缩 + CLAUDE.md 锚点 |
| 触发时机 | 工具输出>20K / 上下文>85% / 摘要 | 上下文达 ~95-98% |
| 压缩方式 | 卸载到文件 + LLM 摘要 | 摘要较早历史 + 移除图片PDF |
| 信号 | 无明确信号 | `compact_boundary` 消息 |
| 锚点 | 无（摘要可能丢信息） | CLAUDE.md 不受压缩影响 |
| 恢复 | Agent 可 read_file 重新读取 | 无法恢复已压缩内容 |

## Deep Agents 三层渐进式

```
第一层：工具结果卸载（Tool Result Offloading）
  触发：工具输出 > 20,000 tokens
  动作：写入文件系统 → 替换为文件路径引用 + 前10行预览
  Agent 可随时 read_file 重新加载

第二层：工具输入卸载（Tool Input Offloading）
  触发：上下文 > 85% 容量
  动作：截断旧的 write_file/edit_file 内容 → 替换为磁盘指针

第三层：摘要化（Summarization）
  触发：卸载后仍不够
  动作：LLM 生成结构化摘要（意图 + 已创建工件 + 下一步）
        完整原始消息写入文件系统作为规范记录
```

## Claude Code SDK 自动压缩

```
触发：token 达到上下文窗口 ~95-98%
动作：自动摘要较早历史记录
保留：最近交换和关键决策
移除：图片和 PDF
信号：{ type: "system", subtype: "compact_boundary" }

锚点机制：
  CLAUDE.md 中的关键信息 → 每轮重新读取 → 不受压缩影响
  这是 Claude Code SDK 的独特优势
```

## 运行

```bash
python langchain_context.py    # Deep Agents：三层渐进式上下文管理
python claude_context.py       # Claude Code SDK：自动压缩 + 锚点
```
