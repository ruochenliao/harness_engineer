"""
06_storage/langchain_storage.py
================================
LangChain Deep Agents 存储后端演示

学习要点：
1. StateBackend — LangGraph 内置状态管理（短期、单次运行）
2. FilesystemBackend — 本地文件系统读写（持久化到磁盘）
3. StoreBackend — 跨线程/跨会话的长期记忆
4. CompositeBackend — 路径路由，混合多种后端
5. BackendProtocol — 自定义后端协议

Harness 层：L4 记忆与状态层

与 Claude Code SDK 的核心差异：
- Deep Agents: 4种可插拔后端 + BackendProtocol + 路径路由
- Claude Code SDK: CLAUDE.md 锚文件 + memory 文件 + session resume
"""
import os
import sys
import uuid
import json
from typing import Any, Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from utils.logger import print_section, console


# ============================================================
# 第一步：StateBackend — 短期状态管理
# ============================================================
# StateBackend 是 Deep Agents 最基础的后端，基于 LangGraph State：
#
# 特点：
# - 存活于单次 agent 运行内
# - 可通过 checkpointer 持久化到磁盘/数据库
# - 与 LangGraph 的 graph state 完全兼容
# - 中断恢复时自动恢复状态
#
# 典型场景：
# - 记录当前对话中的中间结果
# - 保存 TODO 列表（TodoListMiddleware 使用此后端）
# - 中断恢复时的断点状态

def demo_state_backend():
    """演示 StateBackend（短期状态）"""
    print_section("Demo 1：StateBackend — 短期状态管理")

    try:
        from deepagents import create_deep_agent
        from utils.config import get_anthropic_key
    except ImportError:
        console.print("[yellow]deepagents 未安装，使用概念演示[/yellow]\n")

    # === 概念：StateBackend 本质是 LangGraph 的 graph state ===
    console.print("""
[bold]StateBackend 架构：[/bold]

  ┌─────────────────────────────────────────────────┐
  │              LangGraph State                     │
  │  ┌──────────────┬──────────────┬──────────────┐ │
  │  │   messages    │   todos      │   metadata   │ │
  │  │  (对话历史)    │ (任务列表)    │  (运行上下文)  │ │
  │  └──────────────┴──────────────┴──────────────┘ │
  │                                                  │
  │  ┌──────────────────────────────────────────┐   │
  │  │         MemorySaver / SqliteSaver         │   │
  │  │        (可选的 checkpointer 持久化)        │   │
  │  └──────────────────────────────────────────┘   │
  └─────────────────────────────────────────────────┘

  State 生命周期：
  - 无 checkpointer → 仅在当前 invoke 内存活
  - 有 checkpointer → 中断后可恢复，跨 invoke 保持
""")

    # === 关键代码：配置 StateBackend ===
    console.print("""
[bold cyan]关键代码：使用 checkpointer 持久化状态[/bold cyan]

[dim]# 1. 内存持久化（开发/测试用）[/dim]
from langgraph.checkpoint.memory import MemorySaver

agent = create_deep_agent(
    model="anthropic:claude-sonnet-4-20250514",
    tools=[...],
    checkpointer=MemorySaver(),       # ← 状态保存到内存
)

[dim]# 2. SQLite 持久化（生产推荐）[/dim]
from langgraph.checkpoint.sqlite import SqliteSaver

with SqliteSaver.from_conn_string("state.db") as saver:
    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-20250514",
        tools=[...],
        checkpointer=saver,           # ← 状态保存到 SQLite
    )

[dim]# 3. 恢复已有状态（中断后继续）[/dim]
config = {"configurable": {"thread_id": "my-session-123"}}

[dim]# 首次运行[/dim]
result = agent.invoke({"messages": [("user", "做个计划")]}, config)

[dim]# 中断后恢复 — 自动加载之前的状态[/dim]
result = agent.invoke(None, config)   # ← 传 None，从 checkpoint 恢复
""")


# ============================================================
# 第二步：FilesystemBackend — 文件系统持久化
# ============================================================
# FilesystemBackend 让 Agent 直接读写本地文件：
#
# 特点：
# - 基于 FilesystemMiddleware 自动注册工具
# - 支持 read_file / write_file / list_directory 等
# - 可配置 base_path 和 allowed_paths 限制范围
# - 数据直接存为文件，可被外部程序访问
#
# 与 Claude Code SDK 的对比：
# - Deep Agents: FilesystemBackend 是可选模块，需要显式启用
# - Claude Code SDK: 文件操作是核心能力，默认可用

