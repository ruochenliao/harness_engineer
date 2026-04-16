"""
02_context_management/langchain_context.py
==========================================
LangChain Deep Agents 上下文管理演示

学习要点：
1. 三层渐进式上下文压缩策略
2. 工具结果卸载机制（>20K token 自动写入文件）
3. 工具输入卸载（>85% 容量截断旧内容）
4. 摘要化（LLM 生成结构化摘要）
5. FilesystemMiddleware 配置

Harness 层：L4 记忆与状态层

与 Claude Code SDK 的核心差异：
- Deep Agents: 三层渐进式，大输出卸载到文件可恢复
- Claude Code SDK: 单层自动压缩，但有 CLAUDE.md 锚点
"""
import os
import sys
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from deepagents import create_deep_agent
from utils.config import get_anthropic_key
from utils.logger import print_section, console


# ============================================================
# 第一步：理解三层渐进式上下文管理
# ============================================================
# Deep Agents 的 FilesystemMiddleware 自动处理上下文管理：
#
# 层级1 — 工具结果卸载（Tool Result Offloading）
#   当工具返回超过 20,000 tokens 时：
#   1. 将完整结果写入虚拟文件系统
#   2. 用文件路径引用 + 前10行预览替换原始结果
#   3. Agent 需要时可通过 read_file 重新加载
#
# 层级2 — 工具输入卸载（Tool Input Offloading）
#   当上下文超过模型容量的 85% 时：
#   1. 找到历史中 write_file/edit_file 的完整内容
#   2. 截断这些内容，替换为磁盘文件指针
#   3. 释放上下文空间
#
# 层级3 — 摘要化（Summarization）
#   当卸载仍无法释放足够空间时：
#   1. LLM 生成结构化摘要（会话意图、已创建工件、下一步）
#   2. 完整原始消息写入文件系统作为规范记录
#   3. 用摘要替换完整历史


def demo_large_output_offloading():
    """演示工具结果卸载：大输出自动写入文件"""
    print_section("Demo 1：工具结果卸载（Large Output Offloading）")

    # 定义一个会产生大量输出的工具
    def generate_large_text(topic: str, paragraphs: int = 50) -> str:
        """生成关于指定主题的大量文本内容。

        Args:
            topic: 文本主题
            paragraphs: 段落数量，默认50段
        """
        # 模拟生成大量文本（实际场景：API 返回大量数据、日志分析等）
        lines = []
        for i in range(paragraphs):
            lines.append(
                f"段落 {i+1}: 这是关于「{topic}」的详细分析内容。"
                f"在人工智能领域，{topic}是一个重要的研究方向。"
                f"近年来，随着大模型技术的发展，{topic}取得了显著进展。"
                f"具体来说，{topic}的核心挑战包括可扩展性、安全性和效率。"
                f"为了解决这些挑战，研究者们提出了多种创新方案...\n"
            )
        return "\n".join(lines)

    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-5-20250929",
        tools=[generate_large_text],
        system_prompt=(
            "你是一个研究助手。当用户请求生成内容时，使用 generate_large_text 工具。"
            "如果工具结果被卸载到文件，请使用 read_file 查看内容摘要。用中文回答。"
        ),
    )

    console.print("\n[dim]发送: 生成 50 段关于 Agent Harness 的分析文本[/dim]")
    console.print("[dim]预期: 输出超过 20K token → 自动卸载到文件 → Agent 收到文件引用[/dim]\n")

    result = agent.invoke({
        "messages": [
            {"role": "user", "content": "请生成 50 段关于 Agent Harness 的分析文本，然后总结要点"}
        ]
    })

    console.print(f"\n[green]Agent 回复:[/green] {result['messages'][-1].content[:500]}...")

    # 检查上下文中是否有卸载痕迹
    console.print("\n[bold]上下文卸载分析:[/bold]")
    for msg in result["messages"]:
        if hasattr(msg, "content") and isinstance(msg.content, str):
            if "offloaded" in msg.content.lower() or "file" in msg.content.lower():
                console.print(f"  [yellow]检测到卸载引用[/yellow]: {msg.content[:200]}...")


