"""
level_3_multi_agent/langchain_multi.py
=======================================
LangChain Deep Agents 多 Agent 协作实战

学习目标：
1. 定义多个专业子 Agent（researcher, coder, reviewer）
2. 理解主 Agent 如何通过 task() 工具委派任务
3. 观察子 Agent 的上下文隔离机制
4. 学习子 Agent 配置的最佳实践

Harness 层：L3 执行编排层

核心概念：
- 主 Agent 是"协调者"，负责拆解任务和综合结果
- 子 Agent 是"专家"，各自处理擅长的部分
- 每个子 Agent 有独立上下文窗口，不会污染主 Agent
- 子 Agent 完成后只返回摘要，大幅节省主 Agent 的上下文
"""
import os
import sys
from typing import Literal

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from utils.config import get_anthropic_key, get_tavily_key
from utils.logger import print_section, console


# ============================================================
# 第一步：定义专业子 Agent
# ============================================================
# 子 Agent 用字典定义，关键字段：
# - name: 子 Agent 名称（主 Agent 用 task(name=...) 调用）
# - description: 描述（主 Agent 用来判断该委派给谁）
# - system_prompt: 角色定义（详细的行为指导）
# - tools: 该子 Agent 可用的工具（最小化原则）
# - model: 可选——覆盖主 Agent 的模型

def create_research_team():
    """创建研究团队的子 Agent 配置"""

    from tavily import TavilyClient
    tavily = TavilyClient(api_key=get_tavily_key())

    def web_search(query: str, max_results: int = 5) -> str:
        """搜索互联网获取信息。

        Args:
            query: 搜索关键词
            max_results: 返回结果数量
        """
        results = tavily.search(query, max_results=max_results)
        output = []
        for r in results.get("results", []):
            output.append(f"- {r.get('title', '')}: {r.get('content', '')[:200]}")
        return "\n".join(output) if output else "未找到结果"

    # ---- 子 Agent 1: 研究员 ----
    # 职责：搜索和收集信息
    # 工具：只给搜索工具（最小化原则）
    researcher = {
        "name": "researcher",
        "description": "研究员：擅长搜索和收集信息。当需要查找资料、调研主题时委派给它。",
        "system_prompt": (
            "你是一个专业的研究员。你的工作是：\n"
            "1. 根据任务描述搜索相关信息\n"
            "2. 筛选和验证信息的可靠性\n"
            "3. 整理成结构化的研究笔记\n"
            "\n"
            "输出格式：\n"
            "- 关键发现（3-5 条）\n"
            "- 数据来源\n"
            "- 不确定的地方标注 [待验证]\n"
            "\n"
            "重要：输出要简洁（<500字），因为结果会传回主 Agent。"
        ),
        "tools": [web_search],
    }

    # ---- 子 Agent 2: 编码员 ----
    # 职责：根据研究结果编写代码
    # 工具：文件系统工具（内置，无需额外配置）
    coder = {
        "name": "coder",
        "description": "编码员：擅长编写 Python 代码。当需要实现功能、写脚本时委派给它。",
        "system_prompt": (
            "你是一个高级 Python 开发者。你的工作是：\n"
            "1. 根据任务描述和需求编写代码\n"
            "2. 代码必须有完整的注释\n"
            "3. 遵循 PEP 8 规范\n"
            "4. 包含基本的错误处理\n"
            "\n"
            "输出格式：直接返回代码和简短说明。"
        ),
        "tools": [],  # 内置文件系统工具足够
    }

    # ---- 子 Agent 3: 审查员 ----
    # 职责：审查代码质量
    # 工具：无（只需要分析传入的代码文本）
    reviewer = {
        "name": "reviewer",
        "description": "代码审查员：擅长代码审查。当需要检查代码质量、发现问题时委派给它。",
        "system_prompt": (
            "你是一个资深的代码审查员。你的工作是：\n"
            "1. 检查代码的正确性和健壮性\n"
            "2. 检查安全性问题（注入、XSS 等）\n"
            "3. 检查代码风格和可维护性\n"
            "4. 提出改进建议\n"
            "\n"
            "输出格式：\n"
            "- 问题列表（按严重程度排序）\n"
            "- 改进建议\n"
            "- 总体评分（1-10）"
        ),
        "tools": [],
    }

    return [researcher, coder, reviewer], [web_search]