def demo_filesystem_backend():
    """演示 FilesystemBackend（文件系统读写）"""
    print_section("Demo 2：FilesystemBackend — 文件系统持久化")

    console.print("""
[bold]FilesystemBackend 架构：[/bold]

  ┌───────────────────────────────────────────────┐
  │            FilesystemMiddleware                 │
  │  ┌─────────┬─────────┬──────────────────────┐ │
  │  │read_file│write_file│list_directory        │ │
  │  └────┬────┴────┬────┴──────────┬───────────┘ │
  │       │         │               │              │
  │  ┌────▼─────────▼───────────────▼───────────┐ │
  │  │          FilesystemBackend                 │ │
  │  │    base_path = "./workspace"               │ │
  │  │    allowed_paths = ["./workspace/**"]      │ │
  │  └──────────────┬────────────────────────────┘ │
  └─────────────────┼──────────────────────────────┘
                    │
            ┌───────▼───────┐
            │  本地文件系统   │
            │  ./workspace/  │
            └───────────────┘

  特点：
  - 自动工具注册 — middleware 会注入文件操作工具
  - 路径安全 — allowed_paths 防止逃逸
  - 透明持久化 — 文件可被外部程序直接访问
""")

    console.print("""
[bold cyan]关键代码：配置 FilesystemBackend[/bold cyan]

from deepagents import create_deep_agent
from deepagents.middleware import FilesystemMiddleware

[dim]# 方式1：使用默认 FilesystemMiddleware[/dim]
agent = create_deep_agent(
    model="anthropic:claude-sonnet-4-20250514",
    tools=[...],
    middleware=[
        FilesystemMiddleware(
            base_path="./workspace",           # 根目录
            allowed_paths=["./workspace/**"],   # 允许访问的路径 glob
        )
    ],
)

[dim]# 方式2：通过 backend 参数配置[/dim]
from deepagents.backends import FilesystemBackend

agent = create_deep_agent(
    model="anthropic:claude-sonnet-4-20250514",
    tools=[...],
    backend=FilesystemBackend(
        base_path="./workspace",
        read_only=False,                       # 允许写入
        max_file_size=1_000_000,               # 限制单文件大小
    ),
)

[dim]# Agent 运行后可以自动读写文件[/dim]
result = agent.invoke({
    "messages": [("user", "读取 config.yaml 并总结内容")]
})
[dim]# → Agent 会自动调用 read_file("workspace/config.yaml")[/dim]
""")


# ============================================================
# 第三步：StoreBackend — 跨会话长期记忆
# ============================================================
# StoreBackend 是 Deep Agents 最强大的后端：
#
# 核心能力：
# - 跨线程（thread）共享数据 — 不同对话间共享知识
# - 命名空间（namespace）隔离 — 按用户/项目/主题分类
# - 基于 LangGraph Store API（InMemoryStore / 外部数据库）
# - 支持语义搜索（向量嵌入 + 相似度检索）
#
# 这是 Deep Agents 独有的能力，Claude Code SDK 没有对等实现

