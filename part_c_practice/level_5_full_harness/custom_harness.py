"""
level_5_full_harness/custom_harness.py
=======================================
从零手写一个简易 Harness — 理解 Harness 本质

这是整个学习项目最重要的文件。
不依赖 deepagents 或 claude_code_sdk，
手动实现 Harness 的核心机制，让你深入理解每一层的作用。

学习目标：
1. 理解 Agent Loop 的本质（while 循环 + LLM + 工具）
2. 理解上下文管理为什么重要（token 爆炸问题）
3. 理解工具调度的注册-匹配-执行流程
4. 理解规划系统如何拆解复杂任务
5. 理解约束机制如何防止 Agent 失控

Harness 六层架构全覆盖：
- L1 信息边界层: system_prompt 设计
- L2 工具系统层: 工具注册 + 调度
- L3 执行编排层: Agent Loop + 规划
- L4 记忆状态层: 上下文压缩 + 文件存储
- L5 评估观测层: 日志 + 行为追踪
- L6 约束恢复层: 权限检查 + 错误恢复
"""
import os
import sys
import json
import time
import traceback
from typing import Any, Callable
from dataclasses import dataclass, field

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))
from utils.logger import print_section, console


# ╔══════════════════════════════════════════════════════════════╗
# ║  L2 工具系统层：工具注册与调度                                ║
# ╚══════════════════════════════════════════════════════════════╝

@dataclass
class Tool:
    """工具定义

    Harness 中的工具 = 名称 + 描述 + 参数 schema + 执行函数
    LLM 看到描述和参数 schema 来决定何时调用、传什么参数
    """
    name: str
    description: str
    parameters: dict  # JSON Schema 格式
    function: Callable
    requires_approval: bool = False  # L6: 是否需要人工审批


class ToolRegistry:
    """工具注册表

    对应 Harness 的 L2 工具系统层。
    职责：
    1. 注册工具（让 LLM 知道有哪些工具可用）
    2. 调度工具（根据 LLM 的选择执行对应函数）
    3. 生成工具描述（给 LLM 的 tools 参数）
    """

    def __init__(self):
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool):
        """注册一个工具"""
        self._tools[tool.name] = tool
        console.print(f"  [dim]注册工具: {tool.name} — {tool.description}[/dim]")

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def to_openai_format(self) -> list[dict]:
        """生成 OpenAI 格式的工具描述（给 LLM 看的）

        这就是为什么 Deep Agents 只需要函数 + docstring：
        框架自动把函数签名转成这种 JSON Schema 格式
        """
        tools = []
        for tool in self._tools.values():
            tools.append({
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters,
                }
            })
        return tools

    def execute(self, name: str, arguments: dict) -> str:
        """执行工具并返回结果

        这是工具调度的核心：名称匹配 → 参数解析 → 函数调用 → 结果返回
        """
        tool = self._tools.get(name)
        if not tool:
            return f"错误：未知工具 '{name}'"
        try:
            result = tool.function(**arguments)
            return str(result)
        except Exception as e:
            # L6: 错误不崩溃，而是作为反馈返回给 LLM
            return f"工具执行错误：{e}"


# ╔══════════════════════════════════════════════════════════════╗
# ║  L4 记忆状态层：上下文管理                                    ║
# ╚══════════════════════════════════════════════════════════════╝

