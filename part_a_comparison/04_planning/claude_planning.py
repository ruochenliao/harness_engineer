"""
04_planning/claude_planning.py
==============================
Claude Code SDK 规划系统演示

学习要点：
1. plan 权限模式 — Agent 只规划不执行
2. system_prompt 引导结构化规划
3. 无内置规划工具的局限性和替代方案
4. CLAUDE.md 作为规划持久化载体

Harness 层：L3 执行编排层

与 Deep Agents 的核心差异：
- Deep Agents: 内置 write_todos，自动管理任务状态
- Claude Code SDK: 无内置规划工具，但有 plan 模式和 CLAUDE.md 持久化
"""
import os
import sys
import anyio

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from claude_code_sdk import query, ClaudeCodeOptions
from utils.config import get_anthropic_key
from utils.logger import print_section, console


# ============================================================
# 第一步：plan 权限模式
# ============================================================
# Claude Code SDK 的 plan 模式：
# - permission_mode="plan"
# - Agent 会分析任务、提出计划
# - 但不会实际执行任何工具
# - 适用于：先看计划再决定是否执行


async def demo_plan_mode():
    """演示 plan 权限模式"""
    print_section("Demo 1：plan 权限模式")

    console.print("\n[dim]使用 plan 模式：Agent 只规划不执行[/dim]\n")

    async for message in query(
        prompt=(
            "帮我设计一个 Agent 任务市场的技术方案，需要包含：\n"
            "1. 技术栈选型\n"
            "2. 数据库设计\n"
            "3. API 接口设计\n"
            "4. 前端页面规划\n"
            "5. 部署方案"
        ),
        options=ClaudeCodeOptions(
            system_prompt=(
                "你是一个技术架构师。请提供详细的技术方案。\n"
                "注意：你处于规划模式，只需要输出计划，不需要执行。"
            ),
            allowed_tools=["Bash", "Read", "Write"],
            max_turns=3,
            permission_mode="plan",  # 只规划不执行
        )
    ):
        if message.type == "result":
            console.print(f"\n[green]规划结果:[/green]\n{message.result[:800] if message.result else '(无输出)'}")
            console.print(f"\n[dim]轮次: {message.num_turns} | 费用: ${message.total_cost_usd:.4f}[/dim]")


# ============================================================
# 第二步：system_prompt 引导结构化规划
# ============================================================

async def demo_prompted_planning():
    """通过 system_prompt 引导 Agent 结构化规划"""
    print_section("Demo 2：system_prompt 引导规划")

    console.print("\n[dim]通过精心设计的 system_prompt 实现结构化规划[/dim]\n")

    # 通过 system_prompt 模拟 write_todos 的行为
    planning_prompt = """你是一个项目规划师。收到任何任务时，请严格按以下格式输出计划：

## 任务规划

### 步骤列表
- [ ] 步骤1: <描述>（预计复杂度：低/中/高）
- [ ] 步骤2: <描述>（预计复杂度：低/中/高）
...

### 依赖关系
步骤X 依赖 步骤Y

### 风险识别
- 风险1: <描述> | 缓解方案: <方案>

### 执行建议
先执行哪些步骤，为什么

请用中文回答。"""

    async for message in query(
        prompt="帮我实现一个带有评价系统的 Agent 任务市场",
        options=ClaudeCodeOptions(
            system_prompt=planning_prompt,
            allowed_tools=[],  # 不需要工具
            max_turns=1,
            permission_mode="plan",
        )
    ):
        if message.type == "result" and message.subtype == "success":
            console.print(f"\n[green]结构化计划:[/green]\n{message.result[:800] if message.result else '(无输出)'}")


# ============================================================
# 第三步：规划的局限性与替代方案
# ============================================================

async def demo_planning_limitations():
    """无内置规划工具的局限性"""
    print_section("Demo 3：规划局限性与替代方案")

    console.print("""
[bold]Claude Code SDK 没有内置规划工具的影响：[/bold]

  1. 无自动状态跟踪
     ┌─────────────────────────────────────┐
     │ Deep Agents:                        │
     │ ✅ 步骤1（自动标记为已完成）         │
     │ 🔄 步骤2（自动标记为进行中）         │
     │ ⬜ 步骤3（自动标记为待处理）         │
     │                                     │
     │ Claude Code SDK:                    │
     │ Agent 需要自己记住做到哪一步了       │
     │ 长任务中可能忘记或跳步               │
     └─────────────────────────────────────┘

  2. 无持久化进度
     - Deep Agents: todos 在 Agent 状态中持久化，重启不丢失
     - Claude Code SDK: 规划只在对话历史中，压缩后可能丢失

  3. 无可视化
     - Deep Agents: LangSmith Studio 实时显示进度
     - Claude Code SDK: 只能从 CLI 日志推断进度

[bold]替代方案：[/bold]

  1. CLAUDE.md 规划持久化
     将计划写入 CLAUDE.md → 每轮重读 → 不受压缩影响
     ┌─────────────────────────────────────┐
     │ # CLAUDE.md                         │
     │ ## 当前任务计划                      │
     │ - [x] 步骤1: 技术栈选型（已完成）    │
     │ - [ ] 步骤2: 数据库设计              │
     │ - [ ] 步骤3: API 设计               │
     └─────────────────────────────────────┘

  2. 文件系统规划
     让 Agent 将计划写入 plan.md → 每步更新 → 手动持久化

  3. 两阶段模式
     第一阶段: permission_mode="plan" → 用户审核计划
     第二阶段: permission_mode="acceptEdits" → 执行计划

  4. MCP 规划工具
     通过 MCP 协议扩展自定义的 todo 管理工具
    """)


# ============================================================
# 运行所有演示
# ============================================================

async def main():
    console.print("[bold]Claude Code SDK — 规划系统演示[/bold]\n")
    console.print("关键点：")
    console.print("  1. plan 模式：Agent 只规划不执行")
    console.print("  2. system_prompt 引导结构化规划")
    console.print("  3. 无内置规划工具 → CLAUDE.md/文件/MCP 替代")
    console.print("  4. 两阶段模式：先规划后执行\n")

    try:
        get_anthropic_key()
        await demo_plan_mode()
        # await demo_prompted_planning()
    except ValueError as e:
        console.print(f"[red]{e}[/red]")

    # 概念演示无需 API
    await demo_planning_limitations()


if __name__ == "__main__":
    anyio.run(main)
