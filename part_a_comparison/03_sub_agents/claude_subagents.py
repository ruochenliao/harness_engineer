"""
03_sub_agents/claude_subagents.py
=================================
Claude Code SDK 子 Agent 编排演示

学习要点：
1. Markdown 文件定义子 Agent（.claude/agents/*.md）
2. 内置子 Agent 类型（Explore, Plan, General-purpose）
3. 并发 query() 实现多 Agent 协作
4. 子 Agent 配置字段详解
5. 安全约束：不支持 sub-sub-agent

Harness 层：L3 执行编排层

与 Deep Agents 的核心差异：
- Deep Agents: Python 字典/代码配置，运行时动态创建
- Claude Code SDK: Markdown 文件声明式定义，内置类型开箱即用
"""
import os
import sys
import anyio

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from claude_code_sdk import query, ClaudeCodeOptions
from utils.config import get_anthropic_key
from utils.logger import print_section, console


# ============================================================
# 第一步：内置子 Agent 类型
# ============================================================
# Claude Code SDK 提供三种开箱即用的子 Agent 类型：
#
# 1. Explore（探索型）
#    - 模型：Haiku（轻量快速）
#    - 工具：只读（Read, Glob, Grep）
#    - 用途：快速代码搜索和信息收集
#
# 2. Plan（规划型）
#    - 模型：继承父 Agent
#    - 工具：只读
#    - 用途：分析代码库、制定实施计划
#
# 3. General-purpose（通用型）
#    - 模型：继承父 Agent
#    - 工具：全部
#    - 用途：复杂多步骤任务


async def demo_builtin_types():
    """演示内置子 Agent 类型"""
    print_section("Demo 1：内置子 Agent 类型")

    console.print("""
[bold]Claude Code SDK 的三种内置子 Agent：[/bold]

  ┌─────────────────────────────────────────────────┐
  │ Explore（探索型）                                │
  │   模型: Haiku（快速、低成本）                    │
  │   工具: Read, Glob, Grep（只读）                 │
  │   用途: "帮我找到处理用户认证的代码"              │
  │   特点: 速度快、成本低、不会修改任何文件          │
  ├─────────────────────────────────────────────────┤
  │ Plan（规划型）                                   │
  │   模型: 继承父 Agent                             │
  │   工具: Read, Glob, Grep（只读）                 │
  │   用途: "分析这个项目的架构，制定重构计划"        │
  │   特点: 能力强但只读，适合需要深度思考的规划      │
  ├─────────────────────────────────────────────────┤
  │ General-purpose（通用型）                        │
  │   模型: 继承父 Agent                             │
  │   工具: 全部                                     │
  │   用途: "实现这个新功能并编写测试"                │
  │   特点: 全能型，适合需要实际操作的复杂任务        │
  └─────────────────────────────────────────────────┘
    """)


# ============================================================
# 第二步：Markdown 文件定义子 Agent
# ============================================================

async def demo_markdown_definition():
    """展示 Markdown 文件定义子 Agent"""
    print_section("Demo 2：Markdown 文件定义子 Agent")

    console.print("""
[bold]子 Agent 定义文件放在 .claude/agents/ 目录下：[/bold]

  项目结构：
  .claude/
  └── agents/
      ├── code-reviewer.md     ← 代码审查 Agent
      ├── test-writer.md       ← 测试编写 Agent
      └── security-auditor.md  ← 安全审计 Agent

[bold]示例 — .claude/agents/code-reviewer.md：[/bold]

  ---
  name: code-reviewer
  description: Reviews code changes for quality, bugs, and best practices
  tools: Read, Glob, Grep, Bash
  model: sonnet
  maxTurns: 10
  permissionMode: dontAsk
  memory: project
  color: green
  ---

  You are an expert code reviewer. When reviewing code:

  1. Check for bugs and logic errors
  2. Verify error handling is comprehensive
  3. Ensure code follows project conventions
  4. Look for security vulnerabilities
  5. Suggest performance improvements

  Format your review as:
  - Summary (1-2 sentences)
  - Issues found (with severity: Critical/Major/Minor)
  - Suggestions for improvement

[bold]完整配置字段：[/bold]

  | 字段 | 说明 |
  |------|------|
  | name | 唯一标识名称 |
  | description | 描述（帮助父 Agent 选择） |
  | tools | 允许的工具列表 |
  | disallowedTools | 禁止的工具 |
  | model | 模型（sonnet/haiku/继承） |
  | permissionMode | 权限模式 |
  | maxTurns | 最大轮次 |
  | memory | 记忆范围（user/project/local） |
  | background | 是否后台运行 |
  | effort | 推理深度（low/medium/high/max） |
  | isolation | 隔离级别（"worktree"） |
  | hooks | 钩子配置 |
  | color | 终端显示颜色 |
  | initialPrompt | 初始提示 |
  | skills | 技能列表 |
  | mcpServers | MCP 服务器配置 |
    """)