class ContextManager:
    """上下文管理器

    对应 Harness 的 L4 记忆与状态层。
    解决核心问题：LLM 上下文窗口有限，长对话会爆。

    三层策略（与 Deep Agents 一致）：
    1. 大结果卸载：工具输出太大 → 存文件 → 只留引用
    2. 历史压缩：对话太长 → 摘要旧消息
    3. 文件存储：关键信息持久化到文件系统
    """

    # 简化的 token 估算：1 个中文字 ≈ 2 token，1 个英文词 ≈ 1.3 token
    CHARS_PER_TOKEN = 2

    def __init__(self, max_tokens: int = 8000, evict_threshold: int = 2000):
        self.max_tokens = max_tokens
        self.evict_threshold = evict_threshold  # 工具结果超过此 token 数则卸载
        self.messages: list[dict] = []
        self.file_store: dict[str, str] = {}  # 模拟文件系统
        self._evicted_count = 0
        self._summary_count = 0

    def estimate_tokens(self, text: str) -> int:
        """估算文本的 token 数"""
        return len(text) // self.CHARS_PER_TOKEN

    def total_tokens(self) -> int:
        """估算当前上下文总 token 数"""
        total = 0
        for msg in self.messages:
            content = msg.get("content", "")
            if isinstance(content, str):
                total += self.estimate_tokens(content)
            # tool_calls 也占 token
            if "tool_calls" in msg:
                total += self.estimate_tokens(json.dumps(msg["tool_calls"]))
        return total

    def add_message(self, message: dict):
        """添加消息到上下文

        这里体现 Harness 的核心价值：
        不是简单地 append，而是智能管理上下文
        """
        # 策略 1：大结果卸载
        if message.get("role") == "tool":
            content = message.get("content", "")
            if self.estimate_tokens(content) > self.evict_threshold:
                # 卸载到"文件系统"
                file_key = f"tool_result_{self._evicted_count}.txt"
                self.file_store[file_key] = content
                self._evicted_count += 1

                # 替换为引用 + 前几行预览
                preview = content[:200]
                message = {
                    **message,
                    "content": (
                        f"[结果已保存到 {file_key}]\n"
                        f"预览前 200 字符：\n{preview}...\n"
                        f"如需完整内容，请读取文件 {file_key}"
                    )
                }
                console.print(f"  [yellow]⚡ 上下文管理：大结果卸载到 {file_key}[/yellow]")

        self.messages.append(message)

        # 策略 2：历史压缩（上下文快满时）
        if self.total_tokens() > self.max_tokens * 0.85:
            self._compress_history()

    def _compress_history(self):
        """压缩历史消息

        真实 Harness（如 Deep Agents）会用 LLM 生成摘要。
        这里简化为保留最近消息 + 丢弃旧消息。
        """
        self._summary_count += 1
        console.print(f"  [yellow]⚡ 上下文管理：触发历史压缩（第 {self._summary_count} 次）[/yellow]")

        # 保留 system 消息 + 最近 6 条
        system_msgs = [m for m in self.messages if m.get("role") == "system"]
        recent_msgs = self.messages[-6:]

        # 生成简化摘要（真实场景用 LLM 生成）
        old_count = len(self.messages) - len(system_msgs) - len(recent_msgs)
        summary = {
            "role": "system",
            "content": f"[上下文摘要] 之前有 {old_count} 条消息已被压缩。关键信息已保存到文件系统。"
        }

        self.messages = system_msgs + [summary] + recent_msgs
        console.print(f"  [yellow]  压缩后：{len(self.messages)} 条消息，约 {self.total_tokens()} tokens[/yellow]")

    def get_messages(self) -> list[dict]:
        """获取当前上下文（给 LLM 的 messages 参数）"""
        return self.messages.copy()


# ╔══════════════════════════════════════════════════════════════╗
# ║  L3 执行编排层：任务规划                                      ║
# ╚══════════════════════════════════════════════════════════════╝

@dataclass
class TodoItem:
    content: str
    status: str = "pending"  # pending | in_progress | completed


class Planner:
    """任务规划器

    对应 Deep Agents 的 write_todos 工具。
    帮助 Agent 将复杂任务拆解为可追踪的子步骤。
    """

    def __init__(self):
        self.todos: list[TodoItem] = []

    def set_todos(self, items: list[str]) -> str:
        """设置任务列表"""
        self.todos = [TodoItem(content=item) for item in items]
        return self._format_todos()

    def update_status(self, index: int, status: str) -> str:
        """更新任务状态"""
        if 0 <= index < len(self.todos):
            self.todos[index].status = status
        return self._format_todos()

    def _format_todos(self) -> str:
        status_icons = {"pending": "⬜", "in_progress": "🔄", "completed": "✅"}
        lines = ["当前任务列表："]
        for i, todo in enumerate(self.todos):
            icon = status_icons.get(todo.status, "⬜")
            lines.append(f"  {icon} [{i}] {todo.content} ({todo.status})")
        return "\n".join(lines)


