"""
level_5_full_harness/langchain_full.py
=======================================
LangChain Deep Agents 六层 Harness 全覆盖

学习目标：
1. 在一个 Agent 中同时启用六层 Harness 全部功能
2. 理解各层如何协同：提示词 → 工具 → 子Agent → 上下文 → 中间件 → 约束
3. 掌握 create_deep_agent() 的完整参数列表

Harness 层：L1-L6 全部

核心洞察：
- create_deep_agent() 的每个参数都对应 Harness 的某一层
- 一个 Agent 的"能力上限"不取决于 LLM，而是 Harness 配置
"""
import os
import sys
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from utils.config import get_anthropic_key
from utils.logger import print_section, console


# ============================================================
# L1 信息边界 — system_prompt
# ============================================================
# system_prompt 是 Agent 的"世界观"，定义了它能做什么、不能做什么。
# Deep Agents 会自动追加内置工具的说明，但你的自定义提示排在最前面。

SYSTEM_PROMPT = """你是一个全能助手，具备以下能力：
1. 文件管理：读写文件、搜索内容
2. 研究能力：搜索网络、分析信息
3. 任务管理：维护待办列表、委派子任务

## 工作规范
- 操作文件前先确认路径存在
- 复杂任务分解为子任务后逐步执行
- 用中文回答所有问题

## 禁止行为
- 不得删除 /tmp 之外的文件
- 不得执行网络请求到外部 API（除了搜索）
"""


# ============================================================
# L2 工具系统 — tools
# ============================================================
# 自定义工具 + 内置工具共同构成 L2 层。
# Deep Agents 内置: write_todos, ls, read_file, write_file, edit_file, glob, grep, task
# 你的自定义工具会与内置工具合并。

def calculate(expression: str) -> str:
    """安全计算数学表达式。

    Args:
        expression: 数学表达式，如 "2 + 3 * 4"
    """
    allowed = set("0123456789+-*/()._ ")
    if not all(c in allowed for c in expression):
        return "错误: 表达式包含非法字符"
    try:
        result = eval(expression)  # 已过滤安全字符
        return f"计算结果: {expression} = {result}"
    except Exception as e:
        return f"计算错误: {e}"


def summarize_text(text: str, max_length: int = 200) -> str:
    """截取文本摘要。

    Args:
        text: 要摘要的文本
        max_length: 最大长度
    """
    if len(text) <= max_length:
        return text
    return text[:max_length] + "..."


def get_system_info() -> str:
    """获取当前系统信息（安全的只读操作）。"""
    import platform
    return (
        f"系统: {platform.system()} {platform.release()}\n"
        f"Python: {platform.python_version()}\n"
        f"架构: {platform.machine()}"
    )


# ============================================================
# L3 执行编排 — subagents
# ============================================================
# 子 Agent 通过 task() 工具调用，定义方式有两种：
# 1. 字典定义（简单场景）
# 2. CompiledSubAgent（复杂场景，可独立配置 Harness）

SUBAGENTS = {
    "researcher": {
        "model": "anthropic:claude-sonnet-4-5-20250929",
        "system_prompt": (
            "你是研究助手。你的职责是搜索信息、整理资料。\n"
            "只输出研究结果，不要做其他操作。用中文回答。"
        ),
        "tools": [],  # 可以为子Agent配置不同的工具集
    },
    "coder": {
        "model": "anthropic:claude-sonnet-4-5-20250929",
        "system_prompt": (
            "你是编程助手。你的职责是编写和修改代码。\n"
            "遵循最佳实践，代码要有注释。用中文回答。"
        ),
        "tools": [],
    },
}


# ============================================================
# L4 记忆状态 — backend + checkpointer
# ============================================================
# Deep Agents 的记忆由两部分组成：
# 1. checkpointer: 保存会话状态（用于中断恢复）
# 2. backend: 插件化存储（StateBackend / FilesystemBackend / StoreBackend）
#
# 上下文管理（三层渐进式压缩）由 Deep Agents 自动处理：
# - 工具结果超 20K tokens → 自动驱逐到文件
# - 上下文超 85% 容量 → 工具输入也驱逐
# - 仍然超出 → 自动摘要压缩


# ============================================================
# L5 观测评估 — middleware
# ============================================================
# Deep Agents 的中间件系统是 L5 层的核心。
# 三个默认中间件：
# - TodoListMiddleware: 管理待办列表
# - FilesystemMiddleware: 记忆文件操作结果
# - SubAgentMiddleware: 管理子Agent生命周期
#
# 你也可以写自定义中间件：

