"""
level_4_resilient/langchain_resilient.py
=========================================
LangChain Deep Agents 弹性 Agent 实战

学习目标：
1. 配置 interrupt_on 拦截危险操作
2. 使用 checkpointer 保存和恢复状态
3. 处理中断：approve / reject / edit
4. 理解 Harness L6（约束与恢复层）的工作方式

Harness 层：L6 约束与恢复层

核心概念：
- interrupt_on: 定义哪些工具调用需要人工审批
- checkpointer: 保存 Agent 状态，中断后可恢复
- 决策类型: approve（批准）、reject（拒绝）、edit（修改参数后执行）
"""
import os
import sys
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from utils.config import get_anthropic_key
from utils.logger import print_section, console


# ============================================================
# 第一步：配置中断策略（interrupt_on）
# ============================================================
# interrupt_on 是 Deep Agents Harness 的 L6 层核心机制：
# 当 Agent 要调用某个工具时，Harness 拦截并暂停执行，
# 等待人工决策后再继续。
#
# 三种配置方式：
# - True: 完全中断（默认允许 approve/reject/edit）
# - False: 不中断（自动执行）
# - {"allowed_decisions": ["approve", "reject"]}: 自定义允许的决策

def demo_interrupt_on():
    """演示：interrupt_on 中断策略"""
    print_section("Demo 1：interrupt_on 中断策略")

    from deepagents import create_deep_agent
    from langgraph.checkpoint.memory import MemorySaver
    from langgraph.types import Command

    # checkpointer 是 HITL 的前提——保存 Agent 状态
    # 没有 checkpointer，中断后无法恢复执行
    checkpointer = MemorySaver()

    # 定义一些有风险级别的工具
    def read_file(path: str) -> str:
        """读取文件内容。

        Args:
            path: 文件路径
        """
        try:
            with open(path) as f:
                return f.read()[:1000]
        except Exception as e:
            return f"读取失败: {e}"

    def write_file(path: str, content: str) -> str:
        """写入文件内容。

        Args:
            path: 文件路径
            content: 要写入的内容
        """
        with open(path, "w") as f:
            f.write(content)
        return f"已写入 {path}"

    def delete_file(path: str) -> str:
        """删除文件。

        Args:
            path: 要删除的文件路径
        """
        os.remove(path)
        return f"已删除 {path}"

    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-5-20250929",
        tools=[read_file, write_file, delete_file],
        system_prompt="你是文件管理助手。按用户要求操作文件。用中文回答。",
        # ============================================================
        # interrupt_on 配置：
        # - read_file: 不中断（只读操作，安全）
        # - write_file: 中断，允许审批或编辑参数
        # - delete_file: 中断，只允许审批或拒绝（不允许编辑）
        # ============================================================
        interrupt_on={
            "read_file": False,                                         # 安全：自动执行
            "write_file": True,                                         # 中等风险：可审批/编辑/拒绝
            "delete_file": {"allowed_decisions": ["approve", "reject"]}, # 高风险：只能审批或拒绝
        },
        checkpointer=checkpointer,
    )

    # 固定 thread_id——中断恢复必须用同一个 thread_id
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}

    # 触发中断
    console.print("\n[dim]发送: 创建一个测试文件 /tmp/test_harness.txt[/dim]")
    result = agent.invoke(
        {"messages": [{"role": "user", "content": "创建一个 /tmp/test_harness.txt 文件，内容是 Hello"}]},
        config=config,
    )

    # 检查是否触发中断
    if result.get("__interrupt__"):
        interrupts = result["__interrupt__"]
        console.print("\n[yellow]>>> Agent 被中断！需要人工决策 <<<[/yellow]")

        for interrupt in interrupts:
            action_requests = interrupt.value.get("action_requests", [])
            for req in action_requests:
                console.print(f"  工具: {req.get('name', '?')}")
                console.print(f"  参数: {req.get('args', {})}")

        # 模拟人工决策：批准写入操作
        console.print("\n[green]人工决策: approve（批准）[/green]")
        decisions = [{"type": "approve"}]

        # 恢复执行
        result = agent.invoke(
            Command(resume={"decisions": decisions}),
            config=config,
        )
        console.print(f"\n[green]恢复后结果:[/green] {result['messages'][-1].content}")
    else:
        console.print(f"\n[green]结果:[/green] {result['messages'][-1].content}")