# ╔══════════════════════════════════════════════════════════════╗
# ║  L5 评估观测层：行为追踪                                      ║
# ╚══════════════════════════════════════════════════════════════╝

class Observer:
    """行为观测器

    记录 Agent 的每一步行为，用于调试和评估。
    对应 LangSmith 的 tracing 功能。
    """

    def __init__(self):
        self.events: list[dict] = []
        self.start_time = time.time()

    def log(self, event_type: str, data: dict):
        elapsed = time.time() - self.start_time
        event = {"time": f"{elapsed:.2f}s", "type": event_type, **data}
        self.events.append(event)

    def summary(self) -> str:
        lines = ["\n📊 Agent 行为追踪报告："]
        lines.append(f"  总事件数: {len(self.events)}")

        type_counts = {}
        for e in self.events:
            t = e["type"]
            type_counts[t] = type_counts.get(t, 0) + 1

        for t, c in type_counts.items():
            lines.append(f"  {t}: {c} 次")

        lines.append(f"  总耗时: {time.time() - self.start_time:.2f}s")
        return "\n".join(lines)


# ╔══════════════════════════════════════════════════════════════╗
# ║  L6 约束恢复层：权限检查与错误恢复                              ║
# ╚══════════════════════════════════════════════════════════════╝

class GuardRail:
    """约束护栏

    在工具执行前进行安全检查。
    对应 Claude Code SDK 的三级权限体系和 Deep Agents 的 interrupt_on。
    """

    def __init__(self):
        self.denied_patterns: list[str] = []  # 拒绝的命令模式
        self.approval_required: set[str] = set()  # 需要审批的工具
        self.max_iterations: int = 20  # 最大循环次数（防止死循环）

    def check(self, tool_name: str, arguments: dict) -> tuple[bool, str]:
        """检查工具调用是否允许

        Returns:
            (allowed, reason)
        """
        # 检查是否在拒绝列表
        args_str = json.dumps(arguments)
        for pattern in self.denied_patterns:
            if pattern in args_str:
                return False, f"安全拦截：参数包含被禁止的模式 '{pattern}'"

        # 检查是否需要审批（简化：自动批准）
        if tool_name in self.approval_required:
            console.print(f"  [red]⚠️ 工具 '{tool_name}' 需要审批 — 自动批准（演示模式）[/red]")

        return True, "允许"


# ╔══════════════════════════════════════════════════════════════╗
# ║  核心：Agent Loop（L3 执行编排层）                             ║
# ╚══════════════════════════════════════════════════════════════╝

