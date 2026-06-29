#!/usr/bin/env bash
# 用 curl 测试远程 MCP Server（Streamable HTTP / JSON-RPC）。
# 用法： ./curl_test.sh [URL]
# 依赖： curl、jq（用于解析 SSE 响应）
set -euo pipefail

URL="${1:-http://127.0.0.1:8000/mcp}"
HA="Accept: application/json, text/event-stream"   # 两个 Accept 都必须有
HC="Content-Type: application/json"

# 发送一个 JSON-RPC 请求，并把 SSE 的 data: 行抽成纯 JSON
rpc() {
  curl -s -X POST "$URL" -H "$HA" -H "$HC" -d "$1" | sed -n 's/^data: //p'
}

echo "# 1) initialize（握手）"
rpc '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"curl","version":"1.0"}}}' | jq -r '.result.serverInfo'

echo; echo "# 2) tools/list（工具列表）"
rpc '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}' | jq -r '.result.tools[].name'

echo; echo "# 3) tools/call add(3,4)"
rpc '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"add","arguments":{"a":3,"b":4}}}' | jq -r '.result.structuredContent.result'

echo; echo "# 4) tools/call now()"
rpc '{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"now","arguments":{}}}' | jq -r '.result.structuredContent.result'

  echo; echo "# 5) resources/read config://app"
  rpc '{"jsonrpc":"2.0","id":5,"method":"resources/read","params":{"uri":"config://app"}}' | jq -r '.result.contents[0].text'

echo; echo "# 6) resources/read greeting://小明"
rpc '{"jsonrpc":"2.0","id":6,"method":"resources/read","params":{"uri":"greeting://小明"}}' | jq -r '.result.contents[0].text'

echo; echo "# 7) prompts/get summarize"
rpc '{"jsonrpc":"2.0","id":7,"method":"prompts/get","params":{"name":"summarize","arguments":{"text":"MCP 是一个开放协议。"}}}' | jq -r '.result.messages[0].content.text'

echo; echo "# 8) completion/complete：greeting://{name} 前缀 '小' 的候选"
rpc '{"jsonrpc":"2.0","id":8,"method":"completion/complete","params":{"ref":{"type":"ref/resource","uri":"greeting://{name}"},"argument":{"name":"name","value":"小"}}}' | jq -r '.result.completion.values | join(", ")'

echo; echo "# 9) tools/call long_task(steps=5)：观察原始 SSE 进度+日志流"
echo "  （在 _meta.progressToken 里带 token，server 才会推进度）"
curl -s --no-buffer -X POST "$URL" -H "$HA" -H "$HC" -d '{
  "jsonrpc":"2.0","id":9,"method":"tools/call",
  "params":{"name":"long_task","arguments":{"steps":5},"_meta":{"progressToken":"job-001"}}
}' | sed -n 's/^data: //p' | jq -rc 'if .method then "[\(.method)] \(.params.message // .params.data // "")" else "[结果] \(.result.structuredContent.result)" end'



curl -s --no-buffer -X POST "$URL" -H "$HA" -H "$HC" -d '{
  "jsonrpc":"2.0","id":9,"method":"tools/call",
  "params":{"name":"long_task","arguments":{"steps":5},"_meta":{"progressToken":"job-001"}}
}'