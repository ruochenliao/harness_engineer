"""
06_storage/claude_storage.py
==============================
Claude Code SDK 存储与状态管理演示

学习要点：
1. CLAUDE.md — 核心锚文件（压缩不丢失）
2. Memory 文件 — 持久化记忆系统
3. Session Resume — 会话恢复机制
4. 与 Deep Agents 存储体系的完整对比

Harness 层：L4 记忆与状态层

与 Deep Agents 的核心差异：
- Deep Agents: 4种可插拔后端 + BackendProtocol + 路径路由
- Claude Code SDK: CLAUDE.md 锚文件 + memory 文件 + session resume（约定优于配置）
"""
import os
import sys
import anyio

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from utils.logger import print_section, console


# ============================================================
# 第一步：CLAUDE.md — 核心锚文件
# ============================================================
# CLAUDE.md 是 Claude Code SDK 最重要的存储机制：
#
# 核心特性：
# - 每次对话轮次自动重读
# - 上下文压缩时不会被丢弃（锚文件保护）
# - 支持多级加载：项目根目录 > .claude/ > 子目录
# - 既是配置又是记忆
#
# 这是 Claude Code SDK 的「先天护城河」：
# Deep Agents 没有等价机制，需要用 StoreBackend 模拟

def demo_claude_md():
    """演示 CLAUDE.md 锚文件机制"""
    print_section("Demo 1：CLAUDE.md — 核心锚文件")

    console.print("""
[bold]CLAUDE.md 加载层次：[/bold]

  ┌──────────────────────────────────────────────────┐
  │                 Agent 启动时                       │
  │                                                    │
  │  1. 读取 ~/CLAUDE.md              (全局偏好)       │
  │  2. 读取 项目根/CLAUDE.md          (项目规则)       │
  │  3. 读取 项目根/.claude/CLAUDE.md  (私有规则)       │
  │  4. 读取 子目录/CLAUDE.md          (子模块规则)     │
  │  5. 读取 CLAUDE.local.md           (个人本地规则)   │
  │                                                    │
  │  合并策略：后加载的覆盖先加载的                     │
  └──────────────────────────────────────────────────┘

[bold]CLAUDE.md 的锚点保护：[/bold]

  ┌──────────────────────────────────────────────────┐
  │             上下文压缩时                            │
  │                                                    │
  │  [red]× 历史消息    → 被压缩为摘要[/red]              │
  │  [red]× 工具结果    → 可能被截断[/red]                 │
  │  [green]✓ CLAUDE.md   → 完整保留（锚文件保护）[/green]  │
  │  [green]✓ 系统提示    → 完整保留[/green]                │
  │                                                    │
  │  这意味着：写入 CLAUDE.md 的内容永远不会丢失         │
  └──────────────────────────────────────────────────┘
""")

    console.print("""
[bold cyan]CLAUDE.md 示例内容：[/bold cyan]

[dim]# CLAUDE.md[/dim]

[dim]## 项目概述[/dim]
这是一个 Python 后端项目，使用 FastAPI + PostgreSQL。

[dim]## 代码规范[/dim]
- 使用 ruff 格式化，行宽 100
- 所有 API 端点必须有类型注解
- 测试覆盖率不低于 80%

[dim]## 架构决策[/dim]
- 数据库迁移使用 Alembic
- 认证使用 JWT + OAuth2
- 缓存层使用 Redis，TTL 默认 1 小时

[dim]## 注意事项[/dim]
- 不要修改 migrations/ 下的已有文件
- PR 标题格式：[模块] 简短描述
- 敏感配置在 .env 中，不要硬编码

[bold yellow]关键洞察：[/bold yellow]
  CLAUDE.md 既是"配置文件"也是"长期记忆"。
  放入的内容会持续影响 Agent 行为，即使上下文被压缩。
  这是 Claude Code SDK 最简单却最强大的持久化手段。
""")


