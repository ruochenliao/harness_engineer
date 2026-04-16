"""
level_4_resilient/claude_resilient.py
======================================
Claude Code SDK 弹性 Agent 实战

学习目标：
1. 理解 6 种 permission_mode 的使用场景
2. 使用 max_budget_usd 控制成本
3. 使用 session resume 从断点恢复
4. 理解 Hooks 系统（PreToolUse/PostToolUse/Stop）

Harness 层：L6 约束与恢复层

与 Deep Agents 的核心差异：
- Deep Agents: per-tool 的 interrupt_on，手动处理中断
- Claude Code SDK: 全局 permission_mode + 自动分类器 + 预算/轮次硬限制
"""
import os
import sys
import anyio

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from claude_code_sdk import query, ClaudeCodeOptions
from utils.config import get_anthropic_key
from utils.logger import print_section, console


# ============================================================
# 第一步：6 种权限模式
# ============================================================

def demo_permission_modes():
    """概念演示：6 种权限模式"""
    print_section("Demo 1：6 种权限模式（概念演示）")

    console.print("""
    Claude Code SDK 的 6 种权限模式：

    ┌──────────────────┬────────────────────────────────────────┐
    │ 模式              │ 行为                                   │
    ├──────────────────┼────────────────────────────────────────┤
    │ default          │ 未预批准的工具触发审批回调                │
    │ acceptEdits      │ 自动批准文件编辑，其他仍需审批            │
    │ plan             │ 只输出计划，不执行任何工具                │
    │ dontAsk          │ 预批准的运行，其余自动拒绝                │
    │ auto             │ Sonnet 分类器自动评估每个操作             │
    │ bypassPermissions│ 跳过所有权限检查（CI/容器场景）           │
    └──────────────────┴────────────────────────────────────────┘

    三级权限体系：
    ┌──────────────────┬──────────────────────────────────┐
    │ 级别              │ 说明                              │
    ├──────────────────┼──────────────────────────────────┤
    │ Tier 1（自动）     │ 只读操作（Read, Glob, Grep）       │
    │ Tier 2（确认）     │ 状态修改（Edit, Write, Bash）      │
    │ Tier 3（阻止）     │ 高风险系统操作                     │
    └──────────────────┴──────────────────────────────────┘

    auto 模式的特殊设计：
    - 使用 Sonnet 作为独立分类器评估每个工具调用
    - 分类器看不到模型的文字说明——防止 Agent "说服"分类器
    - 只基于工具名+参数判断是否安全

    使用场景：
    - 开发调试: bypassPermissions（快速迭代）
    - 代码生成: acceptEdits（自动写文件，危险操作仍拦截）
    - 代码审查: plan（只分析不修改）
    - CI/CD: bypassPermissions + max_budget_usd
    - 生产环境: auto 或 default（最严格）
    """)


# ============================================================
# 第二步：预算控制
# ============================================================

async def demo_budget_control():
    """演示：max_budget_usd 预算控制"""
    print_section("Demo 2：预算控制")

    console.print("\n[dim]设置 max_budget_usd=0.05，限制 Agent 花费[/dim]\n")

    async for message in query(
        prompt="搜索 Agent Harness 的最新进展，写一份详细报告",
        options=ClaudeCodeOptions(
            system_prompt="你是研究助手。用中文回答。",
            allowed_tools=["WebSearch"],
            max_turns=10,
            max_budget_usd=0.05,  # 限制最多花费 $0.05
            permission_mode="bypassPermissions",
        )
    ):
        if message.type == "result":
            console.print(f"\n[green]结果:[/green]")
            if message.subtype == "success":
                console.print(message.result[:500] if message.result else "(无输出)")
            elif message.subtype == "error_max_budget_usd":
                # 触发预算限制！
                console.print("[red]>>> 预算用尽！Agent 被强制停止 <<<[/red]")

            console.print(f"\n[dim]轮次: {message.num_turns}[/dim]")
            console.print(f"[dim]花费: ${message.total_cost_usd:.4f}[/dim]")
            console.print(f"[dim]是否出错: {message.is_error}[/dim]")


# ============================================================
# 第三步：Session Resume（断点恢复）
# ============================================================

