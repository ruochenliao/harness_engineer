"""
03_sub_agents/langchain_subagents.py
====================================
LangChain Deep Agents 子 Agent 编排演示

学习要点：
1. 字典方式定义子 Agent（name, description, tools, model）
2. CompiledSubAgent 预编译方式
3. task() 工具调用子 Agent
4. 上下文隔离机制（子 Agent 不继承 messages）
5. 多专业子 Agent 协作模式

Harness 层：L3 执行编排层

与 Claude Code SDK 的核心差异：
- Deep Agents: Python 字典配置，灵活但需手动定义
- Claude Code SDK: Markdown 文件定义，声明式但不够灵活
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from deepagents import create_deep_agent
from utils.config import get_anthropic_key
from utils.logger import print_section, console


# ============================================================
# 第一步：字典方式定义子 Agent
# ============================================================
# 每个子 Agent 是一个字典，包含：
# - name: 唯一标识（主 Agent 通过名称调用）
# - description: 描述（帮助主 Agent 决定何时使用）
# - system_prompt: 子 Agent 的系统提示
# - tools: 子 Agent 可用的工具（可以和主 Agent 不同）
# - model: 可选，覆盖主 Agent 的模型


def demo_basic_subagent():
    """演示基本子 Agent 创建和调用"""
    print_section("Demo 1：基本子 Agent 配置与调用")

    def summarize_text(text: str) -> str:
        """生成文本摘要。

        Args:
            text: 需要摘要的文本内容
        """
        # 简单模拟：返回前200字 + 统计
        words = text.split()
        return f"摘要（共{len(words)}词）：{' '.join(words[:30])}..."

    # 定义一个研究型子 Agent
    researcher = {
        "name": "researcher",
        "description": "用于深度研究和信息收集的专业子Agent。当需要详细调查某个主题时使用。",
        "system_prompt": (
            "你是一位专业的研究员。你的任务是：\n"
            "1. 深入分析给定主题\n"
            "2. 整理关键信息\n"
            "3. 返回结构化的研究报告\n"
            "请用中文回答，报告不超过500字。"
        ),
        "tools": [summarize_text],  # 子 Agent 有自己的工具集
    }

    # 创建主 Agent，配置子 Agent
    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-5-20250929",
        tools=[],
        system_prompt=(
            "你是一个项目经理。当需要研究某个主题时，"
            "使用 task 工具委派给 researcher 子Agent。"
            "收到研究报告后，整理成简洁的执行摘要。用中文回答。"
        ),
        subagents=[researcher],
    )

    console.print("\n[dim]发送: 请研究一下 Agent Harness 的最新发展趋势[/dim]")
    console.print("[dim]预期: 主Agent → task(researcher) → 子Agent研究 → 返回摘要[/dim]\n")

    result = agent.invoke({
        "messages": [
            {"role": "user", "content": "请研究一下 Agent Harness 的最新发展趋势"}
        ]
    })

    console.print(f"\n[green]Agent 回复:[/green] {result['messages'][-1].content[:500]}...")


# ============================================================
# 第二步：多专业子 Agent 协作
# ============================================================

def demo_multi_subagents():
    """演示多个专业子 Agent 协作"""
    print_section("Demo 2：多专业子 Agent 协作")

    # 定义三个专业子 Agent
    subagents = [
        {
            "name": "data-collector",
            "description": "从各种来源收集原始数据和信息",
            "system_prompt": (
                "你是一个数据收集专家。你的任务是收集关于指定主题的全面数据。"
                "返回结构化的数据列表。保持简洁，不超过300字。用中文回答。"
            ),
            "tools": [],
        },
        {
            "name": "data-analyzer",
            "description": "分析收集到的数据，提取洞察和趋势",
            "system_prompt": (
                "你是一个数据分析专家。你的任务是：\n"
                "1. 分析提供的数据\n"
                "2. 识别关键趋势和模式\n"
                "3. 提出数据驱动的洞察\n"
                "保持简洁，不超过300字。用中文回答。"
            ),
            "tools": [],
        },
        {
            "name": "report-writer",
            "description": "根据分析结果撰写专业报告",
            "system_prompt": (
                "你是一个报告撰写专家。你的任务是：\n"
                "根据提供的分析结果，撰写一份专业的简短报告。\n"
                "格式：标题 → 摘要 → 关键发现 → 建议\n"
                "不超过500字。用中文回答。"
            ),
            "tools": [],
        },
    ]

    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-5-20250929",
        tools=[],
        system_prompt=(
            "你是一个项目协调者。处理用户请求时，按以下流程工作：\n"
            "1. 委派 data-collector 收集数据\n"
            "2. 将数据交给 data-analyzer 分析\n"
            "3. 将分析结果交给 report-writer 撰写报告\n"
            "4. 整合最终报告返回用户\n"
            "用中文回答。"
        ),
        subagents=subagents,
    )

    console.print("\n[dim]发送: 分析 2024-2025 年 AI Agent 框架的发展趋势[/dim]")
    console.print("[dim]预期: 主Agent → collector → analyzer → writer → 整合报告[/dim]\n")

    result = agent.invoke({
        "messages": [
            {"role": "user", "content": "分析 2024-2025 年 AI Agent 框架的发展趋势"}
        ]
    })

    console.print(f"\n[green]最终报告:[/green]\n{result['messages'][-1].content[:800]}...")


# ============================================================
# 第三步：上下文隔离机制详解
# ============================================================

def demo_context_isolation():
    """讲解子 Agent 的上下文隔离"""
    print_section("Demo 3：上下文隔离机制详解")

    console.print("""
