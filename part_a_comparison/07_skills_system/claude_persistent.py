"""
07_skills_system/claude_persistent.py
=====================================
Claude Code SDK 持久指令系统演示

学习要点：
1. CLAUDE.md 的层级结构和加载规则
2. .codebuddy/rules/ 规则扩展目录
3. Hooks 系统（PreToolUse, PostToolUse 等）
4. CLAUDE.md 的锚点机制（免疫上下文压缩）
5. 与 Deep Agents Skills 的核心差异

Harness 层：L1 信息边界层

与 Deep Agents 的核心差异：
- Claude Code SDK: CLAUDE.md 每轮重读，始终存在，不受压缩影响
- Deep Agents: Skills 按需懒加载，省 token 但有遗漏风险
"""
import os
import sys
import tempfile
import shutil

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from utils.logger import print_section, console


# ============================================================
# 第一步：理解 CLAUDE.md 层级结构
# ============================================================
# CLAUDE.md 是 Claude Code SDK 的持久指令文件：
# - 纯 Markdown 格式（无 YAML frontmatter）
# - 支持多层级：用户全局 → 项目级 → 子目录级
# - 所有层级合并注入（不是覆盖）
# - 每轮对话都重新读取，不受上下文压缩影响

CLAUDE_MD_PROJECT = """# 项目指令

## 技术栈
- 后端：Python 3.12 + FastAPI
- 数据库：PostgreSQL 15
- 缓存：Redis 7

## 编码规范
- 使用 ruff 格式化代码
- 类型标注覆盖率 > 90%
- 提交信息使用 Conventional Commits

## 安全规则
- 永远不要在代码中硬编码密钥
- SQL 查询使用参数化，禁止字符串拼接
- API 端点必须验证权限
"""

CLAUDE_MD_SUBDIR = """# src/ 目录规范

## API 设计
- RESTful 风格
- 路径使用 kebab-case
- 响应统一用 {data, error, meta} 格式

## 错误处理
- 使用自定义异常类
- 4xx 错误返回用户友好消息
- 5xx 错误记录详细日志但返回通用消息
"""

RULES_TESTING = """# 测试规范

- 使用 pytest
- 覆盖率目标 80%
- 集成测试放在 tests/integration/
- 禁止 mock 数据库，使用 testcontainers
"""

RULES_DEPLOY = """# 部署规范

- 使用 Docker 多阶段构建
- 镜像基于 python:3.12-slim
- 健康检查端点：/health
- 资源限制：CPU 1 core, Memory 512Mi
"""


# ============================================================
# 第二步：CLAUDE.md 目录结构
# ============================================================

def create_claude_md_structure():
    """创建示例 CLAUDE.md 目录结构"""
    project_dir = tempfile.mkdtemp(prefix="harness_claude_")

    # 项目根目录 CLAUDE.md
    with open(os.path.join(project_dir, "CLAUDE.md"), "w") as f:
        f.write(CLAUDE_MD_PROJECT)

    # 子目录 CLAUDE.md
    src_dir = os.path.join(project_dir, "src")
    os.makedirs(src_dir)
    with open(os.path.join(src_dir, "CLAUDE.md"), "w") as f:
        f.write(CLAUDE_MD_SUBDIR)

    # .codebuddy/rules/ 目录
    rules_dir = os.path.join(project_dir, ".codebuddy", "rules")
    os.makedirs(rules_dir)
    with open(os.path.join(rules_dir, "testing.md"), "w") as f:
        f.write(RULES_TESTING)
    with open(os.path.join(rules_dir, "deploy.md"), "w") as f:
        f.write(RULES_DEPLOY)

    return project_dir


