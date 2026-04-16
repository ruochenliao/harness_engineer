"""
level_2_context_aware/langchain_context.py
===========================================
LangChain Deep Agents 上下文管理实战

学习目标：
1. 理解 Deep Agents 三层渐进式上下文管理
2. 观察大输出如何被自动卸载到文件系统
3. 理解多轮对话中的上下文压缩行为
4. 学习 FilesystemMiddleware 的配置

Harness 层：L4 记忆与状态层

三层渐进式上下文管理：
  第一层：工具结果卸载（>20K token → 写文件 → 路径引用）
  第二层：工具输入卸载（>85% 容量 → 截断旧输入）
  第三层：摘要化（LLM 生成摘要 + 完整消息存文件系统）
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from utils.config import get_anthropic_key
from utils.logger import print_section, console


# ============================================================
# 第一步：理解上下文管理的必要性
# ============================================================
# 当 Agent 处理长任务时，上下文窗口会被填满：
#
# Smart Zone (0~40%): 推理聚焦、工具调用准确、代码质量高
# Dumb Zone  (>40%): 幻觉增多、兜圈子、格式混乱
#
# Harness 的上下文管理就是为了让 Agent 始终留在 Smart Zone。

def demo_large_output_eviction():
    """演示：大输出自动卸载"""
    print_section("Demo 1：大输出自动卸载（工具结果 > 20K token）")

    from deepagents import create_deep_agent

    # 定义一个会返回大量内容的工具
    def generate_large_report(topic: str) -> str:
        """生成关于指定主题的详细报告。

        Args:
            topic: 报告主题
        """
        # 模拟返回大量内容（超过 20K token 阈值）
        lines = []
        for i in range(500):
            lines.append(
                f"## 第 {i+1} 节：{topic} 的分析要点 {i+1}\n"
                f"这是关于 {topic} 的第 {i+1} 段详细分析内容。"
                f"包含大量的数据和发现，每段约 100 字。"
                f"{'详细分析内容 ' * 10}\n"
            )
        return "\n".join(lines)

    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-5-20250929",
        tools=[generate_large_report],
        system_prompt="你是一个分析师。调用工具获取报告，然后总结关键发现。用中文回答。",
    )

    console.print("\n[dim]发送一个会产生大输出的任务...[/dim]")
    console.print("[dim]工具将返回 ~500 段文本（远超 20K token）[/dim]")
    console.print("[dim]观察 Harness 如何自动处理：[/dim]")
    console.print("[dim]  → 大输出写入文件系统[/dim]")
    console.print("[dim]  → 替换为文件路径引用 + 前 10 行预览[/dim]")
    console.print("[dim]  → Agent 可按需读取完整内容[/dim]\n")

    result = agent.invoke({
        "messages": [
            {"role": "user", "content": "生成一份关于 AI Agent 的详细报告，然后总结前 5 个最重要的发现"}
        ]
    })

    console.print(f"\n[green]Agent 回复（摘要）:[/green]")
    response = result["messages"][-1].content
    console.print(response[:1000] + "..." if len(response) > 1000 else response)

    # 观察消息数量——多轮表示 Agent 额外读取了卸载的文件
    console.print(f"\n[dim]总消息数: {len(result['messages'])}[/dim]")


# ============================================================
# 第二步：多轮对话的上下文保持
# ============================================================

def demo_multi_turn_memory():
    """演示：多轮对话中的上下文管理"""
    print_section("Demo 2：多轮对话上下文保持")

    from deepagents import create_deep_agent
    from langgraph.checkpoint.memory import MemorySaver

    # 使用 checkpointer 保持对话状态
    # 这样多次 invoke 可以延续之前的对话
    checkpointer = MemorySaver()

    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-5-20250929",
        tools=[],
        system_prompt="你是一个记忆力很好的助手。记住用户告诉你的所有信息。用中文回答。",
        checkpointer=checkpointer,
    )

    # 同一个 thread_id = 同一个对话
    config = {"configurable": {"thread_id": "context-demo"}}

    # 第一轮：给信息
    console.print("\n[dim]第一轮: 我叫小明，今年 25 岁[/dim]")
    result = agent.invoke(
        {"messages": [{"role": "user", "content": "我叫小明，今年 25 岁，是一个 Python 开发者"}]},
        config=config,
    )
    console.print(f"  [green]Agent:[/green] {result['messages'][-1].content[:200]}")

    # 第二轮：测试记忆
    console.print("\n[dim]第二轮: 我叫什么名字？[/dim]")
    result = agent.invoke(
        {"messages": [{"role": "user", "content": "我叫什么名字？我多大了？"}]},
        config=config,
    )
    console.print(f"  [green]Agent:[/green] {result['messages'][-1].content[:200]}")

    # 第三轮：累积更多信息
    console.print("\n[dim]第三轮: 我最近在学 Harness Engineering[/dim]")
    result = agent.invoke(
        {"messages": [{"role": "user", "content": "我最近在学 Harness Engineering，目标是掌握 Agent 开发"}]},
        config=config,
    )
    console.print(f"  [green]Agent:[/green] {result['messages'][-1].content[:200]}")

    # 第四轮：综合记忆测试
    console.print("\n[dim]第四轮: 总结你知道的关于我的信息[/dim]")
    result = agent.invoke(
        {"messages": [{"role": "user", "content": "请总结你知道的关于我的所有信息"}]},
        config=config,
    )
    console.print(f"  [green]Agent:[/green] {result['messages'][-1].content}")


# ============================================================
# 第三步：理解压缩行为（概念演示）
# ============================================================

def demo_context_compression_concept():
    """概念演示：上下文压缩的工作原理"""
    print_section("Demo 3：上下文压缩原理（概念演示）")

    console.print("""
    Deep Agents 的三层渐进式上下文管理：

    ┌─────────────────────────────────────────────────┐
    │  上下文窗口（如 200K tokens）                      │
    │                                                   │
    │  [系统提示] [工具定义] [对话历史...] [最新消息]      │
    │                                                   │
    │  当使用量达到 85% 时触发管理：                       │
    │                                                   │
    │  第一层：卸载大工具结果                              │
    │    工具返回 50K 文本 → 写入 /context/tool_001.txt  │
    │    替换为："结果已保存到 /context/tool_001.txt，     │
    │            前 10 行预览：..."                       │
    │                                                   │
    │  第二层：截断旧工具输入                              │
    │    3 轮前的 write_file 内容 → 替换为文件指针        │
    │                                                   │
    │  第三层：摘要化                                     │
    │    LLM 生成摘要：                                  │
    │    {                                              │
    │      "intent": "用户要求分析代码库",                 │
    │      "artifacts": ["report.md", "analysis.py"],   │
    │      "next_steps": ["完成第 3 节分析"]               │
    │    }                                              │
    │    完整消息存入 /context/history_backup.json        │
    └─────────────────────────────────────────────────┘

    关键设计思想：
    - 不是丢弃信息，而是分层存储
    - Agent 可以随时用 read_file 读取卸载的内容
    - 摘要保留了"意图"和"状态"，丢弃了"细节"
    - 细节仍可从文件系统恢复
    """)


# ============================================================
# 运行
# ============================================================

if __name__ == "__main__":
    console.print("[bold]Level 2：上下文感知 Agent（LangChain Deep Agents）[/bold]\n")
    console.print("本实验演示 Harness 如何管理上下文，保持 Agent 在 Smart Zone\n")

    try:
        get_anthropic_key()
        demo_context_compression_concept()  # 概念演示（无需 API）
        # demo_large_output_eviction()      # 需要 API
        # demo_multi_turn_memory()          # 需要 API
    except ValueError as e:
        console.print(f"[red]{e}[/red]")