# ============================================================
# 第二步：Memory 文件系统 — 结构化持久记忆
# ============================================================
# Claude Code SDK 支持基于文件的记忆系统：
#
# 特点：
# - 存储在 .codebuddy/memory/ 目录下
# - 每个记忆是一个独立的 Markdown 文件
# - 通过 MEMORY.md 索引文件管理
# - 支持分类：user / feedback / project / reference
# - Agent 自动读取相关记忆作为上下文

def demo_memory_system():
    """演示 Memory 文件系统"""
    print_section("Demo 2：Memory 文件系统 — 结构化持久记忆")

    console.print("""
[bold]Memory 系统架构：[/bold]

  .codebuddy/
  └── memory/
      ├── MEMORY.md                 ← 索引文件（自动加载）
      ├── user_role.md              ← 用户画像
      ├── feedback_testing.md       ← 行为反馈
      ├── project_auth_rewrite.md   ← 项目上下文
      └── reference_linear.md       ← 外部引用

[bold]记忆类型：[/bold]

  ┌────────────┬──────────────────────────────────────┐
  │ 类型        │ 用途                                  │
  ├────────────┼──────────────────────────────────────┤
  │ user       │ 用户角色、偏好、技能水平              │
  │ feedback   │ 用户纠正、确认的行为准则              │
  │ project    │ 项目上下文、决策、约束                │
  │ reference  │ 外部系统的指针（URL、文档位置）       │
  └────────────┴──────────────────────────────────────┘
""")

    console.print("""
[bold cyan]记忆文件格式：[/bold cyan]

[dim]--- (frontmatter)[/dim]
[dim]name: user_role[/dim]
[dim]description: 用户是高级 Python 开发工程师，专注后端[/dim]
[dim]type: user[/dim]
[dim]---[/dim]

[dim]用户是高级 Python 工程师，有 8 年经验。[/dim]
[dim]主要使用 FastAPI + PostgreSQL 技术栈。[/dim]
[dim]偏好：简洁代码，避免过度设计。[/dim]

[bold cyan]MEMORY.md 索引格式：[/bold cyan]

[dim]- [用户角色](user_role.md) — 高级 Python 后端工程师[/dim]
[dim]- [测试偏好](feedback_testing.md) — 集成测试不要 mock 数据库[/dim]
[dim]- [认证重写](project_auth_rewrite.md) — 因合规要求重写 auth 中间件[/dim]
[dim]- [Bug 追踪](reference_linear.md) — Linear 项目 INGEST[/dim]

[bold yellow]工作机制：[/bold yellow]
  1. MEMORY.md 索引在每次对话开始时自动加载
  2. Agent 根据当前任务相关性决定是否读取具体记忆文件
  3. 记忆可以在对话中被创建、更新、删除
  4. 记忆文件存储在项目维度 — 不同项目有不同记忆
""")


# ============================================================
# 第三步：Session Resume — 会话恢复
# ============================================================
# Claude Code SDK 支持中断后恢复会话：
#
# 核心机制：
# - 会话历史保存为 JSONL transcript
# - resume 命令列出历史会话
# - 恢复时自动加载上下文摘要
# - 结合 CLAUDE.md 和 memory，实现"有状态"体验
#
# 与 Deep Agents 的对比：
# - Deep Agents: checkpointer + thread_id 精确恢复
# - Claude Code SDK: transcript + summary 近似恢复