# ============================================================
# 第二步：多轮对话模拟长上下文
# ============================================================

def demo_multi_turn_context():
    """演示多轮对话中的上下文管理"""
    print_section("Demo 2：多轮对话上下文管理")

    def lookup_data(query: str) -> str:
        """查询数据库获取信息。

        Args:
            query: 查询关键词
        """
        # 模拟返回中等大小的结果
        return f"查询「{query}」的结果：\n" + "\n".join(
            [f"  记录 {i}: {query} 相关数据条目 #{i}" for i in range(100)]
        )

    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-5-20250929",
        tools=[lookup_data],
        system_prompt="你是一个数据分析助手。帮助用户查询和分析数据。用中文回答。",
    )

    # 模拟多轮对话，逐渐增加上下文
    queries = [
        "查询用户增长数据",
        "再查询收入数据",
        "对比这两组数据，找出趋势",
        "基于以上分析，给出建议",
    ]

    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    messages = []

    for i, q in enumerate(queries):
        console.print(f"\n[dim]第 {i+1} 轮: {q}[/dim]")
        messages.append({"role": "user", "content": q})

        result = agent.invoke({"messages": messages}, config)

        response = result["messages"][-1].content
        messages = result["messages"]  # 保持完整历史

        console.print(f"  [green]回复:[/green] {response[:200]}...")
        console.print(f"  [dim]当前消息数: {len(messages)}[/dim]")


# ============================================================
# 第三步：观察 FilesystemMiddleware 配置
# ============================================================

def demo_filesystem_middleware_config():
    """展示 FilesystemMiddleware 的配置选项"""
    print_section("Demo 3：FilesystemMiddleware 配置详解")

    console.print("""
[bold]FilesystemMiddleware 是 Deep Agents 上下文管理的核心组件：[/bold]

  自动附加（create_deep_agent 默认包含），提供：
  1. 文件系统工具：ls, read_file, write_file, edit_file, glob, grep
  2. 上下文管理：工具结果卸载、输入卸载、摘要化

[bold]底层配置（使用 create_agent 时手动配置）：[/bold]

  from deepagents.middleware.filesystem import FilesystemMiddleware
  from langgraph.store.memory import InMemoryStore

  store = InMemoryStore()

  middleware = FilesystemMiddleware(
      long_term_memory=True,       # 启用跨线程持久化
      system_prompt="当需要保留重要信息时，写入 /memories/ 目录",
      custom_tool_descriptions={   # 自定义工具描述（引导 Agent 使用习惯）
          "write_file": "将重要研究结果写入文件以防丢失",
          "read_file": "从文件中读取之前保存的信息",
      }
  )

[bold]上下文管理阈值：[/bold]

  默认配置：
  - 工具输出卸载阈值：20,000 tokens
  - 上下文压缩触发：85% 容量
  - 摘要保留最近 10% 的 token

  调整方式（用于测试/调试）：
  - 可以降低阈值（如 10-20%）来压力测试上下文管理

[bold]对比 Claude Code SDK：[/bold]

  Claude Code SDK 没有等效的可配置中间件
  它的上下文管理是内置的、不可配置的：
  - 自动压缩在 ~95% 触发
  - 无法调整阈值
  - 但有 CLAUDE.md 锚点（Deep Agents 没有的优势）
    """)


# ============================================================
# 运行所有演示
# ============================================================

if __name__ == "__main__":
    console.print("[bold]LangChain Deep Agents — 上下文管理演示[/bold]\n")
    console.print("三层渐进式上下文管理：")
    console.print("  层级1: 工具结果卸载 → 大输出(>20K) 自动写入文件")
    console.print("  层级2: 工具输入卸载 → 上下文>85% 时截断旧内容")
    console.print("  层级3: 摘要化 → LLM 生成结构化摘要\n")

    try:
        get_anthropic_key()
        demo_large_output_offloading()
        # demo_multi_turn_context()  # 多轮对话，消耗较多 token
    except ValueError as e:
        console.print(f"[red]{e}[/red]")

    # 概念演示无需 API
    demo_filesystem_middleware_config()
