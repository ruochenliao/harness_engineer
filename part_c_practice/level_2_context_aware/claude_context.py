"""
level_2_context_aware/claude_context.py
========================================
Claude Code SDK 上下文管理实战

学习目标：
1. 理解 Claude Code SDK 的自动压缩机制
2. 监听 compact_boundary 消息
3. 理解 CLAUDE.md 锚点机制（不受压缩影响）
4. 利用文件系统存储中间结果

Harness 层：L4 记忆与状态层

与 Deep Agents 的核心差异：
- Deep Agents：三层渐进式（卸载→截断→摘要），主动管理
- Claude Code SDK：自动压缩（~95%触发），CLAUDE.md 锚点被动保护
"""
import os
import sys
import anyio

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from claude_code_sdk import query, ClaudeCodeOptions
from utils.config import get_anthropic_key
from utils.logger import print_section, console


# ============================================================
# 第一步：理解 Claude Code SDK 的压缩机制
# ============================================================
# Claude Code SDK 的上下文管理与 Deep Agents 有根本不同：
#
# Deep Agents: "分层存储" — 大输出写文件，可随时回读
# Claude Code SDK: "压缩重置" — 达到阈值时自动摘要，不可回读原始内容
#
# Claude Code SDK 的压缩时机：
# - token 使用达到上下文窗口的 ~95-98%
# - 系统发出 compact_boundary 消息
# - 较早的消息被 LLM 摘要
# - 图片和 PDF 被移除
# - 最近的交换和关键决策被保留
#
# 关键防线：CLAUDE.md
# - 存放在项目根目录的特殊文件
# - 每轮都会被重新读取
# - 不受压缩影响——永远存在于上下文中
# - 适合存放：项目规范、关键约束、必须记住的指令

async def demo_long_task_with_compression():
    """演示：长任务中的上下文压缩"""
    print_section("Demo 1：长任务上下文压缩")

    # 给 Agent 一个需要多步骤的长任务
    # 观察消息流中是否出现 compact_boundary
    task = (
        "请帮我做以下研究任务：\n"
        "1. 搜索 'Agent Harness Engineering' 相关内容\n"
        "2. 搜索 'LangChain Deep Agents architecture'\n"
        "3. 搜索 'Claude Code SDK features'\n"
        "4. 综合所有搜索结果，写一份对比分析报告\n"
        "5. 报告要求至少 500 字"
    )
    console.print(f"\n[dim]用户: {task[:100]}...[/dim]\n")

    turn_count = 0
    compact_detected = False

    async for message in query(
        prompt=task,
        options=ClaudeCodeOptions(
            system_prompt="你是一个研究助手。用中文回答。",
            allowed_tools=["WebSearch", "WebFetch", "Bash"],
            max_turns=10,
            permission_mode="bypassPermissions",
        )
    ):
        if message.type == "system":
            if hasattr(message, "subtype") and message.subtype == "compact_boundary":
                # ============================================================
                # 关键：compact_boundary 消息
                # ============================================================
                # 当你看到这个消息，说明 Harness 刚刚压缩了上下文：
                # - 之前的消息被摘要了
                # - 图片/PDF 被移除
                # - 仅保留最近的交换
                compact_detected = True
                console.print("  [red bold]>>> 检测到 compact_boundary！上下文已压缩 <<<[/red bold]")
            elif hasattr(message, "subtype") and message.subtype == "init":
                console.print(f"  [dim]初始化 | 模型: {getattr(message, 'model', '?')}[/dim]")

        elif message.type == "assistant":
            turn_count += 1
            content = message.message.get("content", [])
            for block in content:
                if isinstance(block, dict):
                    if block.get("type") == "tool_use":
                        console.print(f"  [yellow]轮次 {turn_count} | 工具:[/yellow] {block['name']}")

        elif message.type == "result":
            console.print(f"\n[green]最终报告:[/green]")
            if message.subtype == "success":
                result_text = message.result or "(无输出)"
                console.print(result_text[:1000] + ("..." if len(result_text) > 1000 else ""))
            console.print(f"\n[dim]轮次: {message.num_turns} | 费用: ${message.total_cost_usd:.4f}[/dim]")

    if compact_detected:
        console.print("\n[yellow]注意：本次对话触发了上下文压缩[/yellow]")
        console.print("[yellow]较早的搜索结果被摘要，可能丢失细节[/yellow]")
    else:
        console.print("\n[dim]本次对话未触发压缩（上下文未达阈值）[/dim]")


