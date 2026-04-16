"""
04_planning/langchain_planning.py
=================================
LangChain Deep Agents 规划系统演示

学习要点：
1. write_todos 内置规划工具的自动使用
2. 任务状态流转：pending → in_progress → completed
3. TodoListMiddleware 的设计限制（禁止并行调用）
4. Todos + Task 协作的完整工作流
5. LangSmith Studio 进度可视化

Harness 层：L3 执行编排层

与 Claude Code SDK 的核心差异：
- Deep Agents: 内置 write_todos 工具，自动规划和跟踪
- Claude Code SDK: 无内置规划工具，需要 system_prompt 引导
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from deepagents import create_deep_agent
from utils.config import get_anthropic_key
from utils.logger import print_section, console


# ============================================================
# 第一步：理解 write_todos 工具
# ============================================================
# write_todos 是 Deep Agents 的内置规划工具：
#
# 1. Agent 自动在复杂任务前调用 write_todos 创建计划
# 2. 每个 todo 有状态：pending | in_progress | completed
# 3. Agent 每完成一步就更新状态
# 4. TodoListMiddleware 确保每次只能调用一次 write_todos（防并行）
#
# 使用时机：
# - 1-2 步简单任务 → 不使用 write_todos，直接执行
# - 3+ 步复杂任务 → 自动使用 write_todos 规划


def demo_auto_planning():
    """演示 Agent 自动使用 write_todos 规划"""
    print_section("Demo 1：自动规划（write_todos）")

    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-5-20250929",
        tools=[],
        system_prompt=(
            "你是一个项目管理助手。收到复杂任务时：\n"
            "1. 先用 write_todos 创建详细的任务计划\n"
            "2. 按计划逐步执行，每完成一步更新状态\n"
            "3. 全部完成后汇总报告\n"
            "用中文回答。"
        ),
    )

    console.print("\n[dim]发送: 帮我设计一个 Agent 任务市场的技术方案[/dim]")
    console.print("[dim]预期: Agent 先 write_todos 创建计划，然后逐步执行[/dim]\n")

    result = agent.invoke({
        "messages": [
            {"role": "user", "content": (
                "帮我设计一个 Agent 任务市场的技术方案，需要包含：\n"
                "1. 技术栈选型\n"
                "2. 数据库设计\n"
                "3. API 接口设计\n"
                "4. 前端页面规划\n"
                "5. 部署方案"
            )}
        ]
    })

    # 检查是否生成了 todos
    console.print(f"\n[green]Agent 回复:[/green] {result['messages'][-1].content[:600]}...")

    # 查看 todos 状态
    if "todos" in result:
        console.print("\n[bold]Todos 状态:[/bold]")
        for todo in result.get("todos", []):
            status_icon = {"pending": "⬜", "in_progress": "🔄", "completed": "✅"}.get(
                todo.get("status", "pending"), "❓"
            )
            console.print(f"  {status_icon} {todo.get('content', 'N/A')}")


# ============================================================
# 第二步：Todos + Task 协作工作流
# ============================================================

def demo_todos_with_tasks():
    """展示 Todos 和 Task（子Agent）的协作"""
    print_section("Demo 2：Todos + Task 协作工作流")

    console.print("""
[bold]write_todos + task() 的完美组合：[/bold]

  典型工作流：

  用户: "分析这个代码库并生成优化报告"
  ↓
  Agent 调用 write_todos:
  ┌────────────────────────────────────────┐
  │ ⬜ 1. 分析代码结构和依赖关系           │
  │ ⬜ 2. 识别性能瓶颈                     │
  │ ⬜ 3. 检查代码质量和安全性              │
  │ ⬜ 4. 撰写优化建议报告                 │
  └────────────────────────────────────────┘
  ↓
  Agent 开始执行：
  ┌────────────────────────────────────────┐
  │ 🔄 1. 分析代码结构 → task(researcher)   │
  │ ⬜ 2. 识别性能瓶颈                     │
  │ ⬜ 3. 检查代码质量                      │
  │ ⬜ 4. 撰写报告                          │
  └────────────────────────────────────────┘
  ↓
  researcher 子 Agent 返回分析结果
  ↓
  ┌────────────────────────────────────────┐
  │ ✅ 1. 分析代码结构（已完成）            │
  │ 🔄 2. 识别性能瓶颈 → task(analyzer)    │
  │ ⬜ 3. 检查代码质量                      │
  │ ⬜ 4. 撰写报告                          │
  └────────────────────────────────────────┘
  ↓
  ... 逐步完成所有任务 ...
  ↓
  ┌────────────────────────────────────────┐
  │ ✅ 1. 分析代码结构（已完成）            │
  │ ✅ 2. 识别性能瓶颈（已完成）            │
  │ ✅ 3. 检查代码质量（已完成）            │
  │ ✅ 4. 撰写报告（已完成）                │
  └────────────────────────────────────────┘

[bold]TodoListMiddleware 设计限制：[/bold]

  1. 每次模型调用只能调用一次 write_todos
     → 防止 Agent 并行修改多个任务状态导致混乱

  2. 工作流模式：
     计划 → 执行单个任务 → 更新状态 → 下一个任务
     → 确保有序推进，不跳步
    """)


# ============================================================
# 第三步：LangSmith 可视化
# ============================================================

def demo_langsmith_visualization():
    """LangSmith Studio 规划可视化"""
    print_section("Demo 3：LangSmith 规划可视化")

    console.print("""
[bold]LangSmith Studio 中的 Todos 可视化：[/bold]

  在 LangSmith Studio 中运行 Agent 时，todos 会：
  1. 实时显示在侧边栏
  2. 状态图标随执行更新
  3. 可以查看每个 todo 的创建和完成时间
  4. 支持回放和调试

  配置方式：
  1. 安装 LangSmith: pip install langsmith
  2. 设置 API Key: export LANGSMITH_API_KEY=...
  3. 运行 Agent（自动追踪）

[bold]对比 Claude Code SDK：[/bold]

  Claude Code SDK 没有内置规划可视化
  只能通过 CLI 日志观察 Agent 行为
  没有等效的调试工具
    """)


# ============================================================
# 运行所有演示
# ============================================================

if __name__ == "__main__":
    console.print("[bold]LangChain Deep Agents — 规划系统演示[/bold]\n")
    console.print("关键点：")
    console.print("  1. write_todos 内置规划工具（自动创建和跟踪）")
    console.print("  2. 状态流转：pending → in_progress → completed")
    console.print("  3. TodoListMiddleware 禁止并行调用")
    console.print("  4. Todos + Task 协作：规划 → 委派 → 跟踪\n")

    try:
        get_anthropic_key()
        demo_auto_planning()
    except ValueError as e:
        console.print(f"[red]{e}[/red]")

    # 概念演示无需 API
    demo_todos_with_tasks()
    demo_langsmith_visualization()