# ============================================================
# 第二步：错误恢复与重试
# ============================================================

def demo_error_recovery():
    """演示：工具执行失败时的恢复"""
    print_section("Demo 2：错误恢复")

    from deepagents import create_deep_agent

    call_count = 0

    def unreliable_api(query: str) -> str:
        """调用一个不稳定的 API。

        Args:
            query: 查询内容
        """
        nonlocal call_count
        call_count += 1
        # 模拟前两次失败，第三次成功
        if call_count <= 2:
            raise Exception(f"API 超时（第 {call_count} 次尝试）")
        return f"API 返回: 关于 '{query}' 的结果"

    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-5-20250929",
        tools=[unreliable_api],
        system_prompt=(
            "你是一个助手。使用 API 工具获取信息。\n"
            "如果工具调用失败，请重试（最多 3 次）。\n"
            "用中文回答。"
        ),
    )

    console.print("\n[dim]发送一个会触发 API 失败的任务...[/dim]")
    console.print("[dim]观察 Agent 如何处理工具执行失败：[/dim]")
    console.print("[dim]  → 工具失败的错误信息会传回 LLM[/dim]")
    console.print("[dim]  → LLM 可以选择重试或改用其他策略[/dim]")
    console.print("[dim]  → 这是 L6 层的"错误即反馈"设计[/dim]\n")

    result = agent.invoke({
        "messages": [{"role": "user", "content": "帮我查询 Agent Harness 的信息"}]
    })

    console.print(f"[green]Agent 回复:[/green] {result['messages'][-1].content}")
    console.print(f"[dim]API 调用次数: {call_count}[/dim]")


# ============================================================
# 第三步：约束恢复概念（概念演示）
# ============================================================

def demo_guardrails_concept():
    """概念演示：Deep Agents 的约束恢复机制"""
    print_section("Demo 3：约束恢复机制（概念演示）")

    console.print("""
    Deep Agents 的 L6 层——约束与恢复：

    ┌───────────────────────────────────────────────┐
    │  Agent 要调用工具                               │
    │  ↓                                             │
    │  Harness 检查 interrupt_on 配置                 │
    │  ├─ False → 直接执行                            │
    │  └─ True  → 暂停！等待人工决策                   │
    │       ↓                                        │
    │       人工决策：                                 │
    │       ├─ approve  → 用原始参数执行               │
    │       ├─ reject   → 跳过此工具，告诉 Agent 被拒   │
    │       └─ edit     → 修改参数后执行               │
    │                                                 │
    │       Agent 收到结果后继续工作                     │
    └───────────────────────────────────────────────┘

    interrupt_on 配置示例：
    ```python
    interrupt_on = {
        # 只读操作——安全，自动执行
        "read_file": False,
        "grep": False,
        "ls": False,

        # 写操作——需要审批
        "write_file": True,
        "edit_file": True,

        # 危险操作——只能批准或拒绝，不能编辑参数
        "delete_file": {"allowed_decisions": ["approve", "reject"]},

        # 外部通信——也需要审批
        "send_email": True,
        "post_to_api": True,
    }
    ```

    checkpointer 的作用：
    - 保存 Agent 的完整状态（消息历史、工具调用、中间结果）
    - 中断时：状态自动保存
    - 恢复时：从保存的状态继续，而不是从头开始
    - 相当于游戏的"存档/读档"机制

    错误处理策略：
    - 工具执行失败 → 错误信息传回 LLM → LLM 决定重试或换策略
    - 这是 "错误即反馈" 设计——Agent 通过错误学习调整
    """)


# ============================================================
# 运行
# ============================================================

if __name__ == "__main__":
    console.print("[bold]Level 4：弹性 Agent（LangChain Deep Agents）[/bold]\n")
    console.print("本实验演示 Harness L6 层的约束与恢复机制：")
    console.print("  1. interrupt_on: 危险操作拦截")
    console.print("  2. checkpointer: 状态保存与恢复")
    console.print("  3. 决策类型: approve / reject / edit\n")

    try:
        get_anthropic_key()
        demo_guardrails_concept()  # 概念演示（无需 API）
        # demo_interrupt_on()      # 需要 API
        # demo_error_recovery()    # 需要 API
    except ValueError as e:
        console.print(f"[red]{e}[/red]")
