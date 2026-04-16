# 01 工具调度对比

## 学习目标
理解两个框架在 **L2 工具系统层** 的设计差异：工具如何注册、如何调用、如何控制权限。

## 核心差异

| | Deep Agents | Claude Code SDK |
|--|------------|----------------|
| 注册 | Python 函数 + 类型标注 + docstring | MCP 协议 / allowedTools 白名单 |
| 调度 | 中间件管道 | Registry → Dispatcher → Handler |
| 并行 | 无区分 | 只读并发，修改顺序 |
| 权限 | per-tool interrupt_on | 三级 Tier + 6 种 mode |

## 运行

```bash
python langchain_tools.py    # Deep Agents：自定义搜索工具 + 计算工具
python claude_tools.py       # Claude Code SDK：同样的任务，不同的工具接入方式
```

## 关键代码对比

### Deep Agents — 函数即工具
```python
def calculate(expression: str) -> str:
    """计算数学表达式"""          # docstring = 工具描述
    return str(eval(expression))  # 类型标注 = 参数 schema

agent = create_deep_agent(tools=[calculate])
```

### Claude Code SDK — 白名单 + MCP
```python
async for msg in query(
    prompt="计算 2^10",
    options=ClaudeCodeOptions(
        allowed_tools=["Bash"],   # 白名单控制
    )
):
    ...
```

**Deep Agents 的工具是"自带的"，Claude Code SDK 的工具是"选用的"。**
