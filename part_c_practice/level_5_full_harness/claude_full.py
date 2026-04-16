"""
level_5_full_harness/claude_full.py
====================================
Claude Code SDK 六层 Harness 全覆盖

学习目标：
1. 用 Claude Code SDK 在一个 Agent 中覆盖六层 Harness
2. 理解 Claude Code SDK 与 Deep Agents 在六层上的设计差异
3. 掌握 ClaudeCodeOptions 的完整参数列表

Harness 层：L1-L6 全部

核心洞察：
- Claude Code SDK 的六层大部分通过配置文件（CLAUDE.md, settings.json）而非代码实现
- SDK 的 query() 接口极简，复杂逻辑隐藏在系统内部
- 与 Deep Agents 的"代码即配置"形成鲜明对比
"""
import os
import sys
import anyio

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from utils.config import get_anthropic_key
from utils.logger import print_section, console


# ============================================================
# L1 信息边界 — system_prompt + CLAUDE.md
# ============================================================

def demo_l1_information_boundary():
    """概念演示：Claude Code SDK 的 L1 层"""
    print_section("L1 信息边界：system_prompt + CLAUDE.md")

    console.print("""
    Claude Code SDK 的 L1 层有两个信息入口：

    1. API 参数 system_prompt（运行时传入）：
    ```python
    options = ClaudeCodeOptions(
        system_prompt="你是一个代码审查专家...",
    )
    ```

    2. CLAUDE.md 文件（项目级持久化）：
    ```
    项目根目录/CLAUDE.md          ← 全局规则
    项目根目录/.claude/CLAUDE.md  ← 全局规则（替代位置）
    子目录/CLAUDE.md              ← 目录级规则（进入该目录时自动加载）
    ```

    关键区别 vs Deep Agents：
    ┌────────────────┬───────────────────┬───────────────────┐
    │                 │ Deep Agents       │ Claude Code SDK   │
    ├────────────────┼───────────────────┼───────────────────┤
    │ 提示入口        │ system_prompt 参数 │ system_prompt 参数 │
    │                 │                   │ + CLAUDE.md 文件   │
    ├────────────────┼───────────────────┼───────────────────┤
    │ 层级结构        │ 单层              │ 多层（全局+目录级） │
    ├────────────────┼───────────────────┼───────────────────┤
    │ 压缩免疫        │ 否                │ 是（CLAUDE.md     │
    │                 │                   │   不会被压缩丢弃） │
    └────────────────┴───────────────────┴───────────────────┘

    CLAUDE.md 的特殊性：
    - 它是 L1 层的一部分，但同时也是 L4 层的"锚点"
    - 当上下文被压缩时，CLAUDE.md 的内容始终保留
    - 相当于 Agent 的"长期记忆中的核心身份"
    """)


# ============================================================
# L2 工具系统 — allowedTools + MCP
# ============================================================

def demo_l2_tool_system():
    """概念演示：Claude Code SDK 的 L2 层"""
    print_section("L2 工具系统：allowedTools + MCP")

    console.print("""
    Claude Code SDK 的工具系统与 Deep Agents 完全不同：

    Deep Agents：你定义 Python 函数 → 注册为工具
    Claude Code SDK：工具是内置的，你只控制"开/关"

    内置工具清单：
    ┌──────────────┬──────────────────────────┐
    │ 工具          │ 功能                      │
    ├──────────────┼──────────────────────────┤
    │ Read         │ 读文件                    │
    │ Write        │ 写文件                    │
    │ Edit         │ 编辑文件                   │
    │ MultiEdit    │ 批量编辑                   │
    │ Bash         │ 执行 shell 命令            │
    │ Glob         │ 文件名搜索                 │
    │ Grep         │ 文件内容搜索               │
    │ WebFetch     │ 获取网页内容               │
    │ WebSearch    │ 网络搜索                   │
    │ Agent        │ 启动子Agent                │
    │ TodoRead/Write│ 待办管理                  │
    └──────────────┴──────────────────────────┘

    控制方式：白名单
    ```python
    options = ClaudeCodeOptions(
        # 只允许这些工具
        allowed_tools=[
            "Read", "Glob", "Grep",        # 只读工具
            "Bash(git log:*)",              # Bash 但只允许 git log
            "mcp__github__create_issue",    # MCP 工具
        ],
    )
    ```

    MCP（Model Context Protocol）扩展：
    ```json
    // .claude/settings.json
    {
      "mcpServers": {
        "github": {
          "command": "npx",
          "args": ["-y", "@modelcontextprotocol/server-github"],
          "env": {"GITHUB_TOKEN": "..."}
        }
      }
    }
    ```
    - MCP 让你可以接入任何外部工具服务器
    - 命名规则：mcp__{server}__{tool}
    - Deep Agents 没有类似的标准化扩展协议
    """)