def demo_claude_md_structure():
    """演示 CLAUDE.md 层级结构"""
    print_section("Demo 1：CLAUDE.md 层级结构")

    project_dir = create_claude_md_structure()

    console.print("\n[bold]项目目录结构：[/bold]")
    console.print(f"  {project_dir}/")
    console.print(f"    ├── CLAUDE.md              ← 项目级（始终加载）")
    console.print(f"    ├── .codebuddy/")
    console.print(f"    │   └── rules/")
    console.print(f"    │       ├── testing.md     ← 规则文件（始终加载）")
    console.print(f"    │       └── deploy.md      ← 规则文件（始终加载）")
    console.print(f"    └── src/")
    console.print(f"        └── CLAUDE.md          ← 子目录级（操作 src/ 时加载）")

    console.print("""
[bold]层级加载规则：[/bold]

    ~/CLAUDE.md                    用户全局（所有项目）
         ↓ 合并
    /project/CLAUDE.md             项目级（当前项目）
         ↓ 合并
    /project/.codebuddy/rules/*.md 规则目录（自动扫描）
         ↓ 合并
    /project/src/CLAUDE.md         子目录级（操作该目录时）

    注意：是"合并"不是"覆盖"！所有层级内容拼接在一起
    """)

    console.print("[bold]每轮注入的完整内容（模拟操作 src/ 目录时）：[/bold]")

    total_content = ""
    files = [
        ("项目 CLAUDE.md", os.path.join(project_dir, "CLAUDE.md")),
        ("rules/testing.md", os.path.join(project_dir, ".codebuddy", "rules", "testing.md")),
        ("rules/deploy.md", os.path.join(project_dir, ".codebuddy", "rules", "deploy.md")),
        ("src/CLAUDE.md", os.path.join(project_dir, "src", "CLAUDE.md")),
    ]

    for label, path in files:
        with open(path, "r") as f:
            content = f.read()
        total_content += content
        token_est = len(content) // 4
        console.print(f"  [green]+ {label}[/green] (~{token_est} tokens)")

    total_tokens = len(total_content) // 4
    console.print(f"\n  [bold]总计每轮注入: ~{total_tokens} tokens[/bold]")
    console.print(f"  [dim]无论用户请求什么，这些内容都会注入（不像 Skills 可以跳过）[/dim]")

    shutil.rmtree(project_dir)


# ============================================================
# 第三步：锚点机制（免疫压缩）
# ============================================================

def demo_anchor_mechanism():
    """演示 CLAUDE.md 的锚点机制"""
    print_section("Demo 2：CLAUDE.md 锚点机制（免疫上下文压缩）")

    console.print("""
[bold]上下文压缩时的关键区别：[/bold]

    普通消息:
    ┌──────────────────────────────┐
    │ system prompt                │  ← 压缩时可能被摘要替换
    │ user: 帮我写一个工具类        │
    │ assistant: 好的，我来写...    │  ← 历史对话被压缩
    │ user: 再加一个方法            │
    │ assistant: ...               │  ← 可能被丢弃
    └──────────────────────────────┘

    CLAUDE.md 内容:
    ┌──────────────────────────────┐
    │ ★ CLAUDE.md 内容 ★           │  ← 每轮重新读取文件注入
    │                              │     不是从上下文历史中读取
    │                              │     所以压缩对它无影响
    └──────────────────────────────┘

[bold]实现原理：[/bold]

    # 伪代码：Claude Code SDK Agent Loop
    while True:
        # 每轮都重新读取 CLAUDE.md（不依赖上下文历史）
        claude_md = read_all_claude_md_files()

        # 系统提示 = 基础提示 + CLAUDE.md 内容
        system = base_system_prompt + claude_md

        # 上下文压缩只影响 messages，不影响 system
        if token_count(messages) > 0.95 * max_tokens:
            messages = compress(messages)  # 压缩历史消息
            # system 不变！CLAUDE.md 内容完整保留

        response = api.call(system=system, messages=messages)

[bold]对比 Deep Agents Skills：[/bold]

    Skills 一旦注入到消息历史中，就是普通消息
    → 上下文压缩时可能被摘要或丢弃
    → 必须依赖 Agent 重新加载

    CLAUDE.md 在 system prompt 层面
    → 每轮重新注入
    → 不受消息级别的压缩影响
    """)


# ============================================================
# 第四步：Hooks 系统
# ============================================================