def demo_store_backend():
    """演示 StoreBackend（跨会话长期记忆）"""
    print_section("Demo 3：StoreBackend — 跨会话长期记忆")

    console.print("""
[bold]StoreBackend 架构：[/bold]

  Thread A (对话1)          Thread B (对话2)
  ┌────────────────┐       ┌────────────────┐
  │  Agent invoke   │       │  Agent invoke   │
  │  thread_id: A   │       │  thread_id: B   │
  └───────┬────────┘       └───────┬────────┘
          │                         │
          │    ┌────────────────┐   │
          └───►│  StoreBackend  │◄──┘
               │                │
               │  namespace:    │
               │  ┌───────────┐ │
               │  │ ("user",   │ │  ← 按用户存储偏好
               │  │  "prefs")  │ │
               │  ├───────────┤ │
               │  │ ("project",│ │  ← 按项目存储知识
               │  │  "notes")  │ │
               │  ├───────────┤ │
               │  │ ("shared", │ │  ← 全局共享数据
               │  │  "facts")  │ │
               │  └───────────┘ │
               └───────┬────────┘
                       │
               ┌───────▼────────┐
               │  InMemoryStore  │  ← 开发测试
               │  或 PostgreSQL  │  ← 生产环境
               │  或 Redis       │  ← 高性能缓存
               └────────────────┘
""")

    console.print("""
[bold cyan]关键代码：使用 StoreBackend 实现跨会话记忆[/bold cyan]

from deepagents import create_deep_agent
from deepagents.backends import StoreBackend
from langgraph.store.memory import InMemoryStore

[dim]# 1. 创建 Store（所有 thread 共享）[/dim]
store = InMemoryStore()

[dim]# 2. 配置 Agent 使用 StoreBackend[/dim]
agent = create_deep_agent(
    model="anthropic:claude-sonnet-4-20250514",
    tools=[...],
    backend=StoreBackend(store=store),
)

[dim]# 3. 在对话 A 中存储知识[/dim]
config_a = {"configurable": {"thread_id": "session-A"}}
result = agent.invoke({
    "messages": [("user", "记住：我们的部署目标是 K8s 集群")]
}, config_a)
[dim]# → Agent 调用 store.put(("project", "notes"), "deploy-target", value="K8s")[/dim]

[dim]# 4. 在对话 B 中检索知识（跨线程共享！）[/dim]
config_b = {"configurable": {"thread_id": "session-B"}}
result = agent.invoke({
    "messages": [("user", "我们的部署目标是什么？")]
}, config_b)
[dim]# → Agent 调用 store.search(("project", "notes"), query="部署目标")[/dim]
[dim]# → 返回 "K8s 集群"（从对话 A 中存储的知识）[/dim]

[dim]# 5. 命名空间管理[/dim]
[dim]# store.put(namespace, key, value)    — 写入[/dim]
[dim]# store.get(namespace, key)           — 读取[/dim]
[dim]# store.search(namespace, query=...)  — 语义搜索[/dim]
[dim]# store.list(namespace)               — 列出所有键[/dim]
[dim]# store.delete(namespace, key)        — 删除[/dim]
""")


# ============================================================
# 第四步：CompositeBackend — 路径路由混合后端
# ============================================================
# CompositeBackend 是 Deep Agents 的高级功能，允许按路径路由到不同后端：
#
# 核心思想：
# - 不同类型的数据用不同的后端存储
# - state:// → StateBackend（临时状态）
# - fs:// → FilesystemBackend（本地文件）
# - store:// → StoreBackend（长期记忆）
# - 路径前缀自动路由

def demo_composite_backend():
    """演示 CompositeBackend（路径路由混合后端）"""
    print_section("Demo 4：CompositeBackend — 路径路由混合后端")

    console.print("""
[bold]CompositeBackend 路由架构：[/bold]

                    Agent 请求
                        │
                ┌───────▼───────┐
                │ CompositeBackend│
                │  (路径路由器)    │
                └───┬───┬───┬───┘
                    │   │   │
    state://────►┌──▼┐  │  ┌▼──┐◄────store://
                 │State│ │  │Store│
                 │Back │ │  │Back │
                 │end  │ │  │end  │
                 └────┘  │  └────┘
                    fs://─▼─
                    ┌──────┐
                    │FS    │
                    │Back  │
                    │end   │
                    └──────┘

  路由规则：
  state://todos/list  → StateBackend（存到 graph state）
  fs://output/report  → FilesystemBackend（写到磁盘）
  store://user/prefs  → StoreBackend（跨会话共享）
""")

    console.print("""
[bold cyan]关键代码：配置 CompositeBackend[/bold cyan]

from deepagents import create_deep_agent
from deepagents.backends import (
    CompositeBackend,
    StateBackend,
    FilesystemBackend,
    StoreBackend,
)
from langgraph.store.memory import InMemoryStore
from langgraph.checkpoint.memory import MemorySaver

[dim]# 创建各个子后端[/dim]
state_backend = StateBackend()
fs_backend = FilesystemBackend(base_path="./workspace")
store_backend = StoreBackend(store=InMemoryStore())

[dim]# 组合成 CompositeBackend[/dim]
composite = CompositeBackend(
    backends={
        "state": state_backend,      # state:// 前缀路由
        "fs": fs_backend,            # fs:// 前缀路由
        "store": store_backend,      # store:// 前缀路由
    },
    default="state",                 # 无前缀时默认后端
)

agent = create_deep_agent(
    model="anthropic:claude-sonnet-4-20250514",
    tools=[...],
    backend=composite,
    checkpointer=MemorySaver(),
)

[dim]# Agent 运行时，不同数据自动路由到不同后端[/dim]
[dim]# - TODO 列表 → state://todos/current → StateBackend[/dim]
[dim]# - 生成报告 → fs://reports/summary.md → FilesystemBackend[/dim]
[dim]# - 用户偏好 → store://user/preferences → StoreBackend[/dim]
""")