# ============================================================
# 第三步：并发多 Agent 协作
# ============================================================

async def demo_concurrent_agents():
    """演示并发多 Agent 协作"""
    print_section("Demo 3：并发多 Agent 协作")

    console.print("\n[dim]使用多个独立 query() 实现并发协作[/dim]\n")

    async def run_agent(name: str, prompt: str) -> str:
        """运行单个 Agent 并收集结果"""
        result_text = ""
        async for message in query(
            prompt=prompt,
            options=ClaudeCodeOptions(
                system_prompt=f"你是一个{name}。用中文简洁回答，不超过200字。",
                allowed_tools=["Read", "Glob", "Grep"],
                max_turns=3,
                permission_mode="bypassPermissions",
            )
        ):
            if message.type == "result" and message.subtype == "success":
                result_text = message.result or ""
        return result_text

    # 并发运行多个 Agent
    console.print("[dim]并发启动三个 Agent...[/dim]")

    results = await anyio.create_task_group()  # 概念示意

    # 实际并发写法：
    console.print("""
  # 使用 asyncio.gather 并发运行多个 Agent
  import asyncio

  results = await asyncio.gather(
      run_agent("代码审查员", "审查 main.py 的代码质量"),
      run_agent("测试工程师", "为 main.py 编写单元测试"),
      run_agent("安全审计员", "检查 main.py 的安全漏洞"),
  )

  reviewer_result, tester_result, auditor_result = results
    """)

    console.print("[dim]对比 Deep Agents：Deep Agents 通过 task() 内部并行执行[/dim]")
    console.print("[dim]Claude Code SDK 需要外部编排并发[/dim]")


# ============================================================
# 第四步：安全约束
# ============================================================

async def demo_safety_constraints():
    """子 Agent 安全约束"""
    print_section("Demo 4：子 Agent 安全约束")

    console.print("""
[bold]Claude Code SDK 的子 Agent 安全设计：[/bold]

  1. 不支持 sub-sub-agent（防递归）
     ┌────────────────────────────────────┐
     │ 父 Agent → 子 Agent → ✗ 孙 Agent  │
     │                                    │
     │ 子 Agent 不能再生成子 Agent         │
     │ 防止无限递归和资源耗尽              │
     └────────────────────────────────────┘

  2. 独立上下文窗口
     子 Agent 的工作不会弄乱父 Agent 的上下文
     父 Agent 仅收到最终摘要

  3. 权限继承与限制
     子 Agent 可以有更严格的权限（但不能更宽松）
     permissionMode: dontAsk → 子 Agent 不会中断父流程

  4. 工具限制
     可以通过 tools/disallowedTools 精确控制
     例如：只给 Read 不给 Write，确保子 Agent 不修改文件

[bold]对比 Deep Agents：[/bold]
  Deep Agents 理论上支持递归子 Agent（子Agent可以有子Agent）
  这提供了更大的灵活性，但也带来风险
  需要通过中间件和资源限制来防止滥用
    """)


# ============================================================
# 运行所有演示
# ============================================================

async def main():
    console.print("[bold]Claude Code SDK — 子 Agent 编排演示[/bold]\n")
    console.print("关键点：")
    console.print("  1. 三种内置类型：Explore/Plan/General-purpose")
    console.print("  2. Markdown 文件声明式定义（.claude/agents/）")
    console.print("  3. 并发 query() 实现多 Agent 协作")
    console.print("  4. 安全：不支持 sub-sub-agent\n")

    # 所有演示都是概念展示，无需 API
    await demo_builtin_types()
    await demo_markdown_definition()
    await demo_concurrent_agents()
    await demo_safety_constraints()


if __name__ == "__main__":
    anyio.run(main)
