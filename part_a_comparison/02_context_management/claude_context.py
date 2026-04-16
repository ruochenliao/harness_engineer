"""
02_context_management/claude_context.py
=======================================
Claude Code SDK 上下文管理演示

学习要点：
1. 自动压缩机制（~95% 触发）
2. compact_boundary 消息检测
3. CLAUDE.md 锚点 — 关键信息不受压缩影响
4. Prompt Caching — 跨轮次缓存不变内容
5. 上下文管理的局限性和缓解策略

Harness 层：L4 记忆与状态层

与 Deep Agents 的核心差异：
- Deep Agents: 可配置的三层渐进式，大输出卸载到文件可恢复
- Claude Code SDK: 自动压缩不可配置，但 CLAUDE.md 锚点是独特优势
"""
import os
import sys
import anyio

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from claude_code_sdk import query, ClaudeCodeOptions
from utils.config import get_anthropic_key
from utils.logger import print_section, console


# ============================================================
# 第一步：理解自动压缩机制
# ============================================================
# Claude Code SDK 的上下文管理是内置且自动的：
#
# 1. 监控 token 使用量
# 2. 达到 ~95-98% 时自动触发压缩
# 3. 摘要较早的历史记录
# 4. 保留最近的交换和关键决策
# 5. 移除图片和 PDF 内容
# 6. 发出 compact_boundary 信号
#
# 关键信号：
#   { type: "system", subtype: "compact_boundary" }
#   表示压缩刚刚发生，之前的上下文已被摘要替换


async def demo_detect_compaction():
    """演示检测上下文压缩事件"""
    print_section("Demo 1：检测上下文压缩（compact_boundary）")

    console.print("\n[dim]发送一个会产生大量输出的任务，观察是否触发压缩[/dim]")
    console.print("[dim]注意：压缩通常在长对话或大量工具输出后才会触发[/dim]\n")

    compaction_detected = False

    async for message in query(
        prompt=(
            "请执行以下操作：\n"
            "1. 列出 /usr/lib 目录下的所有文件（前100个）\n"
            "2. 读取 /etc/os-release 文件内容\n"
            "3. 总结你找到的信息"
        ),
        options=ClaudeCodeOptions(
            system_prompt="你是一个系统分析助手。用中文回答。",
            allowed_tools=["Bash", "Read", "Glob"],
            max_turns=5,
            permission_mode="bypassPermissions",
        )
    ):
        # 检测压缩信号
        if message.type == "system" and getattr(message, "subtype", None) == "compact_boundary":
            compaction_detected = True
            console.print("[bold red]>>> 检测到 compact_boundary！上下文已被压缩 <<<[/bold red]")

        elif message.type == "result":
            if message.subtype == "success":
                console.print(f"\n[green]结果:[/green] {message.result[:300]}...")
            console.print(f"[dim]轮次: {message.num_turns} | 费用: ${message.total_cost_usd:.4f}[/dim]")

    if not compaction_detected:
        console.print("\n[yellow]本次对话未触发压缩（对话太短）[/yellow]")
        console.print("[dim]提示：压缩通常需要对话接近上下文窗口上限才会触发[/dim]")


# ============================================================
# 第二步：CLAUDE.md 锚点机制
# ============================================================

async def demo_claude_md_anchor():
    """演示 CLAUDE.md 锚点概念"""
    print_section("Demo 2：CLAUDE.md 锚点（概念演示）")

    console.print("""
[bold]CLAUDE.md 是 Claude Code SDK 独有的上下文锚点机制：[/bold]

  核心特性：
  1. 项目根目录下的 CLAUDE.md 文件
  2. Agent 每轮都会重新读取
  3. 不受上下文压缩影响（即使历史被摘要，CLAUDE.md 内容不变）
  4. 适合存放关键的持久化指令

  典型用法：
  ┌─────────────────────────────────────┐
  │ # CLAUDE.md                         │
  │                                     │
  │ ## 项目规范                          │
  │ - 使用 Python 3.11+                 │
  │ - 遵循 PEP 8 风格                   │
  │ - 所有公共函数必须有 docstring       │
  │                                     │
  │ ## 已知问题                          │
  │ - database.py 第 42 行有并发 bug     │
  │ - 不要修改 config.py 的默认值        │
  │                                     │
  │ ## 压缩后仍需保留的信息              │
  │ - 当前任务目标：重构支付模块          │
  │ - 已完成：用户认证、订单创建          │
  │ - 待完成：支付集成、通知系统          │
  └─────────────────────────────────────┘

  为什么这是 Claude Code SDK 的独特优势？
  - Deep Agents 压缩后信息可能丢失（虽然写入了文件，但 Agent 可能忘记去读）
  - CLAUDE.md 是自动注入的，Agent 不需要主动去"回忆"

[bold]对比 Deep Agents：[/bold]

  Deep Agents 没有等效的锚点机制
  缓解方案：
  1. 使用 StoreBackend 持久化关键信息
  2. 在 system_prompt 中写入核心指令（但受 token 限制）
  3. 使用 Skills 系统（SKILL.md）扩展指令
    """)


