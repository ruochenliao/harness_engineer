"""
level_1_basic_agent/claude_basic.py
====================================
Claude Code SDK 基础 Agent 实战

学习目标：
1. 使用 Claude Code SDK 创建基础 Agent
2. 理解消息流（async for）的处理方式
3. 对比 Deep Agents 的同步 invoke vs Claude Code SDK 的异步流

Harness 层：L2 工具系统层

与 Deep Agents 的核心差异：
- Deep Agents：自定义函数注册工具 → agent.invoke()
- Claude Code SDK：白名单选用内置工具 → async for msg in query()
"""
import os
import sys
import anyio

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from claude_code_sdk import query, ClaudeCodeOptions
from utils.config import get_anthropic_key
from utils.logger import print_section, console


# ============================================================
# 第一步：使用 Claude Code SDK 的搜索能力
# ============================================================
# Claude Code SDK 与 Deep Agents 最大的不同：
#
# Deep Agents: 你定义工具函数 → 传给 Agent → Agent 调用你的函数
# Claude Code SDK: 内置工具已经存在 → 你通过白名单选用 → Agent 调用内置实现
#
# 内置工具列表：
#   Bash        — 执行 shell 命令
#   Read        — 读取文件
#   Write       — 写入文件
#   Edit        — 编辑文件
#   Glob        — 文件模式匹配
#   Grep        — 内容搜索
#   WebSearch   — 网络搜索
#   WebFetch    — 获取网页内容
#
# 这意味着"搜索"功能不需要你写代码——直接开启 WebSearch 即可。

async def demo_search_and_summarize():
    """演示：搜索 + 摘要 Agent"""
    print_section("实战：Web 搜索 + 摘要 Agent（Claude Code SDK）")

    task = "搜索 Agent Harness Engineering 的最新进展，总结主要框架和方法论"
    console.print(f"\n[dim]用户: {task}[/dim]\n")

    # query() 是 Claude Code SDK 的核心入口
    # 它返回一个异步迭代器，你可以实时观察 Agent 的行为
    #
    # 关键参数：
    # - prompt: 用户输入（不是 messages 列表，而是直接的字符串）
    # - system_prompt: 系统提示（L1 信息边界层）
    # - allowed_tools: 工具白名单（L2 工具系统层）
    # - max_turns: 最大轮次（L6 约束恢复层——防止无限循环）
    # - permission_mode: 权限模式（L6 约束恢复层）
    async for message in query(
        prompt=task,
        options=ClaudeCodeOptions(
            system_prompt=(
                "你是一个研究助手。请：\n"
                "1. 搜索相关信息\n"
                "2. 综合分析结果\n"
                "3. 生成结构化的中文摘要\n"
            ),
            allowed_tools=["WebSearch", "WebFetch"],  # 只开放搜索相关工具
            max_turns=5,                              # 限制最多 5 轮工具调用
            permission_mode="bypassPermissions",      # 跳过权限确认（学习用）
        )
    ):
        # ============================================================
        # 第二步：处理消息流
        # ============================================================
        # Claude Code SDK 的消息类型：
        #
        # type="system"    — 系统消息（初始化、压缩边界等）
        # type="assistant" — Agent 的思考和工具调用
        # type="user"      — 工具执行结果（Harness 自动生成）
        # type="result"    — 最终结果
        #
        # 对比 Deep Agents：
        # - Deep Agents 的 invoke() 是同步的，执行完返回全部结果
        # - Claude Code SDK 的 query() 是异步流，可以实时观察每一步

        if message.type == "system":
            # 系统初始化消息，包含可用工具列表和模型信息
            if hasattr(message, "tools"):
                console.print(f"  [dim]系统初始化 | 工具: {message.tools}[/dim]")

        elif message.type == "assistant":
            # Agent 的回复（可能包含文字思考和工具调用）
            content = message.message.get("content", [])
            for block in content:
                if isinstance(block, dict):
                    if block.get("type") == "text":
                        text = block["text"][:200]
                        console.print(f"  [cyan]思考:[/cyan] {text}...")
                    elif block.get("type") == "tool_use":
                        tool_name = block.get("name", "?")
                        tool_input = str(block.get("input", {}))[:100]
                        console.print(f"  [yellow]工具调用:[/yellow] {tool_name}({tool_input})")

        elif message.type == "result":
            # 最终结果
            console.print(f"\n[green]Agent 报告:[/green]")
            if message.subtype == "success":
                console.print(message.result or "(无文本输出)")
            else:
                console.print(f"[red]错误: {message.subtype}[/red]")

            # Claude Code SDK 提供的额外指标
            console.print(f"\n[dim]统计信息:[/dim]")
            console.print(f"  [dim]轮次: {message.num_turns}[/dim]")
            console.print(f"  [dim]耗时: {message.duration_ms:.0f}ms[/dim]")
            console.print(f"  [dim]费用: ${message.total_cost_usd:.4f}[/dim]")


# ============================================================
# 第三步：多工具组合
# ============================================================

async def demo_multi_tool():
    """演示：多工具 Agent"""
    print_section("多工具组合：搜索 + 命令行计算")

    # 在 Claude Code SDK 中，"计算"通过 Bash 工具实现
    # （Agent 会执行 python -c "print(365*100)" 这样的命令）
    # 这与 Deep Agents 的自定义 calculate 函数不同
    task = "现在几点了？另外帮我算一下如果每天存 100 元，一年能存多少钱"
    console.print(f"\n[dim]用户: {task}[/dim]\n")

    async for message in query(
        prompt=task,
        options=ClaudeCodeOptions(
            system_prompt="你是一个全能助手。用中文回答。",
            allowed_tools=["Bash", "WebSearch"],  # Bash 可以执行计算和查时间
            max_turns=5,
            permission_mode="bypassPermissions",
        )
    ):
        if message.type == "assistant":
            for block in message.message.get("content", []):
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    console.print(f"  [yellow]工具:[/yellow] {block['name']}")
        elif message.type == "result" and message.subtype == "success":
            console.print(f"\n[green]Agent 回复:[/green]\n{message.result}")


# ============================================================
# 运行
# ============================================================

async def main():
    console.print("[bold]Level 1：基础 Agent（Claude Code SDK）[/bold]\n")
    console.print("本实验演示 Claude Code SDK 的 Agent 基本循环：")
    console.print("  prompt → query() → async for messages → result\n")
    console.print("对比 Deep Agents：")
    console.print("  - 工具来源：内置白名单 vs 自定义函数")
    console.print("  - 调用方式：异步流 vs 同步 invoke")
    console.print("  - 结果获取：逐条消息 vs 一次性返回\n")

    try:
        get_anthropic_key()
        await demo_search_and_summarize()
        # await demo_multi_tool()  # 取消注释运行多工具演示
    except ValueError as e:
        console.print(f"[red]{e}[/red]")
        console.print("\n[dim]请配置 .env 文件中的 API Key 后重试[/dim]")


if __name__ == "__main__":
    anyio.run(main)