def demo_hooks_system():
    """演示 Hooks 系统"""
    print_section("Demo 3：Hooks 系统（行为扩展）")

    console.print("""
[bold]Hooks 是 Claude Code SDK 的另一个 L1 层机制：[/bold]

    在 Agent 生命周期的关键节点执行自定义 shell 命令

[bold]Hook 类型：[/bold]

    ┌────────────────┬───────────┬────────────────────────────────┐
    │ Hook           │ 时机      │ 典型用途                        │
    ├────────────────┼───────────┼────────────────────────────────┤
    │ PreToolUse     │ 工具执行前│ 验证参数、阻止危险操作           │
    │ PostToolUse    │ 工具执行后│ 审计日志、格式化输出             │
    │ PreCompact     │ 压缩前   │ 归档重要信息到文件                │
    │ Stop           │ Agent 完成│ 验证结果、运行测试               │
    └────────────────┴───────────┴────────────────────────────────┘

[bold]配置方式（.codebuddy/settings.json）：[/bold]

    {
      "hooks": {
        "PreToolUse": [
          {
            "matcher": "Bash",
            "command": "python validate_command.py '$TOOL_INPUT'"
          }
        ],
        "PostToolUse": [
          {
            "matcher": "Write",
            "command": "python lint_file.py '$TOOL_RESULT'"
          }
        ],
        "Stop": [
          {
            "command": "pytest tests/ --tb=short"
          }
        ]
      }
    }

[bold]Hook 返回值影响执行流：[/bold]

    PreToolUse Hook 输出:
    - "approve"  → 跳过权限检查，直接执行
    - "block"    → 阻止执行（可附带原因）
    - 其他/空    → 正常权限流程

[bold]Deep Agents 没有等价的 Hooks 机制：[/bold]

    Deep Agents 通过 middleware 实现类似功能
    但 middleware 是 Python 代码，需要编程
    Hooks 是 shell 命令，运维人员也能配置
    """)


# ============================================================
# 第五步：Claude Code SDK 使用 CLAUDE.md 的代码示例
# ============================================================

def demo_sdk_code():
    """实际 SDK 代码示例"""
    print_section("Demo 4：SDK 代码示例（对比 Skills）")

    console.print("""
[bold]Claude Code SDK — CLAUDE.md 自动生效：[/bold]

    import anyio
    from claude_code_sdk import query, ClaudeCodeOptions

    async def main():
        # CLAUDE.md 不需要任何配置！
        # SDK 自动发现项目中的 CLAUDE.md 并注入
        async for msg in query(
            prompt="帮我重构 src/api.py 的错误处理",
            options=ClaudeCodeOptions(
                system_prompt="你是一个高级 Python 开发者",
                allowed_tools=["Read", "Edit", "Bash"],
                max_turns=10,
            )
        ):
            if msg.type == "result" and msg.subtype == "success":
                print(msg.result)

        # Agent 自动遵循 CLAUDE.md 中的规则：
        # - 使用自定义异常类（来自 src/CLAUDE.md）
        # - 运行 ruff 格式化（来自项目 CLAUDE.md）
        # - 测试用 pytest（来自 rules/testing.md）

    anyio.run(main)

[bold]如果想要动态添加指令（类似 Skills 按需加载）：[/bold]

    # Claude Code SDK 没有内置的懒加载机制
    # 但可以通过 system_prompt 拼接实现类似效果

    # 方式一：根据任务类型拼接不同的 system_prompt
    task_type = detect_task_type(user_prompt)
    extra_instructions = load_instructions(task_type)

    async for msg in query(
        prompt=user_prompt,
        options=ClaudeCodeOptions(
            system_prompt=f"你是一个开发者。\\n\\n{extra_instructions}",
        )
    ):
        pass

    # 方式二：利用 CLAUDE.md 本身的条件指令
    # CLAUDE.md:
    # 当操作数据库相关代码时：
    # - 使用 SQLAlchemy ORM
    # - 禁止原生 SQL
    #
    # 当操作前端代码时：
    # - 使用 React hooks
    # - 禁止 class 组件
    #
    # → 虽然每轮都注入，但 Agent 会根据上下文
    #   只遵循相关的部分

[bold]核心权衡总结：[/bold]

    Deep Agents Skills:
    ✓ 省 token（懒加载）
    ✓ 灵活（任意路径、多后端）
    ✗ 有遗漏风险
    ✗ 可能被上下文压缩

    Claude Code CLAUDE.md:
    ✓ 可靠（每轮重读）
    ✓ 免疫压缩
    ✓ 零配置（自动发现）
    ✗ 始终消耗 token
    ✗ 无法按需加载
    """)


# ============================================================
# 运行所有演示
# ============================================================

if __name__ == "__main__":
    console.print("[bold]Claude Code SDK — 持久指令系统演示[/bold]\n")
    console.print("关键点：")
    console.print("  1. CLAUDE.md 分层合并（全局/项目/子目录/rules）")
    console.print("  2. 每轮重读，不受上下文压缩影响（锚点机制）")
    console.print("  3. Hooks 系统在生命周期节点执行 shell 命令")
    console.print("  4. 零配置 — 放置文件即生效")
    console.print("  5. 权衡：可靠性高但 token 消耗大\n")

    demo_claude_md_structure()
    demo_anchor_mechanism()
    demo_hooks_system()
    demo_sdk_code()
