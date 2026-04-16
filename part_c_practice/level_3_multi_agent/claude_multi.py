"""
level_3_multi_agent/claude_multi.py
====================================
Claude Code SDK 多 Agent 协作实战

学习目标：
1. 理解 Claude Code SDK 的子 Agent 定义方式（Markdown 文件）
2. 使用并发 query() 实例模拟多 Agent 协作
3. 通过文件系统共享中间结果
4. 对比 Deep Agents 的 task() 工具 vs Claude Code SDK 的并发实例

Harness 层：L3 执行编排层

与 Deep Agents 的核心差异：
- Deep Agents: task() 工具委派，主Agent控制流程，同一进程
- Claude Code SDK: 并发 query() 实例，各自独立执行，文件系统共享
"""
import os
import sys
import anyio

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from claude_code_sdk import query, ClaudeCodeOptions
from utils.config import get_anthropic_key
from utils.logger import print_section, console


# ============================================================
# 第一步：Claude Code SDK 子 Agent 定义方式
# ============================================================
# Claude Code SDK 的子 Agent 通过 Markdown 文件定义：
#
# 文件位置：.claude/agents/<name>.md
# 格式：YAML frontmatter + Markdown 指令
#
# 示例：
# ```yaml
# ---
# name: researcher
# description: Searches and collects information
# tools: WebSearch, WebFetch, Read
# model: sonnet
# maxTurns: 10
# permissionMode: dontAsk
# ---
# You are a research specialist...
# ```
#
# 内置子 Agent 类型：
# - Explore（快速代码搜索，用 Haiku 模型，只读工具）
# - Plan（规划研究，继承主模型，只读工具）
# - General-purpose（复杂任务，继承主模型，全部工具）

def demo_subagent_definition():
    """概念演示：Claude Code SDK 子 Agent 定义"""
    print_section("Demo 1：子 Agent 定义方式（概念演示）")

    console.print("""
    Claude Code SDK 的子 Agent 定义（Markdown 文件）：

    文件：.claude/agents/researcher.md
    ┌─────────────────────────────────────┐
    │ ---                                  │
    │ name: researcher                     │
    │ description: 搜索和收集研究信息        │
    │ tools: WebSearch, WebFetch, Read     │
    │ model: sonnet                        │
    │ maxTurns: 10                         │
    │ permissionMode: dontAsk              │
    │ memory: project                      │
    │ ---                                  │
    │                                      │
    │ 你是一个专业的研究员。请：              │
    │ 1. 搜索相关信息                       │
    │ 2. 验证信息可靠性                     │
    │ 3. 输出结构化研究笔记                  │
    └─────────────────────────────────────┘

    文件：.claude/agents/coder.md
    ┌─────────────────────────────────────┐
    │ ---                                  │
    │ name: coder                          │
    │ description: 编写高质量 Python 代码    │
    │ tools: Read, Write, Edit, Bash       │
    │ model: sonnet                        │
    │ maxTurns: 15                         │
    │ permissionMode: acceptEdits          │
    │ ---                                  │
    │                                      │
    │ 你是一个高级 Python 开发者...          │
    └─────────────────────────────────────┘

    文件：.claude/agents/reviewer.md
    ┌─────────────────────────────────────┐
    │ ---                                  │
    │ name: reviewer                       │
    │ description: 审查代码质量              │
    │ tools: Read, Grep, Glob             │
    │ model: sonnet                        │
    │ maxTurns: 5                          │
    │ permissionMode: plan                 │  ← 只分析不修改
    │ color: red                           │  ← 终端显示颜色
    │ ---                                  │
    │                                      │
    │ 你是代码审查员。检查安全性、正确性...    │
    └─────────────────────────────────────┘

    对比 Deep Agents 的子 Agent 定义：
    - Deep Agents：Python 字典，在代码中定义
    - Claude Code SDK：Markdown 文件，与代码分离
    - Deep Agents 更灵活（可动态生成），Claude Code SDK 更规范（文件化管理）
    """)


# ============================================================
# 第二步：并发 Agent 协作
# ============================================================

