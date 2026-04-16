"""
07_skills_system/langchain_skills.py
====================================
LangChain Deep Agents Skills 系统演示

学习要点：
1. SKILL.md 文件格式（YAML frontmatter + Markdown 正文）
2. Skills 的懒加载机制（渐进式披露）
3. 通过 files 参数注入技能到 Agent
4. Skills vs AGENTS.md（Memory）的区别
5. Skills 分层覆盖规则（Last One Wins）

Harness 层：L1 信息边界层

与 Claude Code SDK 的核心差异：
- Deep Agents: Skills 按需发现，Agent 判断描述匹配才读取全文
- Claude Code SDK: CLAUDE.md 每轮无条件重读，不受压缩影响
"""
import os
import sys
import tempfile
import shutil

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from utils.logger import print_section, console


# ============================================================
# 第一步：理解 SKILL.md 文件格式
# ============================================================
# SKILL.md 是 Deep Agents 的持久指令文件：
# - YAML frontmatter 定义元数据（name, description, metadata）
# - Markdown 正文包含详细指令
# - Agent 先读描述判断是否相关，再读正文获取完整指令

SKILL_PYTHON_STYLE = """---
name: python-code-style
description: "Python 代码规范和最佳实践。涉及代码风格、类型标注、命名约定时使用。"
metadata:
  author: team
  version: "1.0"
  tags: [python, style, lint]
---

# Python 代码规范

## 命名约定
- 函数和变量：snake_case
- 类名：PascalCase
- 常量：UPPER_SNAKE_CASE
- 私有成员：_leading_underscore

## 类型标注
- 所有公共函数必须有类型标注
- 使用 `from __future__ import annotations` 延迟求值
- 优先使用 `str | None` 而非 `Optional[str]`

## 文档字符串
- 使用 Google 风格 docstring
- 参数用 Args: 块，返回值用 Returns: 块
"""

SKILL_TESTING = """---
name: testing-guidelines
description: "测试编写指南。涉及编写测试、测试策略、mock 使用时使用。"
metadata:
  author: team
  version: "1.0"
  tags: [testing, pytest]
---

# 测试编写指南

## 测试结构
- 使用 pytest（不使用 unittest）
- 文件命名：test_*.py
- 函数命名：test_<被测功能>_<场景>_<预期>

## 断言
- 使用 pytest 原生 assert（不使用 self.assertEqual）
- 复杂对象用 == 对比，不逐字段检查

## Mock 规则
- 只 mock 外部依赖（API、数据库）
- 内部模块不 mock，用真实对象
"""

SKILL_DEPLOY = """---
name: deployment-checklist
description: "部署流程和检查清单。涉及部署、发布、CI/CD 时使用。"
metadata:
  author: ops
  version: "2.0"
  tags: [deploy, ops]
---

# 部署检查清单

## 发布前
1. 所有测试通过
2. CHANGELOG 已更新
3. 版本号已 bump

## 发布中
1. 先部署到 staging 环境
2. 跑冒烟测试
3. 金丝雀发布 10% 流量

## 发布后
1. 监控 error rate 15 分钟
2. 检查关键指标 dashboard
"""


# ============================================================
# 第二步：创建 Skills 目录结构
# ============================================================

def create_skills_directory():
    """创建示例 Skills 目录并写入 SKILL.md 文件"""
    skills_dir = tempfile.mkdtemp(prefix="harness_skills_")

    skills = {
        "py-style": SKILL_PYTHON_STYLE,
        "testing": SKILL_TESTING,
        "deploy": SKILL_DEPLOY,
    }

    for name, content in skills.items():
        skill_path = os.path.join(skills_dir, name)
        os.makedirs(skill_path, exist_ok=True)
        with open(os.path.join(skill_path, "SKILL.md"), "w") as f:
            f.write(content)

    return skills_dir