# ============================================================
# 第三步：Prompt Caching 优化
# ============================================================

async def demo_prompt_caching():
    """演示 Prompt Caching 概念"""
    print_section("Demo 3：Prompt Caching（概念演示）")

    console.print("""
[bold]Prompt Caching 是 Claude Code SDK 的性能优化机制：[/bold]

  工作原理：
  1. 系统提示、工具定义、CLAUDE.md 内容 → 跨轮次不变
  2. 这些内容只在首次请求时支付完整 token 费用
  3. 后续轮次自动使用缓存，显著降低延迟和成本
  4. 约 10x 速度提升和成本降低

  自动处理：
  - Anthropic 模型自动启用
  - 非 Anthropic 模型自动跳过
  - 无需手动配置

  场景效果：
  ┌──────────────────────────────────────────┐
  │ 轮次 1: system_prompt(5K) → 完整计费      │
  │ 轮次 2: system_prompt(5K) → 缓存命中       │
  │ 轮次 3: system_prompt(5K) → 缓存命中       │
  │ ...                                       │
  │ 节省: (N-1) × 5K tokens 的处理时间和费用   │
  └──────────────────────────────────────────┘

[bold]对比 Deep Agents：[/bold]

  Deep Agents 也支持 Anthropic 的 Prompt Caching（通过 LangChain 的 Anthropic 集成）
  但需要手动配置 cache_control 标记
  Claude Code SDK 是完全自动的
    """)


# ============================================================
# 第四步：上下文管理最佳实践
# ============================================================

async def demo_best_practices():
    """上下文管理最佳实践"""
    print_section("Demo 4：上下文管理最佳实践")

    console.print("""
[bold]Smart Zone vs Dumb Zone:[/bold]

  上下文利用率 0~40% → Smart Zone（推理准确、输出高质量）
  上下文利用率 >40%  → Dumb Zone（幻觉增多、格式混乱）

[bold]Claude Code SDK 缓解策略：[/bold]

  1. CLAUDE.md 锚点
     关键信息写入 CLAUDE.md → 每轮重读 → 不丢失

  2. Sub-agent 隔离
     复杂子任务 → 委派给独立 Agent → 只返回摘要
     主 Agent 上下文不被子任务污染

  3. 提前触发压缩
     CLAUDE_AUTOCOMPACT_PCT_OVERRIDE=50
     在 50% 时就开始压缩，保持在 Smart Zone

  4. 摘要保留规则
     在 CLAUDE.md 中指定：
     "压缩时请保留：任务目标、已完成步骤、关键决策"

[bold]Deep Agents 缓解策略：[/bold]

  1. 工具结果卸载
     大输出自动写入文件 → Agent 按需读取 → 减轻上下文负担

  2. CompositeBackend 分层存储
     临时数据 → StateBackend
     重要数据 → StoreBackend（跨会话持久）

  3. 子 Agent 上下文隔离
     task() 委派 → 子 Agent 独立上下文 → 只返回摘要

  4. 手动管理（system_prompt 指导）
     "当信息量较大时，先写入文件再引用"
    """)


# ============================================================
# 运行所有演示
# ============================================================

async def main():
    console.print("[bold]Claude Code SDK — 上下文管理演示[/bold]\n")
    console.print("核心机制：")
    console.print("  1. 自动压缩 — ~95% 时摘要较早历史")
    console.print("  2. CLAUDE.md 锚点 — 关键信息不受压缩影响")
    console.print("  3. Prompt Caching — 跨轮次缓存不变内容")
    console.print("  4. compact_boundary 信号 — 检测压缩事件\n")

    try:
        get_anthropic_key()
        await demo_detect_compaction()
    except ValueError as e:
        console.print(f"[red]{e}[/red]")

    # 概念演示无需 API
    await demo_claude_md_anchor()
    await demo_prompt_caching()
    await demo_best_practices()


if __name__ == "__main__":
    anyio.run(main)