def demo_session_resume():
    """演示 Session Resume 机制"""
    print_section("Demo 3：Session Resume — 会话恢复")

    console.print("""
[bold]Session 持久化架构：[/bold]

  ┌─────────────────────────────────────────────────┐
  │                  会话运行中                       │
  │                                                   │
  │  对话消息 ──┬──► 实时处理                         │
  │             └──► 保存到 transcript (.jsonl)       │
  │                                                   │
  │  上下文接近满 ──► 自动压缩（compact）              │
  │                   保留：系统提示 + CLAUDE.md       │
  │                   压缩：历史消息 → 摘要            │
  │                                                   │
  │  会话结束 ──► transcript 完整保存到磁盘            │
  └─────────────────────────────────────────────────┘

  ┌─────────────────────────────────────────────────┐
  │                  会话恢复                          │
  │                                                   │
  │  /resume list      → 列出所有历史会话             │
  │  /resume <id>      → 恢复指定会话                 │
  │                                                   │
  │  恢复时加载：                                      │
  │  1. CLAUDE.md       （最新版本，非会话时快照）     │
  │  2. MEMORY.md       （最新记忆索引）               │
  │  3. transcript 摘要 （压缩后的对话历史）           │
  └─────────────────────────────────────────────────┘
""")

    console.print("""
[bold cyan]SDK 中使用 Session Resume：[/bold cyan]

from claude_code_sdk import query, ClaudeCodeOptions

[dim]# 方式1：通过 CLI 恢复[/dim]
[dim]# $ claude /resume list[/dim]
[dim]# $ claude /resume abc-123[/dim]

[dim]# 方式2：通过 SDK 恢复（指定 session_id）[/dim]
options = ClaudeCodeOptions(
    max_turns=10,
    permission_mode="auto",
    session_id="abc-123",              # ← 指定要恢复的会话
)

async def resume_session():
    messages = []
    async for msg in query(
        prompt="继续上次未完成的工作",
        options=options,
    ):
        messages.append(msg)
    return messages

[bold yellow]注意 — 恢复的精确度差异：[/bold yellow]

  Deep Agents (checkpointer):
  ┌────────────────────────────────────┐
  │ 精确恢复 — graph state 原样还原     │
  │ • 所有变量、状态完整保留            │
  │ • 从断点精确继续                    │
  │ • 适合：HITL 审批流程              │
  └────────────────────────────────────┘

  Claude Code SDK (session resume):
  ┌────────────────────────────────────┐
  │ 近似恢复 — 基于摘要重建上下文       │
  │ • 历史被压缩为摘要                  │
  │ • CLAUDE.md 是最新版（非快照）      │
  │ • 适合：长期项目、多日工作          │
  └────────────────────────────────────┘
""")


# ============================================================
# 第四步：Prompt Caching — 上下文缓存优化
# ============================================================
# Claude Code SDK 利用 Anthropic API 的 prompt caching：
#
# 核心价值：
# - 重复的系统提示和 CLAUDE.md 内容只计费一次
# - 后续轮次的 token 成本大幅降低（缓存命中 90% 折扣）
# - 这是 API 层面的优化，对 Agent 透明

def demo_prompt_caching():
    """演示 Prompt Caching 机制"""
    print_section("Demo 4：Prompt Caching — 上下文缓存优化")

    console.print("""
[bold]Prompt Caching 原理：[/bold]

  第 1 轮对话：
  ┌────────────────────────────────────────────────┐
  │ [系统提示 + CLAUDE.md]  ← 首次发送，全价计费    │
  │ [用户消息]               ← 全价计费              │
  └────────────────────────────────────────────────┘

  第 2+ 轮对话：
  ┌────────────────────────────────────────────────┐
  │ [系统提示 + CLAUDE.md]  ← 缓存命中！90% 折扣   │
  │ [历史消息]               ← 部分缓存              │
  │ [新用户消息]             ← 全价计费              │
  └────────────────────────────────────────────────┘

  缓存效果（以 10 轮对话为例）：
  ┌───────────┬────────────┬────────────┐
  │           │ 无缓存      │ 有缓存      │
  ├───────────┼────────────┼────────────┤
  │ 系统提示  │ 10x 全价    │ 1x全价+9x折│
  │ 总成本    │ ~$1.00      │ ~$0.30     │
  │ 节省      │ —           │ ~70%       │
  └───────────┴────────────┴────────────┘

[bold yellow]设计启示：[/bold yellow]
  将重要的、不经常变化的内容放在 CLAUDE.md 中：
  - 每轮都会重新发送（锚文件保护）
  - 但通过 prompt caching 不会重复计费
  - 一举两得：持久化 + 经济性
""")


# ============================================================
# 第五步：完整对比 — Deep Agents vs Claude Code SDK 存储
# ============================================================