def demo_custom_middleware():
    """概念演示：自定义中间件"""
    print_section("L5 自定义中间件（概念演示）")

    console.print("""
    自定义中间件的结构：

    ```python
    from deepagents.middleware import Middleware

    class AuditMiddleware(Middleware):
        \"\"\"审计中间件——记录每次工具调用\"\"\"

        def __init__(self):
            self.audit_log = []

        async def on_tool_call(self, tool_name, tool_args, context):
            \"\"\"工具调用前拦截\"\"\"
            self.audit_log.append({
                "tool": tool_name,
                "args": tool_args,
                "timestamp": time.time(),
            })
            # 返回 None 表示不修改，返回值会替换工具调用
            return None

        async def on_tool_result(self, tool_name, result, context):
            \"\"\"工具返回后拦截\"\"\"
            self.audit_log[-1]["result_length"] = len(str(result))
            return result  # 可以修改结果

        async def on_turn_end(self, messages, context):
            \"\"\"每轮结束时\"\"\"
            if len(self.audit_log) > 50:
                # 日志太多，写入文件清空内存
                self._flush_to_file()
    ```

    配置到 Agent 中：
    ```python
    agent = create_deep_agent(
        model="...",
        tools=[...],
        middleware=[
            AuditMiddleware(),         # 你的自定义中间件
            # 默认中间件会自动添加，不需要手动配
        ],
    )
    ```

    中间件执行顺序：
    1. TodoListMiddleware.on_tool_call()    → 先管理待办
    2. AuditMiddleware.on_tool_call()       → 再记审计日志
    3. [实际工具执行]
    4. AuditMiddleware.on_tool_result()     → 处理结果
    5. TodoListMiddleware.on_tool_result()  → 更新待办
    """)


# ============================================================
# L6 约束恢复 — interrupt_on
# ============================================================
# 前面 Level 4 已详细学习。这里展示如何与其他层协同。

INTERRUPT_CONFIG = {
    # L2 自定义工具
    "calculate": False,         # 纯计算，安全
    "summarize_text": False,    # 纯文本处理，安全
    "get_system_info": False,   # 只读，安全

    # L2 内置工具
    "read_file": False,         # 只读
    "ls": False,                # 只读
    "glob": False,              # 只读
    "grep": False,              # 只读
    "write_file": True,         # 写入需审批
    "edit_file": True,          # 修改需审批

    # L3 子Agent
    "task": True,               # 委派子任务也需要审批！
}


# ============================================================
# 六层合体：完整 Agent 创建
# ============================================================

def demo_full_agent_creation():
    """概念演示：六层参数全览"""
    print_section("六层合体：create_deep_agent() 完整参数")

    console.print("""
    create_deep_agent() 的每个参数 → Harness 层的映射：

    ```python
    from deepagents import create_deep_agent
    from langgraph.checkpoint.memory import MemorySaver

    agent = create_deep_agent(
        # === L1 信息边界 ===
        model="anthropic:claude-sonnet-4-5-20250929",  # 选择 LLM
        system_prompt=SYSTEM_PROMPT,                     # 世界观 + 行为规范

        # === L2 工具系统 ===
        tools=[calculate, summarize, get_system_info],   # 自定义工具
        # 内置工具（read_file, write_file 等）自动包含

        # === L3 执行编排 ===
        subagents={                                      # 子Agent定义
            "researcher": {...},
            "coder": {...},
        },

        # === L4 记忆状态 ===
        checkpointer=MemorySaver(),                      # 会话检查点
        backend=CompositeBackend(                         # 存储后端
            state=StateBackend(),
            filesystem=FilesystemBackend(root="/tmp/agent"),
        ),

        # === L5 观测评估 ===
        middleware=[                                      # 自定义中间件
            AuditMiddleware(),
            MetricsMiddleware(),
        ],

        # === L6 约束恢复 ===
        interrupt_on={                                   # 权限控制
            "write_file": True,
            "task": True,
        },
    )
    ```

    注意六层的协同效应：
    ┌─────────────────────────────────────────────────┐
    │  用户输入 "帮我重构 utils/ 下的代码"               │
    │   ↓                                              │
    │  L1: system_prompt 提供行为规范                    │
    │   ↓                                              │
    │  LLM 决定: 先用 glob 搜索，再 read_file 阅读       │
    │   ↓                                              │
    │  L6: interrupt_on[glob]=False → 自动执行           │
    │   ↓                                              │
    │  L5: middleware.on_tool_call() → 记录审计日志       │
    │   ↓                                              │
    │  L2: 工具分发 → glob 执行 → 返回文件列表            │
    │   ↓                                              │
    │  L4: 文件列表很长 → 自动驱逐到摘要                  │
    │   ↓                                              │
    │  LLM 决定: 任务太复杂，委派给 coder 子Agent         │
    │   ↓                                              │
    │  L6: interrupt_on[task]=True → 等待人工审批         │
    │   ↓                                              │
    │  人工: approve → 继续                              │
    │   ↓                                              │
    │  L3: 创建 coder 子Agent，传递上下文                 │
    │   ↓                                              │
    │  子Agent 完成 → 结果返回主Agent                     │
    │   ↓                                              │
    │  LLM 汇总结果 → 输出给用户                         │
    └─────────────────────────────────────────────────┘
    """)