[bold]子 Agent 的上下文隔离是 Harness 的关键设计：[/bold]

  当主 Agent 调用 task() 时：
  ┌─────────────────────────────────────────────┐
  │ 主 Agent 上下文                              │
  │ ┌─────────────────────────────────────────┐ │
  │ │ messages: [用户消息, Agent回复, ...]      │ │
  │ │ todos: [任务1, 任务2, ...]               │ │
  │ │ structured_response: {...}               │ │
  │ └─────────────────────────────────────────┘ │
  │                                             │
  │ task("researcher", "研究 Harness 趋势")      │
  │         ↓                                   │
  │ ┌─────────────────────────────────────────┐ │
  │ │ 子 Agent 上下文（全新、隔离的）          │ │
  │ │ messages: [task描述作为初始消息]          │ │
  │ │ todos: []  ← 不继承                     │ │
  │ │ structured_response: null ← 不继承      │ │
  │ └─────────────────────────────────────────┘ │
  │         ↓                                   │
  │ 子 Agent 返回单个摘要字符串                   │
  │         ↓                                   │
  │ 主 Agent 继续处理                             │
  └─────────────────────────────────────────────┘

[bold]优势：[/bold]
  1. 子 Agent 的大量中间过程不会弄乱主 Agent 上下文
  2. 多个子 Agent 可以并行执行，互不干扰
  3. 每个子 Agent 可以有不同的工具和配置
  4. 主 Agent 只收到精炼的结果，保持 Smart Zone

[bold]对比 Claude Code SDK：[/bold]
  Claude Code 也有上下文隔离：
  - 子 Agent 有独立上下文窗口
  - 父 Agent 仅收到摘要
  - 但不支持 sub-sub-agent（防递归）
  - Deep Agents 理论上支持递归子 Agent（需谨慎使用）
    """)


# ============================================================
# 第四步：CompiledSubAgent（高级）
# ============================================================

def demo_compiled_subagent():
    """展示 CompiledSubAgent 概念"""
    print_section("Demo 4：CompiledSubAgent（概念演示）")

    console.print("""
[bold]CompiledSubAgent — 预编译的 LangGraph 图作为子 Agent：[/bold]

  适用场景：需要完全自定义的子 Agent 工作流

  from deepagents import create_deep_agent, CompiledSubAgent

  # 创建一个自定义的 LangGraph 图
  custom_graph = create_agent(
      model=your_model,
      tools=specialized_tools,
      prompt="你是一个数据分析 Agent..."
  )

  # 包装为 CompiledSubAgent
  custom_subagent = CompiledSubAgent(
      name="data-analyzer",
      description="用于复杂数据分析的专业 Agent",
      runnable=custom_graph  # 必须包含 'messages' key
  )

  # 注册到主 Agent
  agent = create_deep_agent(subagents=[custom_subagent])

[bold]字典配置 vs CompiledSubAgent：[/bold]
  字典配置：简单、声明式、适合大多数场景
  CompiledSubAgent：完全自定义工作流、适合复杂场景
    """)


# ============================================================
# 运行所有演示
# ============================================================

if __name__ == "__main__":
    console.print("[bold]LangChain Deep Agents — 子 Agent 编排演示[/bold]\n")
    console.print("关键点：")
    console.print("  1. 字典方式定义子 Agent（name, description, tools）")
    console.print("  2. task() 工具调用子 Agent")
    console.print("  3. 上下文完全隔离（不继承 messages/todos）")
    console.print("  4. 多子 Agent 可并行协作\n")

    try:
        get_anthropic_key()
        demo_basic_subagent()
        # demo_multi_subagents()  # 消耗较多 token
    except ValueError as e:
        console.print(f"[red]{e}[/red]")

    # 概念演示无需 API
    demo_context_isolation()
    demo_compiled_subagent()