def demo_comparison():
    """完整对比两个框架的存储体系"""
    print_section("Demo 5：完整对比 — 存储体系差异总结")

    console.print("""
[bold]存储能力对比矩阵：[/bold]

  ┌──────────────────┬──────────────────────┬─────────────────────┐
  │ 能力              │ Deep Agents          │ Claude Code SDK      │
  ├──────────────────┼──────────────────────┼─────────────────────┤
  │ [bold]短期状态[/bold]        │ StateBackend         │ 会话内消息历史        │
  │                   │ + checkpointer       │                      │
  ├──────────────────┼──────────────────────┼─────────────────────┤
  │ [bold]持久化锚点[/bold]      │ 无等价机制            │ CLAUDE.md（压缩保护） │
  ├──────────────────┼──────────────────────┼─────────────────────┤
  │ [bold]结构化记忆[/bold]      │ StoreBackend         │ Memory 文件系统       │
  │                   │ + namespace          │ + MEMORY.md 索引     │
  ├──────────────────┼──────────────────────┼─────────────────────┤
  │ [bold]文件操作[/bold]        │ FilesystemBackend    │ Write/Edit 工具       │
  │                   │ (需显式启用)          │ (内置能力)            │
  ├──────────────────┼──────────────────────┼─────────────────────┤
  │ [bold]跨会话共享[/bold]      │ StoreBackend         │ session resume        │
  │                   │ + thread_id          │ + transcript 摘要    │
  ├──────────────────┼──────────────────────┼─────────────────────┤
  │ [bold]混合路由[/bold]        │ CompositeBackend     │ 无                    │
  ├──────────────────┼──────────────────────┼─────────────────────┤
  │ [bold]自定义扩展[/bold]      │ BackendProtocol      │ 无                    │
  ├──────────────────┼──────────────────────┼─────────────────────┤
  │ [bold]成本优化[/bold]        │ 无内置机制            │ Prompt Caching        │
  ├──────────────────┼──────────────────────┼─────────────────────┤
  │ [bold]恢复精度[/bold]        │ 精确恢复（state）     │ 近似恢复（摘要）      │
  └──────────────────┴──────────────────────┴─────────────────────┘

[bold]设计哲学差异：[/bold]

  Deep Agents:     "程序员的存储" — 可插拔、可组合、可扩展
  ┌──────────────────────────────────────────────────────────┐
  │  • 你选择后端 → 你控制数据流向                            │
  │  • 你实现协议 → 你接入任何存储系统                        │
  │  • 你配置路由 → 你决定什么数据存在哪里                    │
  │  • 灵活但复杂，需要理解架构才能用好                       │
  └──────────────────────────────────────────────────────────┘

  Claude Code SDK: "约定优于配置" — 简单、直觉、开箱即用
  ┌──────────────────────────────────────────────────────────┐
  │  • 写 CLAUDE.md → 自动持久化、自动保护                    │
  │  • 用 memory → 自动索引、自动关联                         │
  │  • 用 resume → 自动恢复、自动压缩                         │
  │  • 简单但有限，超出约定范围则没有扩展手段                  │
  └──────────────────────────────────────────────────────────┘

[bold]选择建议：[/bold]
  • 需要自定义存储/复杂数据路由 → Deep Agents
  • 需要简单持久化/快速上手     → Claude Code SDK
  • 需要精确中断恢复            → Deep Agents (checkpointer)
  • 需要成本优化                → Claude Code SDK (prompt caching)
""")


# ============================================================
# 主函数
# ============================================================

if __name__ == "__main__":
    console.print("[bold magenta]=" * 60)
    console.print("[bold magenta]Claude Code SDK — 存储与状态管理演示")
    console.print("[bold magenta]=" * 60)
    console.print()

    demo_claude_md()
    demo_memory_system()
    demo_session_resume()
    demo_prompt_caching()
    demo_comparison()

    console.print("\n[bold green]✓ 所有存储演示完成！[/bold green]")
    console.print("[dim]Part A 对比学习全部完成。下一步：Part C 实战驱动模块[/dim]")