def demo_skill_structure():
    """演示 Skills 目录结构和文件格式"""
    print_section("Demo 1：SKILL.md 文件格式与目录结构")

    skills_dir = create_skills_directory()

    console.print("\n[bold]Skills 目录结构：[/bold]")
    console.print(f"  {skills_dir}/")
    for d in sorted(os.listdir(skills_dir)):
        console.print(f"    ├── {d}/")
        console.print(f"    │   └── SKILL.md")

    console.print("\n[bold]SKILL.md 格式解析：[/bold]")
    console.print("""
    ┌─────────────────────────────────────┐
    │ ---                                 │  ← YAML frontmatter 开始
    │ name: python-code-style             │  ← 技能名（唯一标识）
    │ description: "Python 代码规范..."    │  ← 描述（Agent 用来判断相关性）
    │ metadata:                           │  ← 可选元数据
    │   author: team                      │
    │   version: "1.0"                    │
    │   tags: [python, style]             │
    │ ---                                 │  ← YAML frontmatter 结束
    │                                     │
    │ # Python 代码规范                    │  ← Markdown 正文（详细指令）
    │ ## 命名约定                          │
    │ - 函数和变量：snake_case             │
    │ ...                                 │
    └─────────────────────────────────────┘
    """)

    console.print("[bold]懒加载流程：[/bold]")
    console.print("  1. Agent 启动时只读取所有 SKILL.md 的 frontmatter（name + description）")
    console.print("  2. 收到用户请求后，Agent 根据 description 判断哪些 Skills 相关")
    console.print("  3. 只读取相关 SKILL.md 的完整正文，注入到上下文")
    console.print("  4. 不相关的 Skills 完全不占用 token")

    shutil.rmtree(skills_dir)


# ============================================================
# 第三步：Skills 注册方式
# ============================================================

def demo_skill_registration():
    """演示 Skills 注册到 Agent 的多种方式"""
    print_section("Demo 2：Skills 注册方式")

    console.print("""
[bold]方式一：通过 skills 参数指定搜索路径[/bold]

    from deepagents import create_deep_agent

    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-6",
        skills=["/project/skills/"],     # Skills 搜索路径
    )

    # Agent 启动时自动扫描该路径下所有 SKILL.md
    # 读取 frontmatter 建立索引，按需加载正文

[bold]方式二：通过 files 参数直接注入[/bold]

    from deepagents.backends.utils import create_file_data

    result = agent.invoke({
        "messages": [{"role": "user", "content": "帮我写一个 Python 工具"}],
        "files": {
            "/skills/py-style/SKILL.md": create_file_data(skill_content),
        }
    })

    # 适合动态生成或从外部加载的技能

[bold]方式三：通过存储后端持久化[/bold]

    from langgraph.store.memory import InMemoryStore

    store = InMemoryStore()

    # 预存 Skills 到 StoreBackend（跨线程持久化）
    store.put(
        ("skills", "py-style"),
        "SKILL.md",
        {"content": skill_content}
    )

    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-6",
        backend=StoreBackend(store=store),
    )

    # Skills 持久化在 Store 中，跨线程可用
    """)


# ============================================================
# 第四步：Skills vs AGENTS.md（Memory）对比
# ============================================================

def demo_skills_vs_memory():
    """演示 Skills 和 AGENTS.md 的区别"""
    print_section("Demo 3：Skills (SKILL.md) vs Memory (AGENTS.md)")

    console.print("""
[bold]两者都在 L1 信息边界层，但定位不同：[/bold]

    AGENTS.md（Memory）           SKILL.md（Skills）
    ┌─────────────────────┐     ┌─────────────────────────┐
    │ 始终注入系统提示      │     │ 按需发现、懒加载          │
    │ 无条件加载           │     │ Agent 判断相关才读取      │
    │ 适合：通用编码约定    │     │ 适合：特定领域知识        │
    │ 如：使用 Go 标准布局  │     │ 如：K8s 部署最佳实践      │
    └─────────────────────┘     └─────────────────────────┘

[bold]实际使用场景：[/bold]

    # AGENTS.md — 团队通用约定（每次都需要）
    项目使用 Go 1.22
    包管理用 go mod
    提交信息用 Conventional Commits
    → 每次对话都注入，因为始终相关

    # SKILL.md — 特定任务指令（按需加载）
    /skills/
      ├── k8s-deploy/SKILL.md     ← 只在部署任务时加载
      ├── sql-optimize/SKILL.md   ← 只在数据库优化时加载
      ├── react-patterns/SKILL.md ← 只在前端开发时加载
      └── api-design/SKILL.md     ← 只在 API 设计时加载

[bold]分层覆盖规则（Last One Wins）：[/bold]

    # 如果多个 SKILL.md 定义了同名指令，后加载的覆盖先加载的
    /skills/base/SKILL.md:    "缩进用 4 空格"
    /skills/go/SKILL.md:     "缩进用 tab"    ← 如果同时加载，后者覆盖
    """)