class SimpleHarness:
    """简易 Harness 实现

    这是整个文件的核心。一个完整的 Agent = Model + Harness。

    架构：
    ┌─────────────────────────────────────┐
    │  L1 system_prompt (信息边界)         │
    ├─────────────────────────────────────┤
    │  L2 ToolRegistry (工具系统)          │
    ├─────────────────────────────────────┤
    │  L3 Agent Loop + Planner (执行编排)  │
    ├─────────────────────────────────────┤
    │  L4 ContextManager (记忆状态)        │
    ├─────────────────────────────────────┤
    │  L5 Observer (评估观测)              │
    ├─────────────────────────────────────┤
    │  L6 GuardRail (约束恢复)             │
    └─────────────────────────────────────┘
    """

    def __init__(
        self,
        model_name: str = "gpt-4o-mini",
        system_prompt: str = "你是一个有用的助手。",
        max_tokens: int = 8000,
    ):
        # L1: 信息边界
        self.system_prompt = system_prompt

        # L2: 工具系统
        self.tools = ToolRegistry()

        # L3: 规划
        self.planner = Planner()

        # L4: 上下文管理
        self.context = ContextManager(max_tokens=max_tokens)

        # L5: 观测
        self.observer = Observer()

        # L6: 约束
        self.guardrail = GuardRail()

        # 模型配置
        self.model_name = model_name
        self._client = None

        # 注册内置工具（类似 Deep Agents 的 write_todos）
        self._register_builtin_tools()

    def _register_builtin_tools(self):
        """注册内置工具（Harness 自带的能力）"""
        # 规划工具（对应 Deep Agents 的 write_todos）
        self.tools.register(Tool(
            name="write_todos",
            description="创建或更新任务计划。用于将复杂任务拆解为子步骤。",
            parameters={
                "type": "object",
                "properties": {
                    "todos": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "任务列表"
                    }
                },
                "required": ["todos"]
            },
            function=lambda todos: self.planner.set_todos(todos),
        ))

        # 文件读取工具（对应 Deep Agents 的 read_file）
        self.tools.register(Tool(
            name="read_file",
            description="读取之前保存的文件内容。",
            parameters={
                "type": "object",
                "properties": {
                    "file_path": {"type": "string", "description": "文件路径"}
                },
                "required": ["file_path"]
            },
            function=lambda file_path: self.context.file_store.get(
                file_path, f"文件 '{file_path}' 不存在"
            ),
        ))

    def _get_client(self):
        """延迟初始化 LLM 客户端"""
        if self._client is None:
            try:
                from openai import OpenAI
                self._client = OpenAI()
            except ImportError:
                raise ImportError("需要安装 openai: pip install openai")
        return self._client

    def _call_llm(self, messages: list[dict], tools: list[dict]) -> dict:
        """调用 LLM

        这是 Harness 中唯一与模型交互的地方。
        Harness 的职责就是管理好这个调用的输入（上下文）和输出（工具调用）。
        """
        client = self._get_client()
        self.observer.log("llm_call", {
            "message_count": len(messages),
            "token_estimate": self.context.total_tokens(),
        })

        response = client.chat.completions.create(
            model=self.model_name,
            messages=messages,
            tools=tools if tools else None,
            tool_choice="auto" if tools else None,
        )
        return response.choices[0].message

    def run(self, user_input: str) -> str:
        """运行 Agent — 核心 Agent Loop

        这就是 Harness 的心脏。伪代码：

        messages.append(user_input)
        while True:
            response = LLM(messages)
            if no tool_calls: break      # 模型决定结束
            for each tool_call:
                if guardrail.check(): ok  # L6: 安全检查
                result = tool.execute()   # L2: 工具执行
                context.add(result)       # L4: 上下文管理
            observer.log()                # L5: 行为追踪

        对比：
        - Deep Agents: create_deep_agent() 封装了这个循环
        - Claude Code SDK: query() 封装了这个循环
        - 本文件：手写这个循环，让你看到每一步
        """
        print_section(f"Agent Loop 启动")
        console.print(f"  用户输入: {user_input}")
        console.print(f"  模型: {self.model_name}")
        console.print(f"  可用工具: {list(self.tools._tools.keys())}")

        # L1: 设置信息边界（system prompt）
        self.context.add_message({"role": "system", "content": self.system_prompt})
        self.context.add_message({"role": "user", "content": user_input})

        # 获取工具描述（给 LLM 看的）
        tool_schemas = self.tools.to_openai_format()

        iteration = 0
        while iteration < self.guardrail.max_iterations:
            iteration += 1
            console.print(f"\n  [bold]--- 迭代 {iteration} ---[/bold]")

            # 调用 LLM
            try:
                response = self._call_llm(self.context.get_messages(), tool_schemas)
            except Exception as e:
                # L6: 错误恢复 — LLM 调用失败不崩溃
                console.print(f"  [red]LLM 调用失败: {e}[/red]")
                self.observer.log("llm_error", {"error": str(e)})
                break

            # 检查是否有工具调用
            if not response.tool_calls:
                # 没有工具调用 → Agent 决定结束
                final_text = response.content or "(无回复)"
                self.context.add_message({"role": "assistant", "content": final_text})
                self.observer.log("final_response", {"length": len(final_text)})
                console.print(f"  [green]Agent 回复:[/green] {final_text[:500]}")
                break

            # 有工具调用 → 执行
            # 先把 assistant 消息加入上下文（包含 tool_calls）
            assistant_msg = {
                "role": "assistant",
                "content": response.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        }
                    }
                    for tc in response.tool_calls
                ]
            }
            self.context.add_message(assistant_msg)

            # 逐个执行工具调用
            for tool_call in response.tool_calls:
                tool_name = tool_call.function.name
                try:
                    arguments = json.loads(tool_call.function.arguments)
                except json.JSONDecodeError:
                    arguments = {}

                console.print(f"  [yellow]🔧 调用工具: {tool_name}({arguments})[/yellow]")

                # L6: 约束检查
                allowed, reason = self.guardrail.check(tool_name, arguments)
                if not allowed:
                    console.print(f"  [red]❌ {reason}[/red]")
                    result = reason
                    self.observer.log("tool_denied", {"tool": tool_name, "reason": reason})
                else:
                    # L2: 执行工具
                    result = self.tools.execute(tool_name, arguments)
                    self.observer.log("tool_call", {
                        "tool": tool_name,
                        "result_length": len(result),
                    })
                    console.print(f"  [dim]  结果: {result[:200]}[/dim]")

                # L4: 工具结果加入上下文（自动处理大结果卸载）
                self.context.add_message({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": result,
                })

        else:
            # L6: 达到最大迭代次数
            console.print(f"  [red]⚠️ 达到最大迭代次数 ({self.guardrail.max_iterations})[/red]")
            self.observer.log("max_iterations", {})

        # L5: 输出行为追踪报告
        console.print(self.observer.summary())

        # 返回最后一条 assistant 消息
        for msg in reversed(self.context.messages):
            if msg.get("role") == "assistant" and msg.get("content"):
                return msg["content"]
        return "(Agent 未产生回复)"


