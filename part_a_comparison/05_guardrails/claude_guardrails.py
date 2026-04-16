"""
05_guardrails/claude_guardrails.py
==================================
Claude Code SDK 约束与恢复演示

学习要点：
1. 6种权限模式详解（default/acceptEdits/plan/dontAsk/auto/bypassPermissions）
2. 三级工具权限体系（Tier 1/2/3）
3. max_budget_usd 预算控制
4. Hooks 系统（PreToolUse/PostToolUse/Stop）
5. 安全分类器（auto 模式的 Sonnet 分类器）

Harness 层：L6 约束与恢复层

与 Deep Agents 的核心差异：
- Deep Agents: 可编程的 per-tool 中断 + edit 能力
- Claude Code SDK: 成熟的模式化权限 + Hooks + 预算 + 分类器
"""
import os
import sys
import anyio

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from claude_code_sdk import query, ClaudeCodeOptions
from utils.config import get_anthropic_key
from utils.logger import print_section, console


# ============================================================
# 第一步：6种权限模式
# ============================================================

async def demo_permission_modes():
    """详解 6 种权限模式"""
    print_section("Demo 1：6种权限模式详解")

    console.print("""
[bold]Claude Code SDK 的权限模式决定了工具调用的审批策略：[/bold]

  ┌─────────────────────────────────────────────────────────┐
  │ default         最安全                                   │
  │   未预批准的工具 → 触发审批回调                          │
  │   适用：交互式使用，人工审核每一步                      │
  ├─────────────────────────────────────────────────────────┤
  │ acceptEdits     常用                                     │
  │   自动批准文件编辑（Write, Edit）                        │
  │   其他工具仍需审批                                      │
  │   适用：日常开发，信任文件操作                          │
  ├─────────────────────────────────────────────────────────┤
  │ plan            只读                                     │
  │   不执行任何工具，仅输出计划                            │
  │   适用：先看计划再决定是否执行                          │
  ├─────────────────────────────────────────────────────────┤
  │ dontAsk         半自动                                   │
  │   预批准的工具自动运行，其余静默拒绝                    │
  │   适用：子 Agent、无人值守的特定任务                    │
  ├─────────────────────────────────────────────────────────┤
  │ auto            智能                                     │
  │   Sonnet 分类器自动审批或拒绝（仅 TS SDK）              │
  │   分类器看不到模型的文字说明 → 防止"说服"               │
  │   适用：希望自动化但保持安全                            │
  ├─────────────────────────────────────────────────────────┤
  │ bypassPermissions  最宽松                                │
  │   跳过所有权限检查                                      │
  │   适用：CI/CD、容器环境、完全信任的场景                 │
  └─────────────────────────────────────────────────────────┘
    """)

    # 演示 bypassPermissions 模式
    console.print("\n[bold]bypassPermissions 模式演示：[/bold]")

    async for message in query(
        prompt="运行 echo 'Hello from bypassed mode'",
        options=ClaudeCodeOptions(
            system_prompt="你是一个助手。用中文回答。",
            allowed_tools=["Bash"],
            max_turns=2,
            permission_mode="bypassPermissions",
        )
    ):
        if message.type == "result" and message.subtype == "success":
            console.print(f"  [green]结果:[/green] {message.result}")
            console.print(f"  [dim]费用: ${message.total_cost_usd:.4f}[/dim]")


# ============================================================
# 第二步：三级工具权限体系
# ============================================================

async def demo_tier_system():
    """详解三级工具权限"""
    print_section("Demo 2：三级工具权限体系")

    console.print("""
[bold]Claude Code SDK 的三级工具权限：[/bold]

  ┌─────────────────────────────────────────────────────┐
  │ Tier 1 — 自动执行（只读操作）                       │
  │                                                     │
  │ Read, Glob, Grep, ls                                │
  │ → 不修改任何状态                                    │
  │ → 所有权限模式下自动执行                            │
  ├─────────────────────────────────────────────────────┤
  │ Tier 2 — 需确认（状态修改）                         │
  │                                                     │
  │ Write, Edit, Bash                                   │
  │ → 会修改文件或执行命令                              │
  │ → default 模式：需人工确认                          │
  │ → acceptEdits 模式：Write/Edit 自动，Bash 需确认    │
  │ → auto 模式：Sonnet 分类器评估                      │
  │                                                     │
  │ ⚠ auto 模式的分类器设计：                            │
  │   分类器只看到工具名和参数                          │
  │   看不到模型的文字解释                              │
  │   → 防止模型"说服"分类器批准危险操作                │
  ├─────────────────────────────────────────────────────┤
  │ Tier 3 — 阻止（高风险系统操作）                     │
  │                                                     │
  │ 系统级操作（如修改 /etc、删除系统文件等）            │
  │ → 默认阻止，需要显式允许                            │
  │ → 即使 bypassPermissions 也可能被拦截               │
  └─────────────────────────────────────────────────────┘

[bold]工具作用域（精细化控制）：[/bold]

  allowed_tools 支持作用域语法：
  - "Bash(npm:*)"      → 只允许 npm 相关命令
  - "Bash(git:*)"      → 只允许 git 相关命令
  - "Write(/tmp/*)"    → 只允许写入 /tmp 目录

[bold]对比 Deep Agents：[/bold]
  Deep Agents 没有分级体系
  所有工具统一通过 interrupt_on 控制
  但有 edit 决策（可以修改参数后执行），这是 Claude Code SDK 没有的
    """)