# ============================================================
# 第五步：对比 Claude Code SDK 的 CLAUDE.md
# ============================================================

def demo_vs_claude_md():
    """对比 Skills 系统和 CLAUDE.md"""
    print_section("Demo 4：Deep Agents Skills vs Claude Code SDK CLAUDE.md")

    console.print("""
[bold]核心机制对比：[/bold]

    ┌──────────────────┬──────────────────────┬─────────────────────────┐
    │                  │ Deep Agents Skills   │ Claude Code CLAUDE.md   │
    ├──────────────────┼──────────────────────┼─────────────────────────┤
    │ 文件格式         │ YAML front + MD body │ 纯 Markdown             │
    │ 加载时机         │ 按需懒加载            │ 每轮重读                │
    │ 上下文压缩       │ 可能被压缩            │ 免疫（锚点机制）         │
    │ Token 消耗       │ 低（只加载相关的）     │ 高（全量每轮注入）       │
    │ 遗漏风险         │ 有（Agent 判断失误）   │ 无（始终存在）           │
    │ 分层             │ 多文件 + Last One Wins│ 目录层级合并             │
    │ 扩展             │ 任意路径              │ .codebuddy/rules/*.md   │
    └──────────────────┴──────────────────────┴─────────────────────────┘

[bold]CLAUDE.md 层级示例：[/bold]

    ~/CLAUDE.md                   ← 用户全局（所有项目生效）
    /project/CLAUDE.md            ← 项目级（当前项目生效）
    /project/src/CLAUDE.md        ← 子目录级（操作该目录时生效）
    /project/.codebuddy/rules/    ← 规则目录（自动加载）

    # 所有层级合并注入（不是覆盖），每轮重读

[bold]实际代码对比：[/bold]
    """)

    console.print("[cyan]Deep Agents — 使用 Skills：[/cyan]")
    console.print("""
    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-6",
        skills=["/skills/"],     # 搜索路径
        system_prompt="你是一个开发助手",
    )
    # Agent 收到 "帮我优化 SQL" → 自动发现并加载 sql-optimize SKILL.md
    # Agent 收到 "帮我写 README"  → 不加载 sql-optimize（无关）
    """)

    console.print("[cyan]Claude Code SDK — 使用 CLAUDE.md：[/cyan]")
    console.print("""
    async for msg in query(
        prompt="帮我优化 SQL",
        options=ClaudeCodeOptions(
            system_prompt="你是一个开发助手",
            # CLAUDE.md 不需要配置 — 自动读取项目中的 CLAUDE.md
            # 无论什么任务，CLAUDE.md 内容都会注入
        )
    ):
        pass
    # CLAUDE.md 里写什么都会每轮注入，包括 SQL 无关的 "提交信息格式" 等
    """)


# ============================================================
# 第六步：完整 Skills 使用示例（可运行）
# ============================================================