# ╔══════════════════════════════════════════════════════════════╗
# ║  演示：使用自定义 Harness                                     ║
# ╚══════════════════════════════════════════════════════════════╝

def demo_custom_harness():
    """演示从零构建的 Harness"""
    print_section("自定义 Harness 演示")

    console.print("我们从零构建了一个 Harness，包含：")
    console.print("  L1 信息边界: system_prompt")
    console.print("  L2 工具系统: ToolRegistry（注册 + 调度）")
    console.print("  L3 执行编排: Agent Loop + Planner")
    console.print("  L4 记忆状态: ContextManager（卸载 + 压缩）")
    console.print("  L5 评估观测: Observer（行为追踪）")
    console.print("  L6 约束恢复: GuardRail（权限 + 限制）")

    # 创建 Harness
    harness = SimpleHarness(
        model_name="gpt-4o-mini",  # 用便宜的模型演示
        system_prompt=(
            "你是一个研究助手。你可以使用工具来完成任务。\n"
            "对于复杂任务，请先用 write_todos 创建计划，然后逐步执行。\n"
            "请用中文回答。"
        ),
        max_tokens=8000,
    )

    # 注册自定义工具
    harness.tools.register(Tool(
        name="calculate",
        description="计算数学表达式",
        parameters={
            "type": "object",
            "properties": {
                "expression": {"type": "string", "description": "数学表达式"}
            },
            "required": ["expression"]
        },
        function=lambda expression: str(eval(expression)),
    ))

    harness.tools.register(Tool(
        name="get_time",
        description="获取当前时间",
        parameters={"type": "object", "properties": {}},
        function=lambda: __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    ))

    # 配置约束
    harness.guardrail.denied_patterns = ["rm -rf", "DROP TABLE"]  # 拒绝危险命令
    harness.guardrail.max_iterations = 10  # 最多 10 轮

    # 运行！
    result = harness.run("请帮我计算：(2^10 + 3^5) * 7，并告诉我现在的时间")
    console.print(f"\n[bold green]最终结果:[/bold green] {result}")