async def demo_concurrent_agents():
    """演示：并发 Agent 协作"""
    print_section("Demo 2：并发 Agent 协作")

    console.print("\n[dim]启动三个并发 Agent，通过文件系统共享结果[/dim]\n")

    # 在 Claude Code SDK 中，多 Agent 协作的方式是：
    # 1. 启动多个独立的 query() 实例
    # 2. 每个实例有不同的 system_prompt 和 allowed_tools
    # 3. 通过文件系统共享中间结果
    #
    # 这与 Deep Agents 的 task() 工具方式有本质不同：
    # - Deep Agents: 主 Agent → task("researcher", "搜索...") → 子 Agent 在主进程内执行
    # - Claude Code SDK: 独立启动多个 query()，各自执行，文件系统是唯一通信通道

    async def run_researcher():
        """研究员 Agent"""
        console.print("  [cyan]研究员启动...[/cyan]")
        result_text = ""
        async for msg in query(
            prompt="搜索 Python Web 框架对比（FastAPI vs Flask vs Django），把结果保存到 /tmp/research_result.txt",
            options=ClaudeCodeOptions(
                system_prompt="你是研究员。搜索信息并保存到指定文件。用中文。",
                allowed_tools=["WebSearch", "Write", "Bash"],
                max_turns=5,
                permission_mode="bypassPermissions",
            )
        ):
            if msg.type == "result" and msg.subtype == "success":
                result_text = msg.result or ""
                console.print(f"  [cyan]研究员完成[/cyan]: {result_text[:100]}...")
        return result_text

    async def run_coder():
        """编码员 Agent（等研究员完成后再读取研究结果）"""
        # 实际生产中，可以用文件监控或轮询等待研究员完成
        console.print("  [green]编码员启动...[/green]")
        result_text = ""
        async for msg in query(
            prompt=(
                "编写一个 FastAPI Hello World 示例，包含：\n"
                "1. GET / 返回欢迎消息\n"
                "2. GET /health 返回健康检查\n"
                "3. 完整的类型标注和注释\n"
                "把代码保存到 /tmp/app_code.py"
            ),
            options=ClaudeCodeOptions(
                system_prompt="你是 Python 开发者。编写高质量代码并保存到文件。",
                allowed_tools=["Write", "Bash"],
                max_turns=5,
                permission_mode="bypassPermissions",
            )
        ):
            if msg.type == "result" and msg.subtype == "success":
                result_text = msg.result or ""
                console.print(f"  [green]编码员完成[/green]: {result_text[:100]}...")
        return result_text

    async def run_reviewer():
        """审查员 Agent"""
        console.print("  [red]审查员启动...[/red]")
        result_text = ""
        async for msg in query(
            prompt="读取 /tmp/app_code.py，审查代码质量。检查安全性、规范性、可维护性。",
            options=ClaudeCodeOptions(
                system_prompt="你是代码审查员。严格审查代码质量。用中文输出审查报告。",
                allowed_tools=["Read", "Bash"],
                max_turns=5,
                permission_mode="bypassPermissions",
            )
        ):
            if msg.type == "result" and msg.subtype == "success":
                result_text = msg.result or ""
                console.print(f"  [red]审查员完成[/red]: {result_text[:100]}...")
        return result_text

    # 并发执行研究员和编码员，然后审查员审查结果
    console.print("\n[bold]阶段 1：研究员 + 编码员并行[/bold]")
    research_result, code_result = await anyio.create_task_group().__aenter__()
    # 简化版：顺序执行（实际可并发）
    research_result = await run_researcher()
    code_result = await run_coder()

    console.print("\n[bold]阶段 2：审查员审查[/bold]")
    review_result = await run_reviewer()

    console.print("\n[bold]最终结果汇总:[/bold]")
    console.print(f"  研究: {research_result[:200]}...")
    console.print(f"  代码: {code_result[:200]}...")
    console.print(f"  审查: {review_result[:200]}...")


# ============================================================
# 运行
# ============================================================

async def main():
    console.print("[bold]Level 3：多 Agent 协作（Claude Code SDK）[/bold]\n")
    console.print("本实验演示 Claude Code SDK 的多 Agent 协作方式：")
    console.print("  1. Markdown 文件定义子 Agent")
    console.print("  2. 并发 query() 实例独立执行")
    console.print("  3. 文件系统共享中间结果\n")

    try:
        get_anthropic_key()
        demo_subagent_definition()     # 概念演示（无需 API）
        # await demo_concurrent_agents()  # 需要 API
    except ValueError as e:
        console.print(f"[red]{e}[/red]")


if __name__ == "__main__":
    anyio.run(main)