# ============================================================
# 第五步：BackendProtocol — 自定义后端
# ============================================================
# Deep Agents 通过 BackendProtocol 允许完全自定义后端：
#
# 只需实现几个方法：
# - get(key) → 读取
# - put(key, value) → 写入
# - delete(key) → 删除
# - list(prefix) → 列表
# - search(query) → 搜索（可选）
#
# 常见自定义场景：
# - Redis 缓存后端
# - S3 / OSS 对象存储
# - 数据库后端（MySQL / MongoDB）
# - 向量数据库（Pinecone / Milvus / Chroma）

def demo_backend_protocol():
    """演示 BackendProtocol（自定义后端）"""
    print_section("Demo 5：BackendProtocol — 自定义后端")

    console.print("""
[bold]BackendProtocol 接口：[/bold]

  ┌─────────────────────────────────────────┐
  │          BackendProtocol                 │
  │  ┌─────────────────────────────────────┐│
  │  │  get(key: str) → Any               ││  必须
  │  │  put(key: str, value: Any) → None   ││  必须
  │  │  delete(key: str) → None            ││  必须
  │  │  list(prefix: str) → list[str]      ││  必须
  │  │  search(query: str) → list[Any]     ││  可选
  │  └─────────────────────────────────────┘│
  └─────────────────────────────────────────┘

  只要实现这个协议，就能接入 Deep Agents 的存储体系。
""")

    # 实际可运行的自定义后端示例
    console.print("[bold cyan]实际代码：Redis 后端示例（可运行）[/bold cyan]\n")

    # 先用一个简单的 dict 模拟 Redis
    class MockRedis:
        """模拟 Redis 客户端"""
        def __init__(self):
            self._data: dict[str, str] = {}

        def get(self, key: str) -> Optional[str]:
            return self._data.get(key)

        def set(self, key: str, value: str, ex: Optional[int] = None):
            self._data[key] = value

        def delete(self, key: str):
            self._data.pop(key, None)

        def keys(self, pattern: str) -> list[str]:
            import fnmatch
            return [k for k in self._data if fnmatch.fnmatch(k, pattern)]

    class RedisBackend:
        """
        自定义 Redis 后端 — 实现 BackendProtocol

        特点：
        - 所有数据以 JSON 序列化存储
        - 支持 TTL（过期时间）
        - 支持前缀搜索
        """

        def __init__(self, redis_client, prefix: str = "agent:", ttl: int = 3600):
            self.redis = redis_client
            self.prefix = prefix
            self.ttl = ttl

        def _key(self, key: str) -> str:
            """添加前缀避免键冲突"""
            return f"{self.prefix}{key}"

        def get(self, key: str) -> Any:
            """读取数据"""
            raw = self.redis.get(self._key(key))
            if raw is None:
                return None
            return json.loads(raw)

        def put(self, key: str, value: Any) -> None:
            """写入数据（带 TTL）"""
            self.redis.set(
                self._key(key),
                json.dumps(value, ensure_ascii=False),
                ex=self.ttl,
            )

        def delete(self, key: str) -> None:
            """删除数据"""
            self.redis.delete(self._key(key))

        def list(self, prefix: str = "") -> list[str]:
            """列出匹配前缀的所有键"""
            pattern = f"{self.prefix}{prefix}*"
            keys = self.redis.keys(pattern)
            # 去掉公共前缀后返回
            return [k[len(self.prefix):] for k in keys]

        def search(self, query: str) -> list[Any]:
            """简单文本搜索（生产环境建议用 RediSearch）"""
            results = []
            for key in self.list():
                value = self.get(key)
                if isinstance(value, str) and query.lower() in value.lower():
                    results.append({"key": key, "value": value})
                elif isinstance(value, dict):
                    text = json.dumps(value, ensure_ascii=False)
                    if query.lower() in text.lower():
                        results.append({"key": key, "value": value})
            return results

    # 运行演示
    redis_client = MockRedis()
    backend = RedisBackend(redis_client, prefix="demo:", ttl=300)

    # 写入
    backend.put("user/name", "张三")
    backend.put("user/role", "开发工程师")
    backend.put("project/name", "Harness Learning")
    backend.put("project/stack", {"lang": "Python", "frameworks": ["LangChain", "Claude SDK"]})

    console.print("[green]写入 4 条数据：[/green]")
    console.print(f"  user/name     → {backend.get('user/name')}")
    console.print(f"  user/role     → {backend.get('user/role')}")
    console.print(f"  project/name  → {backend.get('project/name')}")
    console.print(f"  project/stack → {backend.get('project/stack')}")

    # 列表
    user_keys = backend.list("user/")
    project_keys = backend.list("project/")
    console.print(f"\n[green]user/ 下的键：[/green] {user_keys}")
    console.print(f"[green]project/ 下的键：[/green] {project_keys}")

    # 搜索
    results = backend.search("Python")
    console.print(f"\n[green]搜索 'Python'：[/green] 找到 {len(results)} 条结果")
    for r in results:
        console.print(f"  {r['key']} → {r['value']}")

    # 删除
    backend.delete("user/name")
    console.print(f"\n[green]删除 user/name 后：[/green] {backend.get('user/name')}")

    console.print("""
[bold yellow]如何接入 Deep Agents：[/bold yellow]

[dim]# 将自定义后端传给 create_deep_agent[/dim]
agent = create_deep_agent(
    model="anthropic:claude-sonnet-4-20250514",
    tools=[...],
    backend=RedisBackend(
        redis_client=redis.Redis(host="localhost", port=6379),
        prefix="my-agent:",
        ttl=86400,   # 24小时过期
    ),
)
""")