def demo_concept_only():
    """无需 API Key 的概念演示"""
    print_section("Harness 架构概念演示（无需 API Key）")

    console.print("\n[bold]Agent Loop 核心流程：[/bold]")
    console.print("""
    ┌──────────────────────────────────────────────────┐
    │                                                  │
    │   User Input                                     │
    │       │                                          │
    │       ▼                                          │
    │   ┌──────────────────┐                           │
    │   │  L1 信息边界      │  system_prompt 设置角色   │
    │   └──────┬───────────┘                           │
    │          ▼                                       │
    │   ┌──────────────────┐                           │
    │   │  L4 上下文管理    │  组装 messages            │
    │   └──────┬───────────┘                           │
    │          ▼                                       │
    │   ┌──────────────────┐                           │
    │   │  LLM 调用        │  model.chat(messages)     │
    │   └──────┬───────────┘                           │
    │          ▼                                       │
    │      有工具调用？                                  │
    │      ╱        ╲                                  │
    │    是           否 ──────► 返回最终回复            │
    │    │                                             │
    │    ▼                                             │
    │   ┌──────────────────┐                           │
    │   │  L6 约束检查      │  权限验证                 │
    │   └──────┬───────────┘                           │
    │          ▼                                       │
    │   ┌──────────────────┐                           │
    │   │  L2 工具执行      │  调度 + 执行              │
    │   └──────┬───────────┘                           │
    │          ▼                                       │
    │   ┌──────────────────┐                           │
    │   │  L4 结果管理      │  大结果卸载/压缩          │
    │   └──────┬───────────┘                           │
    │          ▼                                       │
    │   ┌──────────────────┐                           │
    │   │  L5 行为记录      │  日志/追踪                │
    │   └──────┬───────────┘                           │
    │          │                                       │
    │          └──────────── 回到 LLM 调用 ◄───────────│
    │                                                  │
    └──────────────────────────────────────────────────┘
    """)

    console.print("[bold]各层对应到两个框架：[/bold]")
    console.print("""
    ┌────────┬─────────────────────────┬──────────────────────────┐
    │  层    │ Deep Agents             │ Claude Code SDK          │
    ├────────┼─────────────────────────┼──────────────────────────┤
    │  L1    │ system_prompt 参数      │ system_prompt + CLAUDE.md│
    │  L2    │ tools=[] + 中间件       │ allowed_tools + MCP      │
    │  L3    │ Agent Loop + write_todos│ Agent Loop + plan mode   │
    │  L4    │ 三层压缩 + 4种后端      │ 自动压缩 + CLAUDE.md     │
    │  L5    │ LangSmith 追踪         │ CLI 日志                 │
    │  L6    │ interrupt_on           │ 6种 permission_mode      │
    └────────┴─────────────────────────┴──────────────────────────┘
    """)

    console.print("[bold]核心洞察：[/bold]")
    console.print("  1. Agent Loop 本质就是 while 循环 + LLM + 工具")
    console.print("  2. Harness 的价值在于：让这个循环稳定、安全、高效地运行")
    console.print("  3. 模型决定上限，Harness 决定底线")
    console.print("  4. 上下文管理是最关键的工程挑战")
    console.print("  5. 两个框架的核心循环几乎一样，差异在于各层的实现细节\n")


# ============================================================
# 运行
# ============================================================

if __name__ == "__main__":
    console.print("[bold]从零手写 Harness — 理解 Agent 的本质[/bold]\n")

    # 概念演示（无需 API Key）
    demo_concept_only()

    # 实际运行（需要 OPENAI_API_KEY）
    console.print("\n" + "="*60)
    console.print("如需运行实际 Agent Loop，请配置 OPENAI_API_KEY：")
    console.print("  export OPENAI_API_KEY=your-key")
    console.print("  python custom_harness.py --run")
    console.print("="*60)

    if len(sys.argv) > 1 and sys.argv[1] == "--run":
        try:
            demo_custom_harness()
        except Exception as e:
            console.print(f"\n[red]运行失败: {e}[/red]")
            console.print("[dim]请确保已配置 OPENAI_API_KEY[/dim]")
