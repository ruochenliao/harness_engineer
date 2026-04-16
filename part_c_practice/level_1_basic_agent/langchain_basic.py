"""
level_1_basic_agent/langchain_basic.py
=======================================
LangChain Deep Agents 基础 Agent 实战

学习目标：
1. 从零创建一个带工具的 Agent
2. 理解 Agentic Loop（Agent 循环）的工作方式
3. 观察 Agent 如何自动选择和调用工具
4. 理解 Harness L2（工具系统层）在基础场景中的角色

Harness 层：L2 工具系统层

核心概念：
- create_deep_agent 做了什么？
  1. 注册你的自定义工具 + 内置工具（文件系统、规划、子Agent）
  2. 构建 system_prompt（包含工具描述）
  3. 创建 LangGraph 图（消息循环 + 工具调用节点）
  4. 返回编译后的可执行图
"""
import os
import sys
from typing import Literal

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from utils.config import get_anthropic_key, get_tavily_key
from utils.logger import print_section, console


# ============================================================
# 第一步：定义搜索工具
# ============================================================
# 在 Deep Agents 中，工具就是一个 Python 函数：
# - 函数名 → 工具名（LLM 看到的名字）
# - docstring → 工具描述（LLM 用来判断何时调用）
# - 类型标注 → 参数 Schema（LLM 用来生成正确的参数）
# - 返回值 → 工具结果（直接传回给 LLM 继续处理）
#
# 这是 Harness L2 层的核心：把外部能力（搜索 API）
# 包装成 LLM 可以理解和调用的接口。

def web_search(
    query: str,
    max_results: int = 3,
    topic: Literal["general", "news"] = "general",
) -> str:
    """搜索互联网获取最新信息。

    当用户询问需要最新数据或实时信息的问题时使用此工具。

    Args:
        query: 搜索关键词
        max_results: 返回结果数量，默认 3
        topic: 搜索类型，general 为通用搜索，news 为新闻搜索
    """
    from tavily import TavilyClient

    tavily = TavilyClient(api_key=get_tavily_key())
    results = tavily.search(query, max_results=max_results, topic=topic)

    output = []
    for r in results.get("results", []):
        title = r.get("title", "无标题")
        url = r.get("url", "")
        content = r.get("content", "")[:300]
        output.append(f"### {title}\n链接: {url}\n摘要: {content}\n")

    return "\n".join(output) if output else "未找到相关结果"


# ============================================================
# 第二步：创建 Agent
# ============================================================
# create_deep_agent 是 Harness 的入口。
# 它做的事情远不止"把工具传给 LLM"——它构建了完整的 Harness：
#
# 1. 工具系统（L2）：注册工具，生成 JSON Schema
# 2. 规划系统（L3）：自动添加 write_todos 工具
# 3. 文件系统（L4）：自动添加 ls/read/write/edit 等工具
# 4. 子 Agent（L3）：自动添加 task 工具
# 5. 上下文管理（L4）：自动处理大输出的卸载和摘要
#
# 即使只传了一个搜索工具，Agent 也拥有完整的 Harness 能力。

def demo_search_and_summarize():
    """演示：搜索 + 摘要 Agent"""
    print_section("实战：Web 搜索 + 摘要 Agent")

    from deepagents import create_deep_agent

    # 创建 Agent
    # - model: 使用 Claude Sonnet（平衡速度和能力）
    # - tools: 只传自定义搜索工具，内置工具自动添加
    # - system_prompt: 定义 Agent 的角色和行为边界（L1 信息边界层）
    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-5-20250929",
        tools=[web_search],
        system_prompt=(
            "你是一个研究助手。用户会提出研究问题，你需要：\n"
            "1. 使用搜索工具获取相关信息\n"
            "2. 分析和综合搜索结果\n"
            "3. 生成结构化的中文摘要报告\n"
            "\n"
            "报告格式：\n"
            "- 核心发现（3-5 个要点）\n"
            "- 详细分析\n"
            "- 信息来源\n"
        ),
    )

    # 发送任务
    task = "搜索 Agent Harness Engineering 的最新进展，总结主要框架和方法论"
    console.print(f"\n[dim]用户: {task}[/dim]\n")

    # invoke 触发 Agent 循环：
    # 1. LLM 读取用户消息和 system_prompt
    # 2. LLM 决定调用 web_search 工具
    # 3. Harness 执行 web_search，结果返回给 LLM
    # 4. LLM 可能再次搜索（多轮），也可能直接生成报告
    # 5. LLM 生成最终回复，循环结束
    result = agent.invoke({
        "messages": [{"role": "user", "content": task}]
    })

    # 提取最终回复
    response = result["messages"][-1].content
    console.print(f"[green]Agent 报告:[/green]\n{response}")

    # 观察 Agent 的行为轨迹
    console.print(f"\n[dim]总消息数: {len(result['messages'])}[/dim]")
    for i, msg in enumerate(result["messages"]):
        role = getattr(msg, "role", msg.get("role", "?")) if isinstance(msg, dict) else msg.type
        console.print(f"  [dim]消息 {i}: {role}[/dim]")


# ============================================================
# 第三步：多工具组合
# ============================================================
# 给 Agent 多个工具，观察它如何自动选择合适的工具。

def demo_multi_tool():
    """演示：多工具 Agent"""
    print_section("多工具组合：搜索 + 计算 + 时间")

    from deepagents import create_deep_agent

    def calculate(expression: str) -> str:
        """计算数学表达式，如 2**10、3.14*5**2 等。

        Args:
            expression: 数学表达式字符串
        """
        try:
            allowed = set("0123456789+-*/.() ")
            if not all(c in allowed for c in expression.replace("**", "")):
                return "错误：仅支持数字和基本运算符"
            return f"{expression} = {eval(expression)}"
        except Exception as e:
            return f"计算错误: {e}"

    def get_time() -> str:
        """获取当前日期和时间"""
        from datetime import datetime
        return datetime.now().strftime("当前时间: %Y-%m-%d %H:%M:%S")

    # 传入三个工具——Agent 会根据问题自动选择
    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-5-20250929",
        tools=[web_search, calculate, get_time],
        system_prompt="你是一个全能助手，可以搜索信息、做计算、查时间。用中文回答。",
    )

    task = "现在几点了？另外帮我算一下如果每天存 100 元，一年能存多少钱（365*100）"
    console.print(f"\n[dim]用户: {task}[/dim]\n")

    result = agent.invoke({
        "messages": [{"role": "user", "content": task}]
    })

    console.print(f"[green]Agent 回复:[/green]\n{result['messages'][-1].content}")


# ============================================================
# 运行
# ============================================================

if __name__ == "__main__":
    console.print("[bold]Level 1：基础 Agent（LangChain Deep Agents）[/bold]\n")
    console.print("本实验演示 Agent 的基本工作循环：")
    console.print("  用户输入 → LLM 选工具 → 执行工具 → 结果回 LLM → 生成回复\n")

    try:
        get_anthropic_key()
        get_tavily_key()
        demo_search_and_summarize()
        # demo_multi_tool()  # 取消注释运行多工具演示
    except ValueError as e:
        console.print(f"[red]{e}[/red]")
        console.print("\n[dim]请配置 .env 文件中的 API Key 后重试[/dim]")