# ============================================================
# 第二步：创建主 Agent 并运行协作任务
# ============================================================

def demo_team_collaboration():
    """演示：研究 + 编码 + 审查的三角色协作"""
    print_section("实战：三角色 Agent 协作")

    from deepagents import create_deep_agent

    subagents, tools = create_research_team()

    # 主 Agent：协调者
    # - 拆解用户需求为子任务
    # - 通过 task() 工具委派给合适的子 Agent
    # - 综合各子 Agent 的结果
    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-5-20250929",
        tools=tools,          # 主 Agent 也可以直接使用工具
        subagents=subagents,  # 注册三个子 Agent
        system_prompt=(
            "你是一个项目经理，协调研究团队完成任务。\n"
            "\n"
            "你的团队成员：\n"
            "- researcher: 研究员，负责搜索和收集信息\n"
            "- coder: 编码员，负责编写代码\n"
            "- reviewer: 审查员，负责代码审查\n"
            "\n"
            "工作流程：\n"
            "1. 先用 write_todos 制定计划\n"
            "2. 委派 researcher 收集信息\n"
            "3. 委派 coder 根据研究结果编写代码\n"
            "4. 委派 reviewer 审查代码\n"
            "5. 综合所有结果给用户\n"
            "\n"
            "使用 task(name='researcher', description='...') 委派任务。\n"
            "用中文回答。"
        ),
    )

    task = (
        "请帮我完成以下任务：\n"
        "1. 研究 Python 中最流行的 Web 框架（FastAPI vs Flask vs Django）\n"
        "2. 编写一个 FastAPI 的 Hello World 示例\n"
        "3. 审查这段代码的质量"
    )
    console.print(f"\n[dim]用户: {task}[/dim]\n")

    result = agent.invoke({
        "messages": [{"role": "user", "content": task}]
    })

    console.print(f"\n[green]项目经理的综合报告:[/green]")
    console.print(result["messages"][-1].content)


# ============================================================
# 第三步：理解上下文隔离（概念演示）
# ============================================================

def demo_context_isolation_concept():
    """概念演示：子 Agent 的上下文隔离"""
    print_section("Demo：子 Agent 上下文隔离（概念演示）")

    console.print("""
    子 Agent 的上下文隔离机制：

    ┌─────────────────────────────────────┐
    │  主 Agent 上下文                      │
    │  [系统提示] [用户消息] [之前的对话]     │
    │                                       │
    │  主 Agent 调用: task(                  │
    │    name="researcher",                 │
    │    description="搜索 FastAPI 信息"     │
    │  )                                    │
    │  ↓                                    │
    │  ┌─────────────────────────────┐      │
    │  │  子 Agent 上下文（独立！）     │      │
    │  │  [子Agent系统提示]            │      │
    │  │  [任务描述="搜索 FastAPI..."]  │      │
    │  │  ← 不继承主Agent的messages    │      │
    │  │  ← 不继承主Agent的todos       │      │
    │  │  ← 有自己的工具集             │      │
    │  │  → 执行搜索                   │      │
    │  │  → 生成摘要报告               │      │
    │  └──────────────┬──────────────┘      │
    │                 ↓                      │
    │  主 Agent 收到: "摘要: FastAPI 是..."   │
    │  ← 只有摘要，不是完整的搜索结果          │
    │  ← 大幅节省主 Agent 的上下文空间         │
    └─────────────────────────────────────┘

    为什么隔离很重要？
    1. 子 Agent 的大量搜索结果不会填满主 Agent 的上下文
    2. 每个子 Agent 可以使用不同的模型（如用便宜模型做搜索）
    3. 子 Agent 的"思考过程"不会干扰主 Agent 的决策
    4. 可以并行运行多个子 Agent（互不干扰）
    """)


# ============================================================
# 运行
# ============================================================

if __name__ == "__main__":
    console.print("[bold]Level 3：多 Agent 协作（LangChain Deep Agents）[/bold]\n")
    console.print("本实验演示如何用子 Agent 实现分工协作：")
    console.print("  researcher → 搜索信息")
    console.print("  coder      → 编写代码")
    console.print("  reviewer   → 审查质量\n")

    try:
        get_anthropic_key()
        demo_context_isolation_concept()  # 概念演示（无需 API）
        # demo_team_collaboration()       # 需要 API + TAVILY_KEY
    except ValueError as e:
        console.print(f"[red]{e}[/red]")
