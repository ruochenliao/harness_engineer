"""
01_tool_dispatch/claude_tools.py
=================================
Claude Code SDK 工具调度演示

学习要点：
1. Claude Code SDK 如何通过 allowedTools 白名单控制工具
2. 内置工具（Bash, Read, Write 等）的使用方式
3. 通过 MCP 协议扩展自定义工具
4. 权限模式对工具调度的影响

Harness 层：L2 工具系统层

与 Deep Agents 的核心差异：
- Deep Agents: 函数即工具，自由注册
- Claude Code SDK: 白名单选用内置工具 + MCP 扩展
"""
import os
import sys
import anyio

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from claude_code_sdk import query, ClaudeCodeOptions
from utils.config import get_anthropic_key
from utils.logger import print_section, console


# ============================================================
# 第一步：使用内置工具（白名单方式）
# ============================================================
# Claude Code SDK 不像 Deep Agents 那样自定义函数工具
# 它有一组内置工具，通过 allowed_tools 白名单选用：
#
# 内置工具列表：
# - Bash: 执行 shell 命令
# - Read: 读取文件
# - Write: 写入文件
# - Edit: 编辑文件
# - Glob: 文件模式匹配
# - Grep: 内容搜索
# - WebSearch: 网络搜索
# - WebFetch: 获取网页内容

async def demo_basic_tools():
    """演示基本工具白名单和调用"""
    print_section("Demo 1：内置工具白名单")

    console.print("\n[dim]发送: 请计算 2 的 10 次方[/dim]")
    console.print("[dim]允许工具: Bash（通过 shell 命令计算）[/dim]\n")

    # Claude Code SDK 的计算不是通过自定义函数
    # 而是通过 Bash 工具执行 python -c 或 echo 命令
    async for message in query(
        prompt="请计算 2 的 10 次方，用 python 命令计算",
        options=ClaudeCodeOptions(
            system_prompt="你是一个有用的助手。用中文回答。",
            allowed_tools=["Bash"],  # 只允许 Bash 工具
            max_turns=3,
            permission_mode="bypassPermissions",  # 跳过权限确认
        )
    ):
        if message.type == "assistant":
            # 显示 Agent 的思考和工具调用
            for block in message.message.get("content", []):
                if isinstance(block, dict):
                    if block.get("type") == "text":
                        console.print(f"  [cyan]思考:[/cyan] {block['text'][:200]}")
                    elif block.get("type") == "tool_use":
                        console.print(f"  [yellow]工具:[/yellow] {block['name']}({block.get('input', {})})")
        elif message.type == "result":
            if message.subtype == "success":
                console.print(f"\n[green]结果:[/green] {message.result}")
            console.print(f"[dim]耗时: {message.duration_ms:.0f}ms | 费用: ${message.total_cost_usd:.4f}[/dim]")


# ============================================================
# 第二步：多工具组合
# ============================================================

async def demo_multi_tools():
    """演示多工具组合使用"""
    print_section("Demo 2：多工具组合")

    console.print("\n[dim]发送: 写一个文件并读取验证[/dim]")
    console.print("[dim]允许工具: Bash, Read, Write[/dim]\n")

    async for message in query(
        prompt="写一个 /tmp/harness_test.txt 文件，内容是 'Hello Harness!'，然后读取它确认内容正确",
        options=ClaudeCodeOptions(
            system_prompt="你是一个文件管理助手。用中文回答。",
            allowed_tools=["Bash", "Read", "Write"],
            max_turns=5,
            permission_mode="bypassPermissions",
        )
    ):
        if message.type == "result" and message.subtype == "success":
            console.print(f"\n[green]结果:[/green] {message.result}")
            console.print(f"[dim]轮次: {message.num_turns} | 费用: ${message.total_cost_usd:.4f}[/dim]")


# ============================================================
# 第三步：工具权限模式对比
# ============================================================

async def demo_permission_modes():
    """演示不同权限模式对工具调度的影响"""
    print_section("Demo 3：权限模式对比")

    console.print("\n6 种权限模式：")
    console.print("  default         — 未覆盖的工具需要审批")
    console.print("  acceptEdits     — 自动批准文件编辑")
    console.print("  plan            — 仅输出计划，不执行任何工具")
    console.print("  dontAsk         — 预批准的运行，其余拒绝")
    console.print("  auto            — Sonnet 分类器自动审批/拒绝")
    console.print("  bypassPermissions — 跳过所有权限（CI 场景）")

    # plan 模式：Agent 只规划不执行
    console.print("\n[bold]plan 模式演示:[/bold]")
    async for message in query(
        prompt="分析 /tmp 目录下有哪些文件",
        options=ClaudeCodeOptions(
            system_prompt="你是一个系统管理助手。用中文回答。",
            allowed_tools=["Bash", "Read", "Glob"],
            max_turns=3,
            permission_mode="plan",  # 只规划不执行
        )
    ):
        if message.type == "result":
            console.print(f"  [green]计划输出:[/green] {message.result[:500] if message.result else '(无输出)'}")


# ============================================================
# 第四步：MCP 扩展工具（高级）
# ============================================================

async def demo_mcp_tools():
    """演示通过 MCP 协议扩展自定义工具"""
    print_section("Demo 4：MCP 扩展工具（概念演示）")

    console.print("\nClaude Code SDK 通过 MCP 协议扩展自定义工具：")
    console.print("""
    # MCP 服务器配置示例（需要实际的 MCP 服务器）
    options = ClaudeCodeOptions(
        mcp_servers={
            "my-tools": {
                "command": "python",
                "args": ["my_mcp_server.py"],
            },
            "slack": {
                "command": "npx",
                "args": ["-y", "@modelcontextprotocol/server-slack"],
                "env": {"SLACK_TOKEN": "..."}
            }
        },
        allowed_tools=["mcp__my-tools__calculate", "mcp__slack__send"],
    )
    """)

    console.print("[dim]MCP 是 Claude Code SDK 扩展工具的标准方式[/dim]")
    console.print("[dim]对比 Deep Agents：直接传 Python 函数更简单[/dim]")


# ============================================================
# 运行所有演示
# ============================================================

async def main():
    console.print("[bold]Claude Code SDK — 工具调度演示[/bold]\n")
    console.print("关键点：")
    console.print("  1. allowed_tools 白名单选用内置工具")
    console.print("  2. permission_mode 控制工具执行权限")
    console.print("  3. MCP 协议扩展自定义工具")
    console.print("  4. 三级权限体系（自动/确认/阻止）\n")

    try:
        get_anthropic_key()
        await demo_basic_tools()
        # await demo_multi_tools()
        # await demo_permission_modes()
        await demo_mcp_tools()  # 概念演示，无需 API
    except ValueError as e:
        console.print(f"[red]{e}[/red]")


if __name__ == "__main__":
    anyio.run(main)
