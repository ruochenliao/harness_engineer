"""
05_guardrails/langchain_guardrails.py
=====================================
LangChain Deep Agents 约束与恢复演示

学习要点：
1. interrupt_on 配置 — 危险操作自动中断
2. checkpointer 状态保存 — 中断后可恢复
3. 三种决策类型：approve / reject / edit
4. 子 Agent 独立的 HITL 配置
5. 自定义后端策略钩子（写保护等）

Harness 层：L6 约束与恢复层

与 Claude Code SDK 的核心差异：
- Deep Agents: 可编程的 per-tool 中断 + 编辑能力
- Claude Code SDK: 模式化的权限系统 + Hooks + 预算控制
"""
import os
import sys
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from deepagents import create_deep_agent
from utils.config import get_anthropic_key
from utils.logger import print_section, console


# ============================================================
# 第一步：interrupt_on 配置
# ============================================================
# Deep Agents 通过 interrupt_on 实现人在回路（Human-in-the-Loop）：
#
# interrupt_on = {
#     "工具名": True,                    # 完全中断（默认允许 approve/edit/reject）
#     "工具名": False,                   # 不中断
#     "工具名": {"allowed_decisions": [...]},  # 限制决策类型
# }
#
# 重要：使用 HITL 时必须配置 checkpointer（保存中断点状态）


def demo_interrupt_on():
    """演示 interrupt_on 中断机制"""
    print_section("Demo 1：interrupt_on 中断配置")

    try:
        from langgraph.checkpoint.memory import MemorySaver
    except ImportError:
        console.print("[red]需要安装 langgraph: pip install langgraph[/red]")
        return

    checkpointer = MemorySaver()  # HITL 必需

    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-5-20250929",
        tools=[],
        system_prompt="你是一个文件管理助手。用中文回答。",
        interrupt_on={
            "write_file": True,           # 写文件 → 中断确认
            "edit_file": True,            # 编辑文件 → 中断确认
            "read_file": False,           # 读文件 → 不中断
            "ls": False,                  # 列目录 → 不中断
        },
        checkpointer=checkpointer,
    )

    config = {"configurable": {"thread_id": str(uuid.uuid4())}}

    console.print("\n[dim]发送: 创建一个 test.txt 文件[/dim]")
    console.print("[dim]预期: Agent 尝试 write_file → 触发中断 → 等待用户决策[/dim]\n")

    result = agent.invoke(
        {"messages": [{"role": "user", "content": "创建一个 test.txt 文件，内容是 Hello"}]},
        config,
    )

    # 检查是否触发了中断
    if result.get("__interrupt__"):
        interrupts = result["__interrupt__"][0].value
        action_requests = interrupts.get("action_requests", [])

        console.print("[bold red]>>> 中断触发！Agent 请求执行以下操作 <<<[/bold red]")
        for req in action_requests:
            console.print(f"  工具: {req.get('name', 'N/A')}")
            console.print(f"  参数: {req.get('args', {})}")

        console.print("\n[bold]可选决策:[/bold]")
        console.print('  {"type": "approve"}    — 批准执行')
        console.print('  {"type": "reject"}     — 拒绝执行')
        console.print('  {"type": "edit", "edited_action": {...}}  — 修改参数后执行')

        # 模拟用户批准
        console.print("\n[dim]模拟用户决策: approve[/dim]")

        from langgraph.types import Command
        result = agent.invoke(
            Command(resume={"decisions": [{"type": "approve"}]}),
            config,
        )
        console.print(f"\n[green]恢复后结果:[/green] {result['messages'][-1].content[:300]}...")
    else:
        console.print(f"\n[green]Agent 回复:[/green] {result['messages'][-1].content[:300]}...")


# ============================================================
# 第二步：三种决策类型详解
# ============================================================