def demo_full_skills_workflow():
    """完整的 Skills 工作流演示（模拟）"""
    print_section("Demo 5：完整 Skills 工作流（模拟）")

    skills_dir = create_skills_directory()

    console.print(f"\n[dim]创建 Skills 目录: {skills_dir}[/dim]\n")

    # 模拟 Agent 的 Skills 发现流程
    console.print("[bold]模拟 Agent Skills 发现流程：[/bold]\n")

    # 步骤1：扫描目录建立索引
    console.print("  [yellow]步骤1[/yellow] — 扫描 Skills 目录，读取 frontmatter")
    skill_index = {}
    for skill_name in sorted(os.listdir(skills_dir)):
        skill_file = os.path.join(skills_dir, skill_name, "SKILL.md")
        if os.path.exists(skill_file):
            with open(skill_file, "r") as f:
                content = f.read()
            # 提取 frontmatter 中的 description
            lines = content.split("\n")
            desc = ""
            for line in lines:
                if line.startswith("description:"):
                    desc = line.split(":", 1)[1].strip().strip('"')
                    break
            skill_index[skill_name] = {
                "description": desc,
                "path": skill_file,
                "loaded": False,
            }
            console.print(f"    [green]索引[/green]: {skill_name} → {desc}")

    # 步骤2：模拟用户请求匹配
    user_requests = [
        ("帮我写一个 Python 工具类", ["py-style"]),
        ("帮我写单元测试", ["testing", "py-style"]),
        ("准备部署到生产环境", ["deploy"]),
    ]

    for request, expected_skills in user_requests:
        console.print(f"\n  [yellow]步骤2[/yellow] — 用户请求: [cyan]{request}[/cyan]")
        console.print(f"    Agent 分析请求，匹配 Skills:")
        for name in expected_skills:
            info = skill_index[name]
            console.print(f"      [green]✓ 加载[/green] {name}: {info['description']}")
            info["loaded"] = True

        not_loaded = [n for n, v in skill_index.items() if n not in expected_skills]
        for name in not_loaded:
            console.print(f"      [dim]✗ 跳过[/dim] {name}: {skill_index[name]['description']}")

    # 步骤3：统计 token 节省
    console.print(f"\n  [yellow]步骤3[/yellow] — Token 效率分析:")
    total_tokens = 0
    loaded_tokens = 0
    for name, info in skill_index.items():
        with open(info["path"], "r") as f:
            token_estimate = len(f.read()) // 4  # 粗略估算
        total_tokens += token_estimate
        if info["loaded"]:
            loaded_tokens += token_estimate
    console.print(f"    全量加载: ~{total_tokens} tokens")
    console.print(f"    懒加载（最后一次请求）: ~{loaded_tokens // 3} tokens")
    console.print(f"    [green]节省: ~{100 - (loaded_tokens // 3 * 100 // total_tokens)}%[/green]")

    shutil.rmtree(skills_dir)


# ============================================================
# 第七步：实际可运行的 Agent + Skills 代码
# ============================================================

def demo_runnable_agent():
    """实际可运行的 Agent + Skills 代码模板"""
    print_section("Demo 6：可运行代码模板（需要 API Key）")

    console.print("""
[bold]以下代码在配置 ANTHROPIC_API_KEY 后可直接运行：[/bold]

    from deepagents import create_deep_agent
    from deepagents.backends.utils import create_file_data
    from langgraph.checkpoint.memory import MemorySaver

    # 1. 定义 SKILL.md 内容
    py_skill = \"\"\"---
    name: python-style
    description: "Python 代码规范和最佳实践"
    ---
    # Python 规范
    - 使用 snake_case 命名
    - 所有函数添加类型标注
    - 使用 Google 风格 docstring
    \"\"\"

    # 2. 创建带 Skills 的 Agent
    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-6",
        skills=["/skills/"],              # Skills 搜索路径
        checkpointer=MemorySaver(),
        system_prompt="你是一个 Python 开发助手。遵循 Skills 中定义的编码规范。",
    )

    # 3. 通过 files 注入 Skill 并执行
    result = agent.invoke(
        {
            "messages": [
                {"role": "user", "content": "帮我写一个文件处理工具类"}
            ],
            "files": {
                "/skills/py-style/SKILL.md": create_file_data(py_skill)
            }
        },
        config={"configurable": {"thread_id": "1"}},
    )

    # 4. Agent 会自动：
    #    - 读取 SKILL.md 的 description 判断相关性
    #    - 加载完整内容到上下文
    #    - 按规范生成 snake_case 命名、带类型标注的代码
    print(result["messages"][-1].content)
    """)


# ============================================================
# 运行所有演示
# ============================================================

if __name__ == "__main__":
    console.print("[bold]LangChain Deep Agents — Skills 系统演示[/bold]\n")
    console.print("关键点：")
    console.print("  1. SKILL.md = YAML frontmatter + Markdown 正文")
    console.print("  2. 懒加载：Agent 只在需要时才读取完整内容")
    console.print("  3. 三种注册方式：skills 路径 / files 注入 / Store 持久化")
    console.print("  4. Skills vs AGENTS.md：按需加载 vs 始终注入")
    console.print("  5. 对比 CLAUDE.md：懒加载 vs 每轮重读\n")

    demo_skill_structure()
    demo_skill_registration()
    demo_skills_vs_memory()
    demo_vs_claude_md()
    demo_full_skills_workflow()
    demo_runnable_agent()