# ============================================================
# 实际运行演示（需要 API Key）
# ============================================================

def demo_full_agent_run():
    """实际运行：六层全开的 Agent"""
    print_section("实际运行：六层全开")

    from deepagents import create_deep_agent
    from langgraph.checkpoint.memory import MemorySaver

    checkpointer = MemorySaver()

    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-5-20250929",
        system_prompt=SYSTEM_PROMPT,
        tools=[calculate, summarize_text, get_system_info],
        subagents=SUBAGENTS,
        interrupt_on=INTERRUPT_CONFIG,
        checkpointer=checkpointer,
    )

    config = {"configurable": {"thread_id": str(uuid.uuid4())}}

    console.print("\n[dim]发送: 帮我计算 (2+3)*4 并获取系统信息[/dim]\n")

    result = agent.invoke(
        {"messages": [{"role": "user", "content": "帮我计算 (2+3)*4，然后获取当前系统信息"}]},
        config=config,
    )

    # 检查是否被中断
    if result.get("__interrupt__"):
        console.print("[yellow]Agent 被中断，等待审批...[/yellow]")
        # 这里的工具（calculate, get_system_info）都配置了 False，
        # 所以不会被中断。只有 write_file / task 才会。
    else:
        msg = result["messages"][-1]
        console.print(f"[green]Agent 回复:[/green] {msg.content}")

    # 查看执行了哪些工具
    tool_msgs = [m for m in result["messages"] if hasattr(m, "tool_calls") or getattr(m, "type", "") == "tool"]
    console.print(f"\n[dim]消息总数: {len(result['messages'])}[/dim]")
    console.print(f"[dim]工具相关消息: {len(tool_msgs)}[/dim]")


# ============================================================
# 六层参数速查表
# ============================================================

def demo_parameter_cheatsheet():
    """速查表：所有参数归属"""
    print_section("六层参数速查表")

    console.print("""
    ┌────────────────────────────────────────────────────────┐
    │  create_deep_agent() 参数 → Harness 层映射              │
    ├─────────┬────────────────────┬─────────────────────────┤
    │ 层       │ 参数                │ 说明                    │
    ├─────────┼────────────────────┼─────────────────────────┤
    │ L1      │ model              │ LLM 引擎选择             │
    │ L1      │ system_prompt      │ Agent 行为规范            │
    │ L1      │ model_kwargs       │ 温度、top_p 等           │
    ├─────────┼────────────────────┼─────────────────────────┤
    │ L2      │ tools              │ 自定义工具列表            │
    │ L2      │ (内置工具)          │ read_file 等自动包含      │
    ├─────────┼────────────────────┼─────────────────────────┤
    │ L3      │ subagents          │ 子Agent定义              │
    │ L3      │ (task 工具)         │ 委派机制自动启用          │
    ├─────────┼────────────────────┼─────────────────────────┤
    │ L4      │ checkpointer       │ 会话检查点               │
    │ L4      │ backend            │ 持久化后端               │
    │ L4      │ (自动压缩)          │ 三层渐进式压缩自动启用     │
    ├─────────┼────────────────────┼─────────────────────────┤
    │ L5      │ middleware         │ 自定义中间件             │
    │ L5      │ (内置中间件)        │ Todo/Filesystem/SubAgent │
    ├─────────┼────────────────────┼─────────────────────────┤
    │ L6      │ interrupt_on       │ 工具级权限控制            │
    │ L6      │ (错误恢复)          │ 工具失败自动传回LLM       │
    └─────────┴────────────────────┴─────────────────────────┘

    记忆口诀：
    "提示选模型，工具配分发，子Agent编排，
     记忆靠后端，中间件拦截，约束管审批"
    """)


# ============================================================
# 运行
# ============================================================

if __name__ == "__main__":
    console.print("[bold]Level 5：完整 Harness（LangChain Deep Agents）[/bold]\n")
    console.print("本实验整合 L1-L6 六层 Harness：")
    console.print("  L1 信息边界:  system_prompt + model")
    console.print("  L2 工具系统:  tools + 内置工具")
    console.print("  L3 执行编排:  subagents + task()")
    console.print("  L4 记忆状态:  checkpointer + backend + 自动压缩")
    console.print("  L5 观测评估:  middleware（内置 + 自定义）")
    console.print("  L6 约束恢复:  interrupt_on + 错误反馈\n")

    # 概念演示（无需 API）
    demo_full_agent_creation()   # 六层参数全览
    demo_custom_middleware()      # L5 自定义中间件
    demo_parameter_cheatsheet()   # 速查表

    # API 演示（需要 Key）
    try:
        get_anthropic_key()
        # demo_full_agent_run()   # 取消注释运行实际演示
    except ValueError as e:
        console.print(f"\n[dim]{e}[/dim]")
        console.print("[dim]概念演示已完成，实际运行需要 API Key[/dim]")