# ============================================================
# L3 执行编排 — Agent 工具 + Markdown 子Agent
# ============================================================

def demo_l3_orchestration():
    """概念演示：Claude Code SDK 的 L3 层"""
    print_section("L3 执行编排：Agent 工具 + Markdown 子Agent")

    console.print("""
    Claude Code SDK 的子Agent机制：

    1. 内置子Agent类型（直接可用）：
    ```
    Agent(subagent_type="Explore")    → 代码探索专家
    Agent(subagent_type="Plan")       → 规划专家
    Agent(subagent_type="Bash")       → 命令行专家
    ```

    2. 自定义子Agent（通过 Markdown 文件定义）：
    ```
    .claude/agents/reviewer.md
    ```
    ```markdown
    ---
    name: Code Reviewer
    description: 专业代码审查
    allowed_tools:
      - Read
      - Grep
      - Glob
    ---

    你是代码审查专家。审查代码质量、安全性、性能。
    不要修改代码，只提供审查意见。
    ```

    3. SDK 层面的并发子Agent：
    ```python
    # 并发启动多个子Agent
    tasks = []
    for agent_def in ["researcher", "coder", "tester"]:
        tasks.append(
            query(
                prompt=f"执行 {agent_def} 的任务...",
                options=ClaudeCodeOptions(
                    system_prompt=agent_prompts[agent_def],
                    allowed_tools=agent_tools[agent_def],
                )
            )
        )
    # 使用 anyio.create_task_group 并发
    ```

    Deep Agents vs Claude Code SDK 子Agent 对比：
    ┌────────────────┬───────────────────┬───────────────────────┐
    │                 │ Deep Agents       │ Claude Code SDK       │
    ├────────────────┼───────────────────┼───────────────────────┤
    │ 定义方式        │ Python 字典/对象   │ Markdown 文件          │
    │ 调用方式        │ task() 工具        │ Agent() 工具           │
    │ 上下文隔离      │ 自动隔离           │ 自动隔离               │
    │ 嵌套子Agent    │ 支持               │ 支持                   │
    │ 并发           │ 不支持（串行）      │ 支持（多进程）          │
    │ 内置类型        │ 无                 │ Explore/Plan/Bash     │
    └────────────────┴───────────────────┴───────────────────────┘
    """)


# ============================================================
# L4 记忆状态 — 自动压缩 + CLAUDE.md 锚点 + 文件记忆
# ============================================================

def demo_l4_memory():
    """概念演示：Claude Code SDK 的 L4 层"""
    print_section("L4 记忆状态：自动压缩 + CLAUDE.md 锚点")

    console.print("""
    Claude Code SDK 的上下文管理策略：

    自动压缩（~95% 容量触发）：
    ┌─────────────────────────────────────────────────┐
    │  上下文窗口（200K tokens）                        │
    │  ┌───────────────────────────────────────────┐  │
    │  │  CLAUDE.md 内容 ← 压缩免疫！始终保留       │  │
    │  ├───────────────────────────────────────────┤  │
    │  │  system_prompt  ← 也保留                   │  │
    │  ├───────────────────────────────────────────┤  │
    │  │  最近的对话历史  ← 保留                     │  │
    │  ├───────────────────────────────────────────┤  │
    │  │  较早的对话      ← 压缩为摘要               │  │
    │  ├───────────────────────────────────────────┤  │
    │  │  工具结果        ← 大输出自动截断            │  │
    │  └───────────────────────────────────────────┘  │
    └─────────────────────────────────────────────────┘

    文件级记忆（持久化）：
    ```
    项目/.codebuddy/memory/
    ├── user_preferences.md     ← 用户偏好
    ├── project_context.md      ← 项目上下文
    └── MEMORY.md               ← 记忆索引
    ```

    Session Resume（会话恢复）：
    ```python
    # 第一轮
    result = await query("分析项目...", options)
    session_id = result.session_id

    # 第二轮（恢复上一轮的完整上下文）
    result = await query("继续...", ClaudeCodeOptions(
        resume=session_id,
    ))
    ```

    对比 Deep Agents L4 层：
    ┌──────────────┬─────────────────────┬────────────────────────┐
    │               │ Deep Agents          │ Claude Code SDK        │
    ├──────────────┼─────────────────────┼────────────────────────┤
    │ 大输出处理    │ >20K tokens 驱逐    │ 自动截断                │
    │ 压缩触发     │ >85% 容量           │ ~95% 容量               │
    │ 压缩策略     │ 三层渐进式           │ 摘要压缩                │
    │ 锚点         │ 无                  │ CLAUDE.md（压缩免疫）    │
    │ 检查点       │ checkpointer 对象    │ session_id 字符串       │
    │ 持久化       │ 4种 Backend         │ 文件系统 + MEMORY.md    │
    └──────────────┴─────────────────────┴────────────────────────┘
    """)


