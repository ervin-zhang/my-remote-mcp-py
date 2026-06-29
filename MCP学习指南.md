# MCP 科普 + 学习指南（写给初学者）

> 本文结合本项目里的 demo（`server.py` / `client.py` / `client_advanced.py` / `curl_test.sh`）讲解，
> 看完你应该能回答：MCP 是什么、解决什么问题、有哪些能力、怎么自己写一个、怎么测试。

---

## 一、MCP 是什么？（一句话 + 一个比喻）

**MCP（Model Context Protocol，模型上下文协议）** 是一个开放标准，
让 **AI 应用（如 Cursor、Claude Desktop）** 能用统一的方式连接到**外部工具和数据**。

打个比方：

> MCP 就像 AI 世界的 **「USB-C 接口」**。
> 以前每个工具接到每个 AI 都要单独做适配（M×N 的麻烦）；
> 有了 MCP 这个统一接口，工具只要实现一次（做成 MCP Server），
> 所有支持 MCP 的 AI 都能即插即用（变成 M+N）。

```
 没有 MCP：                          有了 MCP：
 Cursor ── 自定义对接 ── GitHub      Cursor ─┐                ┌─ GitHub-MCP
 Claude ── 自定义对接 ── GitHub      Claude ─┼─ MCP 统一协议 ─┼─ DB-MCP
 Cursor ── 自定义对接 ── 数据库       别的AI ─┘                └─ 你的-MCP
 （每条线都要单独写）                  （大家都说同一种"话"）
```

---

## 二、为什么需要它？（解决什么痛点）

大模型本身有三个天然短板，MCP 正是来补这些的：

1. **不知道你的私有数据** —— 模型不知道你公司的数据库、你本地的文件。
   → MCP 用 **资源(Resource)** 把数据喂给它。
2. **不能动手做事** —— 模型只会"说"，不会真的发邮件、查天气、跑代码。
   → MCP 用 **工具(Tool)** 让它能调用真实功能。
3. **每家集成方式都不一样** —— 没有标准，重复造轮子。
   → MCP 提供**统一协议**，一次实现，到处可用。

---

## 三、三个核心角色

| 角色 | 是什么 | 例子 |
| --- | --- | --- |
| **Host（宿主）** | 用户用的 AI 应用 | Cursor、Claude Desktop |
| **Client（客户端）** | Host 内部为每个 Server 建立的连接器 | 本项目的 `client.py` |
| **Server（服务端）** | 提供工具/数据的程序（你写的就是它） | 本项目的 `server.py` |

关系：**一个 Host 里可以有多个 Client，每个 Client 连一个 Server。**

---

## 四、MCP 的核心能力（最重要的部分）

能力分两个方向：Server 提供给 Client，以及 Client 反过来提供给 Server。

### 4.1 Server → Client（最常用的三个）

| 能力 | 谁控制调用 | 有无副作用 | 类比 HTTP | demo 里的例子 |
| --- | --- | --- | --- | --- |
| **Tool（工具）** | **模型**自动决定 | 可以有 | `POST` | `add`、`now`、`fetch_url_title` |
| **Resource（资源）** | **应用/用户**决定 | 应只读 | `GET` | `config://app`、`greeting://{name}` |
| **Prompt（提示）** | **用户**主动选 | 无 | 模板渲染 | `summarize` |

一句话记忆：

> **Tool 让模型"做事"，Resource 给模型"看数据"，Prompt 给用户"用模板"。**

⚠️ 初学者最容易混淆 **Tool 和 Resource**。关键区别不在代码写法（都是返回数据的函数），
而在**谁决定调用**：Tool 是模型自己判断要不要调；Resource 默认模型不会自动读，
而是由应用/用户选择"把哪份数据挂进上下文"（类似你在 Cursor 里手动 `@` 一个文件）。

### 4.2 Server → Client（进阶）

- **Completion（自动补全）**：为参数提供候选。demo 里给 `greeting://{name}` 的 `name` 做了前缀补全。
- **Logging（日志）**：Server 向 Client 推结构化日志（debug/info/warning/error）。
- **Progress（进度）**：长任务实时上报进度条。demo 的 `long_task` 演示了进度+日志。

### 4.3 Client → Server（反向能力，很多人不知道）

- **Sampling**：Server 反过来借**客户端的大模型**生成内容（自己不用带 API key）。
- **Elicitation**：Server 执行中途**向用户要输入**（弹窗确认/补参数）。
- **Roots**：客户端告诉 Server"你能访问哪些目录/范围"，做权限边界。

### 4.4 基础设施

通知(Notifications，如列表变化 `listChanged`)、取消(Cancellation)、分页(Pagination)、心跳(Ping)。

---

## 五、传输方式：本地 vs 远程