# ============================================================
# 第二步：CLAUDE.md 锚点机制（概念演示）
# ============================================================

def demo_claude_md_concept():
    """概念演示：CLAUDE.md 锚点如何对抗压缩"""
    print_section("Demo 2：CLAUDE.md 锚点机制（概念演示）")

    console.print("""
    Claude Code SDK 的独特防压缩机制：CLAUDE.md

    ┌─────────────────────────────────────────────────┐
    │  上下文窗口                                       │
    │                                                   │
    │  [CLAUDE.md 内容] ← 每轮重新读取，永远存在         │
    │  [系统提示]                                        │
    │  [摘要后的历史]  ← 压缩后只剩摘要                   │
    │  [最近消息]      ← 保留完整                        │
    └─────────────────────────────────────────────────┘

    CLAUDE.md 示例内容：
    ```markdown
    # 项目规范
    - 使用 FastAPI + PostgreSQL
    - 所有 API 必须有速率限制
    - 代码风格：Black formatter

    # 当前任务
    - 正在重构认证模块
    - 关键约束：不能破坏现有 API 兼容性

    # Agent 指令
    - 每次修改前先运行测试
    - commit 消息使用 conventional commits 格式
    ```

    关键特性：
    - 即使对话历史被完全压缩，CLAUDE.md 内容仍然存在
    - 适合存放：项目规范、编码约定、关键约束、当前任务状态
    - 相当于 Agent 的"长期记忆"或"工作手册"

    对比 Deep Agents：
    - Deep Agents 没有类似的锚点机制
    - Deep Agents 通过 Skills 系统（SKILL.md）实现部分类似功能
    - 但 Skills 不像 CLAUDE.md 那样自动每轮重读

    环境变量控制压缩时机：
    - CLAUDE_AUTOCOMPACT_PCT_OVERRIDE=50  # 50% 时就触发压缩
    - 默认是 ~95%，设低可以更积极地压缩（适合长任务）
    """)


# ============================================================
# 第三步：利用文件系统存储中间结果
# ============================================================

async def demo_file_based_memory():
    """演示：用文件系统作为 Agent 的外部记忆"""
    print_section("Demo 3：文件系统作为外部记忆")

    console.print("\n[dim]让 Agent 把中间结果存到文件，避免上下文膨胀[/dim]\n")

    task = (
        "请按以下步骤工作：\n"
        "1. 搜索 'LangChain Deep Agents' 的信息，把结果保存到 /tmp/research_1.txt\n"
        "2. 搜索 'Claude Code SDK' 的信息，把结果保存到 /tmp/research_2.txt\n"
        "3. 读取两个文件，写一份对比报告保存到 /tmp/comparison.md\n"
        "4. 输出报告的摘要"
    )

    async for message in query(
        prompt=task,
        options=ClaudeCodeOptions(
            system_prompt="你是研究助手。把中间结果存文件，减少上下文占用。用中文。",
            allowed_tools=["WebSearch", "Bash", "Read", "Write"],
            max_turns=10,
            permission_mode="bypassPermissions",
        )
    ):
        if message.type == "assistant":
            for block in message.message.get("content", []):
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    console.print(f"  [yellow]工具:[/yellow] {block['name']}")
        elif message.type == "result" and message.subtype == "success":
            console.print(f"\n[green]报告摘要:[/green]\n{message.result}")


# ============================================================
# 运行
# ============================================================

async def main():
    console.print("[bold]Level 2：上下文感知 Agent（Claude Code SDK）[/bold]\n")
    console.print("本实验演示 Claude Code SDK 如何管理上下文：")
    console.print("  1. 自动压缩（~95% 触发）")
    console.print("  2. CLAUDE.md 锚点（不受压缩影响）")
    console.print("  3. 文件系统作为外部记忆\n")

    try:
        get_anthropic_key()
        demo_claude_md_concept()          # 概念演示（无需 API）
        # await demo_long_task_with_compression()  # 需要 API
        # await demo_file_based_memory()   # 需要 API
    except ValueError as e:
        console.print(f"[red]{e}[/red]")


if __name__ == "__main__":
    anyio.run(main)