# ============================================================
# L5 观测评估 — Hooks 系统
# ============================================================

def demo_l5_hooks():
    """概念演示：Claude Code SDK 的 L5 层"""
    print_section("L5 观测评估：Hooks 系统")

    console.print("""
    Claude Code SDK 用 Hooks 替代 Deep Agents 的 Middleware：

    Hooks 配置（.claude/settings.json）：
    ```json
    {
      "hooks": {
        "PreToolUse": [
          {
            "matcher": "Bash",
            "command": "python hooks/validate_bash.py"
          },
          {
            "matcher": "Write",
            "command": "python hooks/check_forbidden_patterns.py"
          }
        ],
        "PostToolUse": [
          {
            "matcher": "*",
            "command": "python hooks/audit_logger.py"
          }
        ],
        "PreCompact": [
          {
            "command": "python hooks/save_important_context.py"
          }
        ],
        "Stop": [
          {
            "command": "python hooks/verify_output.py"
          }
        ]
      }
    }
    ```

    Hook 脚本通过 stdin 接收 JSON，通过 stdout 返回 JSON：

    PreToolUse Hook 示例（validate_bash.py）：
    ```python
    import sys, json

    data = json.load(sys.stdin)
    tool_name = data["tool_name"]
    tool_input = data["tool_input"]

    # 检查是否包含危险命令
    if tool_name == "Bash":
        cmd = tool_input.get("command", "")
        dangerous = ["rm -rf", "drop table", "format"]
        if any(d in cmd.lower() for d in dangerous):
            print(json.dumps({
                "behavior": "deny",
                "message": f"危险命令被阻止: {cmd}"
            }))
            sys.exit(0)

    # 允许执行
    print(json.dumps({"behavior": "allow"}))
    ```

    Hooks vs Middleware：
    ┌──────────────┬───────────────────┬────────────────────┐
    │               │ Deep Agents       │ Claude Code SDK    │
    │               │ (Middleware)      │ (Hooks)            │
    ├──────────────┼───────────────────┼────────────────────┤
    │ 实现语言      │ Python 类         │ 任意语言脚本        │
    │ 配置位置      │ 代码中            │ JSON 配置文件       │
    │ 数据传递      │ 函数参数          │ stdin/stdout JSON  │
    │ 修改能力      │ 直接修改对象       │ 返回指令            │
    │ 灵活性        │ 高（Python全能力） │ 中（跨进程通信）    │
    │ 调试         │ 方便（IDE调试）    │ 需要日志            │
    └──────────────┴───────────────────┴────────────────────┘
    """)


# ============================================================
# L6 约束恢复 — 权限模式 + 预算 + 沙箱
# ============================================================

def demo_l6_guardrails():
    """概念演示：Claude Code SDK 的 L6 层"""
    print_section("L6 约束恢复：权限 + 预算 + 沙箱")

    console.print("""
    Claude Code SDK L6 层的三道防线：

    第一道：permission_mode（全局策略）
    ```python
    options = ClaudeCodeOptions(
        permission_mode="auto",     # Sonnet 分类器自动判断
    )
    ```

    第二道：资源限制（硬约束）
    ```python
    options = ClaudeCodeOptions(
        max_turns=20,              # 最多 20 轮对话
        max_budget_usd=1.0,       # 最多花 $1.0
    )
    ```

    第三道：OS 级沙箱
    - macOS: seatbelt sandbox
    - Linux: 文件系统级隔离
    - 限制网络访问、文件系统访问范围

    三道防线的协同：
    ┌───────────────────────────────────────────────┐
    │  Agent 要执行 `rm -rf /tmp/data`               │
    │    ↓                                           │
    │  第一道：permission_mode                        │
    │  ├─ bypassPermissions → 跳过，交给第二道         │
    │  ├─ auto → Sonnet 分类器评估...                  │
    │  │   "rm -rf" → 高风险 → deny                   │
    │  ├─ default → 弹出审批 → 用户决定                │
    │  └─ plan → 直接阻止（plan模式不执行工具）         │
    │    ↓                                           │
    │  第二道：资源限制                                │
    │  ├─ 超出 max_turns → 强制停止                    │
    │  └─ 超出 max_budget_usd → 强制停止               │
    │    ↓                                           │
    │  第三道：OS 沙箱                                 │
    │  └─ 即使前两道都放行，沙箱仍可能阻止文件访问       │
    └───────────────────────────────────────────────┘
    """)


