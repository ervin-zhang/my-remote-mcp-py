"""远程 MCP Server 的测试客户端（Streamable HTTP）。

连接到 server.py 暴露的远程 MCP 端点，依次：
1. 列出工具/资源/提示
2. 调用 add、now 工具
3. 读取资源
4. 获取提示

运行（需先启动 server.py）：
    venv/bin/python client.py [server_url]
默认连接 http://127.0.0.1:8000/mcp
"""

from __future__ import annotations

import asyncio
import sys

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


async def main(url: str) -> None:
    async with streamablehttp_client(url) as (read, write, _get_session_id):
        async with ClientSession(read, write) as session:
            await session.initialize()
            print(f"已连接到远程 MCP Server: {url}\n")

            tools = await session.list_tools()
            print("可用工具:", [t.name for t in tools.tools])

            resources = await session.list_resources()
            print("可用资源:", [str(r.uri) for r in resources.resources])

            templates = await session.list_resource_templates()
            print("资源模板:", [t.uriTemplate for t in templates.resourceTemplates])

            prompts = await session.list_prompts()
            print("可用提示:", [p.name for p in prompts.prompts])
            print()

            add_res = await session.call_tool("add", {"a": 3, "b": 4})
            print("add(3, 4) =>", add_res.content[0].text)

            now_res = await session.call_tool("now", {})
            print("now() =>", now_res.content[0].text)

            cfg = await session.read_resource("config://app")
            print("config://app =>\n" + cfg.contents[0].text)

            greet = await session.read_resource("greeting://小明")
            print("greeting://小明 =>", greet.contents[0].text)

            prompt = await session.get_prompt("summarize", {"text": "MCP 是一个开放协议。"})
            print("prompt summarize =>", prompt.messages[0].content.text)


if __name__ == "__main__":
    server_url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000/mcp"
    asyncio.run(main(server_url))