async def demo_session_resume():
    """演示：session resume 从断点恢复"""
    print_section("Demo 3：Session Resume 断点恢复")

    console.print("\n[dim]第一轮：Agent 执行一半被中断...[/dim]\n")

    session_id = None

    # 第一轮：给一个大任务，但限制轮次让它没做完
    async for message in query(
        prompt="分析 Python 的 asyncio 模块，列出所有核心 API 和使用场景",
        options=ClaudeCodeOptions(
            system_prompt="你是 Python 专家。用中文回答。",
            allowed_tools=["WebSearch", "Bash"],
            max_turns=2,  # 只允许 2 轮——大概率做不完
            permission_mode="bypassPermissions",
        )
    ):
        if message.type == "result":
            session_id = message.session_id
            console.print(f"  [dim]session_id: {session_id}[/dim]")
            if message.subtype == "error_max_turns":
                console.print("  [yellow]Agent 达到轮次限制，未完成[/yellow]")
            elif message.subtype == "success":
                console.print(f"  [green]结果:[/green] {(message.result or '')[:200]}...")

    if not session_id:
        console.print("[red]未获取到 session_id[/red]")
        return

    # 第二轮：使用 resume 继续之前的工作
    console.print(f"\n[dim]第二轮：使用 session resume 继续...[/dim]\n")

    async for message in query(
        prompt="请继续之前的分析工作",
        options=ClaudeCodeOptions(
            resume=session_id,  # 恢复之前的会话！
            max_turns=5,
            permission_mode="bypassPermissions",
        )
    ):
        if message.type == "result":
            if message.subtype == "success":
                console.print(f"[green]继续后的结果:[/green]")
                console.print((message.result or "(无)")[:500])
            console.print(f"\n[dim]总轮次: {message.num_turns}[/dim]")


# ============================================================
# 第四步：Hooks 系统（概念演示）
# ============================================================

def demo_hooks_concept():
    """概念演示：Claude Code SDK Hooks 系统"""
    print_section("Demo 4：Hooks 系统（概念演示）")

    console.print("""
    Claude Code SDK 的 Hooks 系统：

    Hooks 是在特定事件发生时执行的 shell 命令或脚本。
    配置在 .claude/settings.json 中：

    ```json
    {
      "hooks": {
        "PreToolUse": [
          {
            "matcher": "Bash",
            "command": "python validate_command.py"
          }
        ],
        "PostToolUse": [
          {
            "matcher": "Write",
            "command": "python audit_write.py"
          }
        ],
        "Stop": [
          {
            "command": "python verify_result.py"
          }
        ]
      }
    }
    ```

    Hook 类型：
    ┌──────────────┬─────────────────┬──────────────────────┐
    │ Hook          │ 触发时机          │ 用途                  │
    ├──────────────┼─────────────────┼──────────────────────┤
    │ PreToolUse   │ 工具执行前        │ 验证参数、阻止危险操作   │
    │ PostToolUse  │ 工具返回后        │ 审计日志、结果过滤      │
    │ PreCompact   │ 上下文压缩前      │ 归档重要信息           │
    │ Stop         │ Agent 完成       │ 验证最终结果           │
    │ SubagentStart│ 子Agent启动      │ 追踪子任务             │
    │ SubagentStop │ 子Agent结束      │ 审核子Agent输出        │
    └──────────────┴─────────────────┴──────────────────────┘

    PreToolUse Hook 的返回值：
    - {"behavior": "allow"}                → 允许执行
    - {"behavior": "deny", "message": "原因"} → 阻止执行
    - {"behavior": "allow", "updatedInput": {...}} → 修改参数后执行

    对比 Deep Agents：
    - Deep Agents 没有 Hooks 系统
    - Deep Agents 用 interrupt_on 实现类似的"执行前拦截"
    - Claude Code SDK 的 Hooks 更灵活（可执行任意 shell 命令）
    - 但 Hooks 配置在文件中，不如代码中配置灵活
    """)


# ============================================================
# 运行
# ============================================================

async def main():
    console.print("[bold]Level 4：弹性 Agent（Claude Code SDK）[/bold]\n")
    console.print("本实验演示 Claude Code SDK 的约束与恢复机制：")
    console.print("  1. 6 种 permission_mode")
    console.print("  2. max_budget_usd 预算控制")
    console.print("  3. session resume 断点恢复")
    console.print("  4. Hooks 系统\n")

    try:
        get_anthropic_key()
        demo_permission_modes()     # 概念演示（无需 API）
        demo_hooks_concept()        # 概念演示（无需 API）
        # await demo_budget_control()     # 需要 API
        # await demo_session_resume()     # 需要 API
    except ValueError as e:
        console.print(f"[red]{e}[/red]")


if __name__ == "__main__":
    anyio.run(main)
