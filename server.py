"""远程 MCP Server demo（Streamable HTTP 传输）。

使用官方 mcp Python SDK 的 FastMCP，提供工具(tool)、资源(resource)、提示(prompt)。
通过可流式 HTTP (Streamable HTTP) 暴露在 /mcp 路径，可供远程客户端连接。

运行：
    venv/bin/python server.py
默认监听 http://0.0.0.0:8000/mcp
"""

from __future__ import annotations

import asyncio
import datetime
import os
from urllib.parse import unquote

import httpx
from mcp.server.fastmcp import Context, FastMCP
from mcp.types import (
    Completion,
    CompletionArgument,
    CompletionContext,
    PromptReference,
    ResourceTemplateReference,
)

# stateless_http=True 让每个请求独立，更适合无状态的远程部署/水平扩展。
mcp = FastMCP(
    name="demo-remote-mcp",
    host=os.environ.get("MCP_HOST", "0.0.0.0"),
    port=int(os.environ.get("MCP_PORT", "8000")),
    stateless_http=True,
)


# ----------------------------- 工具 (Tools) -----------------------------
@mcp.tool()
def add(a: float, b: float) -> float:
    """计算两个数字之和。"""
    return a + b


@mcp.tool()
def now(tz_offset_hours: int = 8) -> str:
    """返回当前时间（带时区偏移，默认东八区）的 ISO 字符串。"""
    tz = datetime.timezone(datetime.timedelta(hours=tz_offset_hours))
    return datetime.datetime.now(tz).isoformat()


@mcp.tool()
async def fetch_url_title(url: str) -> str:
    """抓取给定 URL 网页并返回其 <title> 文本（演示异步与外部调用）。"""
    async with httpx.AsyncClient(timeout=10, follow_redirects=True) as client:
        resp = await client.get(url)
        resp.raise_for_status()
    text = resp.text
    start = text.lower().find("<title>")
    end = text.lower().find("</title>")
    if start != -1 and end != -1:
        return text[start + len("<title>") : end].strip()
    return "(未找到 <title>)"


async def _report_progress(ctx: Context, progress: float, total: float, message: str) -> None:
    """发送进度通知。

    注意：stateless_http=True 时不能直接用 ctx.report_progress()，
    因为它没有携带 related_request_id，通知无法关联到当前请求的 SSE 流而被丢弃。
    这里直接调用底层接口并显式带上 related_request_id。
    """
    token = ctx.request_context.meta.progressToken if ctx.request_context.meta else None
    if token is None:
        return  # 客户端未提供 progressToken（未注册 progress_callback）
    await ctx.session.send_progress_notification(
        progress_token=token,
        progress=progress,
        total=total,
        message=message,
        related_request_id=ctx.request_id,
    )


@mcp.tool()
async def long_task(steps: int, ctx: Context) -> str:
    """演示长任务：分多步执行，期间上报进度(progress)并发送日志(logging)。

    参数 steps 为步数；每步会上报进度 + 发送日志，
    客户端可据此显示进度条和日志。
    """
    await ctx.info(f"任务开始，共 {steps} 步")
    for i in range(1, steps + 1):
        await asyncio.sleep(0.5)  # 模拟耗时工作
        await _report_progress(ctx, progress=i, total=steps, message=f"已完成第 {i}/{steps} 步")
        await ctx.debug(f"step {i} done")
        if i == steps:
            await ctx.info("任务即将结束")
    await ctx.info("任务完成")
    return f"长任务完成，共执行 {steps} 步"


# --------------------------- 资源 (Resources) ---------------------------
@mcp.resource("config://app")
def app_config() -> str:
    """返回应用的静态配置（演示静态资源）。"""
    return "app=demo-remote-mcp\nversion=1.0.0\nenv=demo"


@mcp.resource("greeting://{name}")
def greeting(name: str) -> str:
    """根据名字返回问候语（演示带参数的动态资源）。"""
    return f"你好，{unquote(name)}！欢迎使用远程 MCP Server。"


# ----------------------------- 提示 (Prompts) ----------------------------
@mcp.prompt()
def summarize(text: str) -> str:
    """生成一个让模型总结文本的提示。"""
    return f"请用三句话简要总结下面的内容：\n\n{text}"


# --------------------------- 自动补全 (Completions) ----------------------
# 候选名字库，供 greeting://{name} 的 name 参数补全
_KNOWN_NAMES = ["Alice", "Bob", "Charlie", "小明", "小红", "张三", "李四"]


@mcp.completion()
async def handle_completion(
    ref: PromptReference | ResourceTemplateReference,
    argument: CompletionArgument,
    context: CompletionContext | None,
) -> Completion | None:
    """为资源模板 greeting://{name} 的 name 参数提供自动补全候选。"""
    if (
        isinstance(ref, ResourceTemplateReference)
        and ref.uri == "greeting://{name}"
        and argument.name == "name"
    ):
        prefix = argument.value or ""
        matches = [n for n in _KNOWN_NAMES if n.startswith(prefix)]
        return Completion(values=matches, total=len(matches), hasMore=False)
    return None


if __name__ == "__main__":
    # 使用可流式 HTTP 传输，对外暴露为远程 MCP Server
    mcp.run(transport="streamable-http")