# ============================================================
# 第三步：预算控制
# ============================================================

async def demo_budget_control():
    """演示 max_budget_usd 预算控制"""
    print_section("Demo 3：预算控制（max_budget_usd）")

    console.print("\n[dim]设置预算上限 $0.10，防止 Agent 过度消耗[/dim]\n")

    async for message in query(
        prompt="简单介绍一下 Python",
        options=ClaudeCodeOptions(
            system_prompt="你是一个助手。用中文简洁回答。",
            allowed_tools=[],
            max_turns=1,
            max_budget_usd=0.10,  # 预算上限 $0.10
        )
    ):
        if message.type == "result":
            if message.subtype == "error_max_budget_usd":
                console.print("[red]>>> 预算超限！Agent 被强制停止 <<<[/red]")
            elif message.subtype == "success":
                console.print(f"[green]结果:[/green] {message.result[:300] if message.result else '(无输出)'}")
            console.print(f"[dim]实际费用: ${message.total_cost_usd:.4f} / 预算: $0.10[/dim]")

    console.print("""
[bold]预算控制的价值：[/bold]
  - 防止 Agent 在循环中无限消耗
  - 生产环境的成本保障
  - Deep Agents 没有等效的内置预算控制
    """)


# ============================================================
# 第四步：Hooks 系统
# ============================================================

async def demo_hooks_system():
    """展示 Hooks 系统"""
    print_section("Demo 4：Hooks 系统（概念演示）")

    console.print("""
[bold]Claude Code SDK 的 Hooks 系统 — 工具生命周期钩子：[/bold]

  ┌────────────────────────────────────────────────────────┐
  │ Hook              触发时机          用途               │
  ├────────────────────────────────────────────────────────┤
  │ PreToolUse        工具执行前        验证/阻止/修改     │
  │ PostToolUse       工具执行后        审计/日志/通知     │
  │ PreCompact        上下文压缩前      归档重要信息       │
  │ Stop              Agent 完成时      验证最终结果       │
  │ SubagentStart     子Agent启动时     初始化/记录       │
  │ SubagentStop      子Agent完成时     收集/汇总         │
  └────────────────────────────────────────────────────────┘

[bold]Hooks 配置示例：[/bold]

  # settings.json 或 .claude/settings.json
  {
    "hooks": {
      "PreToolUse": [
        {
          "matcher": "Bash",
          "hooks": [
            {
              "type": "command",
              "command": "python validate_bash.py"
            }
          ]
        }
      ],
      "PostToolUse": [
        {
          "matcher": "*",
          "hooks": [
            {
              "type": "command",
              "command": "python audit_log.py"
            }
          ]
        }
      ],
      "Stop": [
        {
          "hooks": [
            {
              "type": "command",
              "command": "python validate_result.py"
            }
          ]
        }
      ]
    }
  }

[bold]Hook 返回值控制：[/bold]
  PreToolUse 可以返回：
  - {"behavior": "allow"}             → 允许执行
  - {"behavior": "deny", "message": "原因"}  → 阻止执行
  - {"behavior": "allow", "updatedInput": {...}}  → 修改参数后执行

[bold]对比 Deep Agents：[/bold]
  Deep Agents 没有 Hooks 系统
  替代方案：
  1. interrupt_on（人工确认，非自动化）
  2. 自定义 Backend 策略钩子（文件操作级别）
  3. 中间件（更底层的拦截能力）
    """)


# ============================================================
# 运行所有演示
# ============================================================

async def main():
    console.print("[bold]Claude Code SDK — 约束与恢复演示[/bold]\n")
    console.print("关键点：")
    console.print("  1. 6种权限模式（从最严到最宽）")
    console.print("  2. 三级工具权限（自动/确认/阻止）")
    console.print("  3. max_budget_usd 预算控制")
    console.print("  4. Hooks 系统（工具生命周期钩子）\n")

    try:
        get_anthropic_key()
        await demo_permission_modes()
        await demo_budget_control()
    except ValueError as e:
        console.print(f"[red]{e}[/red]")

    # 概念演示无需 API
    await demo_tier_system()
    await demo_hooks_system()


if __name__ == "__main__":
    anyio.run(main)
