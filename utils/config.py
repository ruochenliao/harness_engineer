"""配置加载工具"""
import os
from pathlib import Path
from dotenv import load_dotenv

# 加载 .env 文件
_env_path = Path(__file__).parent.parent / ".env"
load_dotenv(_env_path)


def get_anthropic_key() -> str:
    """获取 Anthropic API Key"""
    key = os.getenv("ANTHROPIC_API_KEY", "")
    if not key or key.startswith("your-"):
        raise ValueError(
            "请在 .env 文件中配置 ANTHROPIC_API_KEY\n"
            "cp .env.example .env && vim .env"
        )
    return key


def get_openai_key() -> str:
    """获取 OpenAI API Key"""
    key = os.getenv("OPENAI_API_KEY", "")
    if not key or key.startswith("your-"):
        raise ValueError(
            "请在 .env 文件中配置 OPENAI_API_KEY\n"
            "cp .env.example .env && vim .env"
        )
    return key


def get_tavily_key() -> str:
    """获取 Tavily API Key"""
    key = os.getenv("TAVILY_API_KEY", "")
    if not key or key.startswith("your-"):
        raise ValueError(
            "请在 .env 文件中配置 TAVILY_API_KEY\n"
            "cp .env.example .env && vim .env"
        )
    return key
