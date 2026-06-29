"""进阶客户端：演示 progress + logging（长任务）与 completion（自动补全）。

运行（需先启动 server.py）：
    venv/bin/python client_advanced.py [server_url]
默认连接 http://127.0.0.1:8000/mcp
"""

from __future__ import annotations

import asyncio
import sys

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from mcp.types import LoggingMessageNotificationParams, ResourceTemplateReference


async def on_log(params: LoggingMessageNotificationParams) -> None:
    """接收 server 通过 ctx.info/debug 发来的日志。"""
    print(f"  [日志/{params.level}] {params.data}")


async def on_progress(progress: float, total: float | None, message: str | None) -> None:
    """接收 server 通过 ctx.report_progress 发来的进度。"""
    pct = f"{progress}/{total}" if total else str(progress)
    print(f"  [进度 {pct}] {message or ''}")


async def main(url: str) -> None:
    async with streamablehttp_client(url) as (read, write, _):
        async with ClientSession(read, write, logging_callback=on_log) as session:
            await session.initialize()
            print(f"已连接: {url}\n")

            print("== 1) 长任务 long_task(steps=5)：边跑边收进度和日志 ==")
            result = await session.call_tool(
                "long_task", {"steps": 5}, progress_callback=on_progress
            )
            print("结果 =>", result.content[0].text, "\n")

            print("== 2) completion：greeting://{name} 输入前缀 '小' 的候选 ==")
            comp = await session.complete(
                ResourceTemplateReference(type="ref/resource", uri="greeting://{name}"),
                argument={"name": "name", "value": "小"},
            )
            print("候选 =>", comp.completion.values)

            print("== 3) completion：输入前缀 'A' 的候选 ==")
            comp2 = await session.complete(
                ResourceTemplateReference(type="ref/resource", uri="greeting://{name}"),
                argument={"name": "name", "value": "A"},
            )
            print("候选 =>", comp2.completion.values)


if __name__ == "__main__":
    server_url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000/mcp"
    asyncio.run(main(server_url))