# ============================================================
# 六层合体：ClaudeCodeOptions 完整参数
# ============================================================

def demo_full_options():
    """概念演示：ClaudeCodeOptions 六层参数全览"""
    print_section("六层合体：ClaudeCodeOptions 完整参数")

    console.print("""
    ```python
    from claude_code_sdk import query, ClaudeCodeOptions

    async for message in query(
        prompt="用户的请求...",
        options=ClaudeCodeOptions(
            # === L1 信息边界 ===
            model="claude-sonnet-4-5-20250929",    # LLM 选择
            system_prompt="你是...",                # 行为规范
            cwd="/path/to/project",                # 工作目录（影响 CLAUDE.md 加载）
            # + CLAUDE.md 文件（自动加载）

            # === L2 工具系统 ===
            allowed_tools=[                        # 工具白名单
                "Read", "Write", "Edit", "Bash",
                "mcp__github__create_issue",
            ],

            # === L3 执行编排 ===
            # Agent 工具内置，无需配置
            # 子Agent 通过 .claude/agents/*.md 定义

            # === L4 记忆状态 ===
            resume="session-id-xxx",               # 恢复会话
            # CLAUDE.md 自动作为压缩锚点
            # 文件记忆通过 memory/ 目录

            # === L5 观测评估 ===
            # Hooks 通过 .claude/settings.json 配置
            # 无 API 参数

            # === L6 约束恢复 ===
            permission_mode="auto",                # 权限模式
            max_turns=20,                          # 轮次限制
            max_budget_usd=1.0,                    # 预算限制
        )
    ):
        ...
    ```

    设计哲学对比：

    Deep Agents："代码即配置"
    - 所有层都通过 Python 代码配置
    - 灵活、可编程、IDE 友好
    - 适合开发者深度定制

    Claude Code SDK："约定优于配置"
    - L1/L5 通过文件配置（CLAUDE.md, settings.json）
    - L2/L3 使用内置工具 + Markdown 子Agent
    - L6 通过 API 参数
    - 简洁、开箱即用、非程序员也能配
    """)


# ============================================================
# 实际运行演示
# ============================================================

async def demo_full_run():
    """实际运行：六层全开"""
    print_section("实际运行：六层全开")

    from claude_code_sdk import query, ClaudeCodeOptions

    console.print("\n[dim]创建一个覆盖多层的任务...[/dim]\n")

    async for message in query(
        prompt="列出当前目录的 Python 文件，并计算它们的总行数",
        options=ClaudeCodeOptions(
            system_prompt="你是代码分析助手。用中文回答。",
            allowed_tools=["Read", "Glob", "Grep", "Bash(wc:*)"],
            max_turns=10,
            max_budget_usd=0.10,
            permission_mode="bypassPermissions",
        )
    ):
        if message.type == "assistant":
            console.print(f"[blue]Agent:[/blue] {message.content[:300]}")
        elif message.type == "result":
            console.print(f"\n[green]结果:[/green]")
            console.print((message.result or "(无)")[:500])
            console.print(f"\n[dim]轮次: {message.num_turns}[/dim]")
            console.print(f"[dim]花费: ${message.total_cost_usd:.4f}[/dim]")


# ============================================================
# 运行
# ============================================================

async def main():
    console.print("[bold]Level 5：完整 Harness（Claude Code SDK）[/bold]\n")
    console.print("本实验整合 L1-L6 六层 Harness：")
    console.print("  L1 信息边界:  system_prompt + CLAUDE.md")
    console.print("  L2 工具系统:  allowedTools + MCP")
    console.print("  L3 执行编排:  Agent 工具 + Markdown 子Agent")
    console.print("  L4 记忆状态:  自动压缩 + CLAUDE.md 锚点 + session resume")
    console.print("  L5 观测评估:  Hooks 系统")
    console.print("  L6 约束恢复:  permission_mode + max_budget/turns + 沙箱\n")

    # 概念演示（无需 API）
    demo_l1_information_boundary()
    demo_l2_tool_system()
    demo_l3_orchestration()
    demo_l4_memory()
    demo_l5_hooks()
    demo_l6_guardrails()
    demo_full_options()

    # API 演示
    try:
        get_anthropic_key()
        # await demo_full_run()   # 取消注释运行
    except ValueError as e:
        console.print(f"\n[dim]{e}[/dim]")
        console.print("[dim]概念演示已完成，实际运行需要 API Key[/dim]")


if __name__ == "__main__":
    anyio.run(main)
