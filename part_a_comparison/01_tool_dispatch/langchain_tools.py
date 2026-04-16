"""
01_tool_dispatch/langchain_tools.py
===================================
LangChain Deep Agents 工具调度演示

学习要点：
1. 如何用 Python 函数定义工具（类型标注 + docstring）
2. 如何将工具注册到 Agent
3. Agent 如何自动调度工具
4. 内置工具（文件系统、规划）如何与自定义工具共存

Harness 层：L2 工具系统层
"""
import os
import sys
from typing import Literal

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from deepagents import create_deep_agent
from utils.config import get_anthropic_key, get_tavily_key
from utils.logger import print_section, console


# ============================================================
# 第一步：定义自定义工具
# ============================================================
# Deep Agents 的工具定义非常 Pythonic：
# - 函数名 = 工具名
# - docstring = 工具描述（LLM 用来理解工具用途）
# - 类型标注 = 参数 schema（LLM 用来生成正确参数）
# - 返回值 = 工具结果（直接返回给 LLM）

def calculate(expression: str) -> str:
    """计算数学表达式。支持基本运算如加减乘除、幂运算等。

    Args:
        expression: 数学表达式字符串，如 "2 ** 10" 或 "3.14 * 5 ** 2"
    """
    try:
        # 安全限制：只允许数字和基本运算符
        allowed = set("0123456789+-*/.() ")
        if not all(c in allowed for c in expression.replace("**", "")):
            return f"错误：不允许的字符。仅支持数字和 +-*/.()"
        result = eval(expression)
        return f"计算结果：{expression} = {result}"
    except Exception as e:
        return f"计算错误：{e}"


def get_current_time() -> str:
    """获取当前时间，格式为 YYYY-MM-DD HH:MM:SS"""
    from datetime import datetime
    now = datetime.now()
    return f"当前时间：{now.strftime('%Y-%m-%d %H:%M:%S')}"


def word_count(text: str) -> str:
    """统计文本的字数和字符数。

    Args:
        text: 要统计的文本内容
    """
    words = len(text.split())
    chars = len(text)
    return f"字数统计：{words} 个词，{chars} 个字符"


# ============================================================
# 第二步：创建 Agent 并注册工具
# ============================================================

def demo_basic_tools():
    """演示基本工具注册和调用"""
    print_section("Demo 1：基本工具注册与调用")

    # 只需要把函数放进 tools 列表，Agent 自动：
    # 1. 解析函数签名生成 JSON Schema
    # 2. 用 docstring 作为工具描述
    # 3. 在需要时自动调用对应工具
    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-5-20250929",
        tools=[calculate, get_current_time, word_count],
        system_prompt="你是一个有用的助手，可以进行计算、查看时间和统计文字。请用中文回答。",
    )

    console.print("\n[dim]发送: 请计算 2 的 10 次方，然后告诉我现在几点[/dim]")

    result = agent.invoke({
        "messages": [
            {"role": "user", "content": "请计算 2 的 10 次方，然后告诉我现在几点"}
        ]
    })

    console.print(f"\n[green]Agent 回复:[/green] {result['messages'][-1].content}")


# ============================================================
# 第三步：搜索工具（外部 API 集成）
# ============================================================

def demo_search_tool():
    """演示外部 API 工具"""
    print_section("Demo 2：外部 API 工具（Web 搜索）")

    from tavily import TavilyClient
    tavily = TavilyClient(api_key=get_tavily_key())

    # 复杂工具：带 Literal 类型约束的参数
    def web_search(
        query: str,
        max_results: int = 3,
        topic: Literal["general", "news"] = "general",
    ) -> str:
        """搜索互联网获取最新信息。

        Args:
            query: 搜索关键词
            max_results: 返回结果数量，默认 3
            topic: 搜索类型，general 为通用搜索，news 为新闻搜索
        """
        results = tavily.search(query, max_results=max_results, topic=topic)
        output = []
        for r in results.get("results", []):
            output.append(f"- [{r['title']}]({r['url']})\n  {r.get('content', '')[:200]}")
        return "\n".join(output) if output else "未找到相关结果"

    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-5-20250929",
        tools=[web_search, calculate],
        system_prompt="你是一个研究助手。使用搜索工具获取信息，用计算工具处理数字。请用中文回答。",
    )

    console.print("\n[dim]发送: 搜索一下 LangChain Deep Agents 最新版本是什么[/dim]")

    result = agent.invoke({
        "messages": [
            {"role": "user", "content": "搜索一下 LangChain Deep Agents 最新版本是什么"}
        ]
    })

    console.print(f"\n[green]Agent 回复:[/green] {result['messages'][-1].content}")


# ============================================================
# 第四步：观察内置工具
# ============================================================

def demo_builtin_tools():
    """演示 Deep Agents 的内置工具"""
    print_section("Demo 3：内置工具（文件系统）")

    # create_deep_agent 自动包含以下内置工具：
    # - write_todos: 规划工具
    # - ls, read_file, write_file, edit_file: 文件系统
    # - glob, grep: 搜索工具
    # - task: 子 Agent 工具
    #
    # 即使不传 tools=[]，Agent 也有这些能力

    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-5-20250929",
        tools=[],  # 不传自定义工具
        system_prompt="你是一个文件管理助手。请用中文回答。",
    )

    console.print("\n[dim]发送: 写一个 hello.txt 文件，内容是 Hello Harness[/dim]")

    result = agent.invoke({
        "messages": [
            {"role": "user", "content": "写一个 hello.txt 文件，内容是 'Hello Harness!'，然后读取它确认内容正确"}
        ]
    })

    console.print(f"\n[green]Agent 回复:[/green] {result['messages'][-1].content}")


# ============================================================
# 运行所有演示
# ============================================================

if __name__ == "__main__":
    console.print("[bold]LangChain Deep Agents — 工具调度演示[/bold]\n")
    console.print("关键点：")
    console.print("  1. 函数 + 类型标注 + docstring = 工具定义")
    console.print("  2. tools=[...] 列表注册")
    console.print("  3. Agent 自动选择和调用工具")
    console.print("  4. 内置工具（文件系统、规划）开箱即用\n")

    try:
        get_anthropic_key()  # 验证 API Key
        demo_basic_tools()
        # demo_search_tool()    # 需要 TAVILY_API_KEY
        # demo_builtin_tools()  # 会创建文件
    except ValueError as e:
        console.print(f"[red]{e}[/red]")
        console.print("\n[dim]提示：配置 API Key 后取消注释其他 demo 即可运行[/dim]")
