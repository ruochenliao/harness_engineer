"""日志工具"""
import logging
from rich.console import Console
from rich.logging import RichHandler

console = Console()


def setup_logger(name: str, level: int = logging.INFO) -> logging.Logger:
    """创建带 Rich 格式的 logger"""
    logger = logging.getLogger(name)
    logger.setLevel(level)
    if not logger.handlers:
        handler = RichHandler(console=console, show_path=False, markup=True)
        handler.setLevel(level)
        logger.addHandler(handler)
    return logger


def print_section(title: str):
    """打印分隔区块标题"""
    console.print(f"\n{'='*60}", style="dim")
    console.print(f"  {title}", style="bold cyan")
    console.print(f"{'='*60}", style="dim")


def print_comparison(langchain_result: str, claude_result: str):
    """并排展示两个框架的结果"""
    console.print("\n[bold green]>>> LangChain Deep Agents[/bold green]")
    console.print(langchain_result)
    console.print("\n[bold blue]>>> Claude Code SDK[/bold blue]")
    console.print(claude_result)