MCP Server 和 Client 之间怎么通信？两种主流方式：

| 传输 | 场景 | 说明 |
| --- | --- | --- |
| **stdio** | 本地 | Server 是本地子进程，通过标准输入输出通信。最简单。 |
| **Streamable HTTP** | **远程** | Server 是一个 HTTP 服务，Client 通过网络连接。**本项目用的就是这个。** |

> 底层消息格式都是 **JSON-RPC 2.0**（一种"请求-响应"的 JSON 约定）。
> 远程模式下还会用 **SSE（Server-Sent Events）** 来实现服务器主动推送（进度、日志等）。

---

## 六、动手看懂本项目的 demo

### 6.1 写一个最简单的工具

```python
from mcp.server.fastmcp import FastMCP

mcp = FastMCP(name="demo-remote-mcp", stateless_http=True)

@mcp.tool()
def add(a: float, b: float) -> float:
    """计算两个数字之和。"""   # 这段 docstring 会作为工具说明给模型看
    return a + b

if __name__ == "__main__":
    mcp.run(transport="streamable-http")   # 以远程 HTTP 方式启动
```

要点：
- `@mcp.tool()` 装饰器把普通函数变成 MCP 工具。
- **类型注解**（`a: float`）会自动生成参数 schema，**docstring** 会变成工具描述——模型靠这些理解怎么调用，所以要写清楚。
- `stateless_http=True`：每个请求独立、无会话状态，适合远程部署。

### 6.2 启动 & 测试三连

```bash
# 1) 启动 Server
venv/bin/python server.py

# 2) 用 Python 客户端测试（另开终端）
venv/bin/python client.py            # 基础：工具/资源/提示
venv/bin/python client_advanced.py   # 进阶：进度+日志+补全

# 3) 或用 curl 测试
./curl_test.sh
```

### 6.3 用 curl 理解协议本质

MCP 远程调用本质就是发 JSON-RPC 的 HTTP POST：

```bash
curl -s -X POST http://127.0.0.1:8000/mcp \
  -H "Accept: application/json, text/event-stream" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call",
       "params":{"name":"add","arguments":{"a":3,"b":4}}}'
```

注意两点：
- 请求头必须带 `Accept: application/json, text/event-stream`。
- 响应是 SSE 格式（`event: message` + `data: {...}`），用 `jq` 解析即可。

---

## 七、几个新手必踩的坑

1. **Python 版本**：MCP SDK 需要 **3.10+**，3.6/3.8 装不上。
2. **工具/资源描述要写清楚**：模型完全靠 docstring + 类型注解理解用途，写得含糊它就用不对。
3. **Resource 不是模型自动调**：别指望模型凭空去读资源，它通常需要用户/应用挂载。
4. **stateless_http 下进度通知的坑**：本 demo 里 `ctx.report_progress()` 在无状态模式下不生效
   （未带 `related_request_id`，通知被丢弃）。解决办法见 `server.py` 的 `_report_progress()`。
5. **curl 缺少 Accept 头**：少了 `text/event-stream` 会直接报错。

---

## 八、在 Cursor 里挂上你的 Server

编辑 `~/.cursor/mcp.json`（或项目 `.cursor/mcp.json`）：

```json
{
  "mcpServers": {
    "demo-remote": { "url": "http://127.0.0.1:8000/mcp" }
  }
}
```

之后在 Cursor 的对话里，模型就能看到并调用你的 `add` / `long_task` 等工具了。

---

## 九、学习路线建议

1. **跑通本 demo**：先 `server.py` + `client.py`，再 `client_advanced.py`，最后 `curl_test.sh`。
2. **改造它**：加一个你自己的工具（比如查询天气、读取某个本地文件）。
3. **读官方文档**：
   - 协议规范：<https://modelcontextprotocol.io>
   - Python SDK：<https://github.com/modelcontextprotocol/python-sdk>
4. **进阶**：尝试 Sampling（借客户端模型）、Elicitation（问用户）、加鉴权、Docker 部署。

---

## 十、一页速查表

```
MCP = AI 的 USB-C 接口（统一连接工具和数据）

角色：  Host(AI应用) → Client(连接器) → Server(你写的)
传输：  本地用 stdio；远程用 Streamable HTTP（底层 JSON-RPC + SSE）

三大能力：
  Tool      模型主动调，能做事（POST）   @mcp.tool()
  Resource  应用/用户挂，只读数据（GET）  @mcp.resource("xxx://{p}")
  Prompt    用户选用的模板               @mcp.prompt()

进阶：Completion 补全 / Logging 日志 / Progress 进度
反向：Sampling 借模型 / Elicitation 问用户 / Roots 限范围

测试：python client.py | python client_advanced.py | ./curl_test.sh
```
