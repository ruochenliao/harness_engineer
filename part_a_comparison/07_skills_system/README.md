# 07_skills_system — L1 信息边界层：持久指令机制

## 学习目标

理解两个框架如何让 Agent **跨会话记住规则和知识**：

| 框架 | 持久指令机制 | 核心特点 |
|------|-------------|---------|
| Deep Agents | Skills (SKILL.md) + Memory (AGENTS.md) | 懒加载 — Agent 按需发现并读取 |
| Claude Code SDK | CLAUDE.md + Hooks | 每轮重读 — 不受上下文压缩影响 |

## 核心对比

```
Deep Agents:                         Claude Code SDK:
┌─────────────────────┐             ┌──────────────────────┐
│ /skills/             │             │ CLAUDE.md            │
│   ├── py-style/     │             │   (项目根目录)        │
│   │   └── SKILL.md  │  懒加载     │                      │  每轮重读
│   ├── testing/      │ ─────────→  │ .codebuddy/          │ ─────────→
│   │   └── SKILL.md  │ 按需读取    │   rules/*.md         │  始终注入
│   └── deploy/       │             │                      │
│       └── SKILL.md  │             │ Hooks (shell 命令)    │
│                     │             │   PreToolUse 等       │
│ AGENTS.md           │  始终注入    │                      │
│   (通用约定)         │             │                      │
└─────────────────────┘             └──────────────────────┘
```

## 关键差异

1. **加载策略**：Skills 只在 Agent 判断描述匹配任务时才读取全文；CLAUDE.md 无条件每轮注入
2. **Token 效率**：Skills 懒加载节省 token，但可能遗漏相关指令；CLAUDE.md 始终消耗 token，但保证指令不丢失
3. **覆盖规则**：Skills 后加载覆盖同名（Last One Wins）；CLAUDE.md 无分层
4. **扩展方式**：Skills 通过文件系统路径配置；CLAUDE.md 通过目录层级（项目/子目录）扩展

## 文件说明

- `langchain_skills.py` — Deep Agents Skills 系统演示：SKILL.md 定义、注册、懒加载机制
- `claude_persistent.py` — Claude Code SDK 持久指令演示：CLAUDE.md、rules、Hooks

## 运行方式

```bash
python langchain_skills.py    # Deep Agents Skills 系统
python claude_persistent.py   # Claude Code SDK 持久指令
```