def demo_decision_types():
    """详解 approve/reject/edit 三种决策"""
    print_section("Demo 2：三种决策类型详解")

    console.print("""
[bold]当 Agent 被中断时，用户有三种选择：[/bold]

  1. approve（批准）
     ┌─────────────────────────────────────────┐
     │ Agent 请求: write_file("test.txt", "Hi") │
     │ 用户决策: {"type": "approve"}             │
     │ 结果: 使用原始参数执行 write_file         │
     └─────────────────────────────────────────┘

  2. reject（拒绝）
     ┌─────────────────────────────────────────┐
     │ Agent 请求: delete_file("important.py")  │
     │ 用户决策: {"type": "reject"}              │
     │ 结果: 跳过此工具调用，Agent 收到拒绝通知  │
     └─────────────────────────────────────────┘

  3. edit（编辑后执行）
     ┌─────────────────────────────────────────┐
     │ Agent 请求: write_file("prod.conf", ...) │
     │ 用户决策: {                               │
     │   "type": "edit",                        │
     │   "edited_action": {                     │
     │     "name": "write_file",                │
     │     "args": {                            │
     │       "file_path": "test.conf",  ← 改路径│
     │       "content": "..."                   │
     │     }                                    │
     │   }                                      │
     │ }                                        │
     │ 结果: 使用修改后的参数执行                 │
     └─────────────────────────────────────────┘

[bold]限制决策类型：[/bold]

  interrupt_on = {
      "send_email": {
          "allowed_decisions": ["approve", "reject"]
          # 不允许 edit — 防止修改邮件内容
      }
  }

[bold]对比 Claude Code SDK：[/bold]

  Claude Code SDK 只有 allow/deny 两种决策
  没有 edit 能力 — 要么批准要么拒绝，不能修改参数
  这是 Deep Agents 的独特优势
    """)


# ============================================================
# 第三步：自定义后端策略钩子
# ============================================================

def demo_backend_policy_hooks():
    """展示后端策略钩子（写保护等）"""
    print_section("Demo 3：后端策略钩子（概念演示）")

    console.print("""
[bold]通过自定义 Backend 实现策略钩子：[/bold]

  from deepagents.backends import FilesystemBackend

  class GuardedBackend(FilesystemBackend):
      def __init__(self, *, deny_prefixes, **kwargs):
          super().__init__(**kwargs)
          self.deny_prefixes = deny_prefixes

      def write(self, file_path, content):
          # 策略：禁止写入特定目录
          if any(file_path.startswith(p) for p in self.deny_prefixes):
              return WriteResult(error=f"写入被拒绝：{file_path}")
          return super().write(file_path, content)

      def edit(self, file_path, old_string, new_string, replace_all=False):
          # 策略：禁止修改配置文件
          if file_path.endswith(".conf") or file_path.endswith(".env"):
              return EditResult(error=f"禁止修改配置文件：{file_path}")
          return super().edit(file_path, old_string, new_string, replace_all)

  # 使用
  agent = create_deep_agent(
      backend=GuardedBackend(
          root_dir="/project",
          deny_prefixes=["/etc/", "/root/", "/.git/"]
      )
  )

[bold]优势：[/bold]
  - 在工具层面强制执行安全策略
  - Agent 无法绕过（不是靠 prompt 约束）
  - 可以实现细粒度的路径/文件级权限控制
    """)


# ============================================================
# 运行所有演示
# ============================================================

if __name__ == "__main__":
    console.print("[bold]LangChain Deep Agents — 约束与恢复演示[/bold]\n")
    console.print("关键点：")
    console.print("  1. interrupt_on: 配置 per-tool 中断规则")
    console.print("  2. checkpointer: 中断后保存状态，可恢复")
    console.print("  3. 三种决策: approve / reject / edit")
    console.print("  4. Backend 策略钩子: 工具层面的安全策略\n")

    try:
        get_anthropic_key()
        demo_interrupt_on()
    except ValueError as e:
        console.print(f"[red]{e}[/red]")

    # 概念演示无需 API
    demo_decision_types()
    demo_backend_policy_hooks()