# ============================================================
# 总结：Deep Agents 存储体系全景
# ============================================================

def summary():
    """汇总 Deep Agents 存储体系"""
    print_section("总结：Deep Agents 存储体系全景")

    console.print("""
[bold]Deep Agents 四层存储架构：[/bold]

  ┌────────────────────────────────────────────────────────┐
  │                  CompositeBackend                       │
  │              （路径路由，统一入口）                       │
  │                                                         │
  │  ┌──────────────┬───────────────┬────────────────────┐ │
  │  │ StateBackend  │ FilesystemBE  │   StoreBackend     │ │
  │  │ 短期状态      │ 文件持久化    │   长期记忆          │ │
  │  │              │               │                     │ │
  │  │ • graph state│ • read_file   │ • namespace 隔离    │ │
  │  │ • checkpoint │ • write_file  │ • 跨 thread 共享    │ │
  │  │ • 中断恢复   │ • 路径安全    │ • 语义搜索          │ │
  │  └──────────────┴───────────────┴────────────────────┘ │
  │                                                         │
  │  ┌──────────────────────────────────────────────────┐  │
  │  │         BackendProtocol（自定义扩展）              │  │
  │  │    Redis / S3 / MySQL / 向量数据库 / ...          │  │
  │  └──────────────────────────────────────────────────┘  │
  └────────────────────────────────────────────────────────┘

[bold]选择指南：[/bold]

  场景                         推荐后端
  ─────────────────────────── ─────────────────────
  临时变量、TODO              StateBackend
  生成文件、报告              FilesystemBackend
  用户偏好、项目知识          StoreBackend
  混合场景                    CompositeBackend
  特殊需求（Redis/S3/…）      BackendProtocol

[bold]关键设计理念：[/bold]
  1. [cyan]可插拔[/cyan] — 不同场景选择不同后端，零代码修改
  2. [cyan]路径路由[/cyan] — CompositeBackend 自动按前缀分发
  3. [cyan]协议驱动[/cyan] — 只要实现 BackendProtocol 就能接入
  4. [cyan]层次分离[/cyan] — 短期/持久/跨会话 三层职责清晰
""")


# ============================================================
# 主函数
# ============================================================

if __name__ == "__main__":
    console.print("[bold magenta]=" * 60)
    console.print("[bold magenta]LangChain Deep Agents — 存储后端全景演示")
    console.print("[bold magenta]=" * 60)
    console.print()

    demo_state_backend()
    demo_filesystem_backend()
    demo_store_backend()
    demo_composite_backend()
    demo_backend_protocol()     # 包含可运行的 RedisBackend 示例
    summary()

    console.print("\n[bold green]✓ 所有存储后端演示完成！[/bold green]")
    console.print("[dim]下一步：运行 claude_storage.py 对比 Claude Code SDK 的存储方式[/dim]")
