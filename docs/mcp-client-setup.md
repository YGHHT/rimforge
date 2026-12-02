# MCP 客户端接入：密钥写在哪、每个客户端怎么填

RimForge 的 MCP 服务只监听 `127.0.0.1`，默认端口 `18971`，端点固定为：

```text
http://127.0.0.1:18971/mcp
```

外部客户端有两种接法：

| 接法 | 启动方式 | 密钥 |
| --- | --- | --- |
| stdio | 客户端拉起 `RimForge.exe serve-mcp` 子进程 | 不需要；可选 `--key`，但 stdio 永不给 write scope |
| Streamable HTTP | 客户端连 `http://127.0.0.1:18971/mcp` | **必须**带 `Authorization: Bearer rfk_...` 请求头 |

> RimForge 没有旧的 SSE `/sse` 端点，只实现了 Streamable HTTP `/mcp`。只支持 SSE 的客户端接不上。

## 权限分层

- `read`：全部查询类工具（`get_*` / `list_*` / `search_mods` / `diagnose_load_order` / `read_log_blocks`）。stdio 和匿名访问只有这一层。
- `write`：仅 `submit_load_order` / `submit_alias_draft`，**只产草稿，不写文件**；应用要在 RimForge UI 里确认。
- `admin`：保留层（应用排序、回滚快照、写规则、启停模组），只在 UI bridge 内，MCP 密钥永不签发，`tools/list` 也不会出现。

设置 → MCP →「工具与权限」页签可直接看到三层的工具名录和数量；`get_capabilities` 返回同一份分层数据。只读密钥在 `tools/list` 里就看不到写工具，不用等调用时报错。

## 1. 先生成密钥

1. 打开 RimForge → 设置 → MCP。
2. 点「启动服务」，确认运行地址是 `http://127.0.0.1:18971/mcp`。
3. 在「客户端密钥」里填名称、选作用域：
   - **只读**：只能读模组、排序、日志、规则等。
   - **读写**：可以调用 `submit_load_order` / `submit_alias_draft` 产草稿；真正应用仍要在 UI 里确认。
4. 点「新建密钥」。明文**只显示一次**，形如：

```text
rfk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

5. 复制明文。丢了就只能吊销后重建，服务端只存哈希。

> 默认**明文不落盘**（`mcp_keys.json` 里只有 scrypt 哈希）。想随时回看/重发，打开密钥区的「允许再次复制密钥（明文落盘）」开关；只影响此后新建的密钥，已存明文不会被清除。

## 2. 密钥到底怎么写

HTTP 客户端统一使用标准请求头：

```http
Authorization: Bearer rfk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

正确 / 错误对照：

| 写法 | 结果 |
| --- | --- |
| `Authorization: Bearer rfk_...` | 正确 |
| `Authorization: rfk_...` | 401，缺少 `Bearer ` |
| `X-API-Key: rfk_...` | 401，RimForge 不读这个头 |
| `?key=rfk_...` | 401，不支持 query 参数 |
| `Authorization: Bearer "rfk_..."` | 401，引号会变成 key 的一部分 |

JSON 配置里就是一个普通字符串：

```json
"headers": {
  "Authorization": "Bearer rfk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
}
```

## 3. 每个客户端怎么填

### 3.1 Claude Desktop（stdio）

配置文件：

```text
%APPDATA%\Claude\claude_desktop_config.json
```

内容：

```json
{
  "mcpServers": {
    "rimforge": {
      "command": "C:\\Program Files\\RimForge\\RimForge.exe",
      "args": ["serve-mcp"]
    }
  }
}
```

说明：

- `command` 必须是 **RimForge.exe 的完整路径**。只写 `RimForge.exe` 时，Claude Desktop 的工作目录里通常找不到它。
- Windows JSON 里反斜杠要写成 `\\`，或者全部用 `/`。
- stdio 不需要 HTTP 密钥，因为客户端直接拉起本机进程。
- 如果确实想给 stdio 加密钥校验，在 `args` 末尾追加：

```json
"args": ["serve-mcp", "--key", "rfk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"]
```

但 stdio 通道永远只授只读 scope，write 工具不会出现在工具列表里。

- 改完配置后**完全退出** Claude Desktop（托盘也要退），再启动。

### 3.2 Cursor（HTTP）

全局配置：

```text
%USERPROFILE%\.cursor\mcp.json
```

也可以放在项目里的 `.cursor/mcp.json`：

```json
{
  "mcpServers": {
    "rimforge": {
      "url": "http://127.0.0.1:18971/mcp",
      "headers": {
        "Authorization": "Bearer rfk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
      }
    }
  }
}
```

说明：

- Cursor 的 `url` 走 Streamable HTTP，不需要再写 `type`。
- `headers` 必须保留，删掉就会 401。
- 改完在 Cursor 的 MCP 面板里重连，或重启 Cursor。

### 3.3 Cherry Studio（HTTP）

设置 → MCP 服务器 → 新建 → 切到 **JSON**，粘贴：

```json
{
  "mcpServers": {
    "rimforge": {
      "type": "streamableHttp",
      "url": "http://127.0.0.1:18971/mcp",
      "headers": {
        "Authorization": "Bearer rfk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
      }
    }
  }
}
```

说明：

- `type` 必须是 `streamableHttp`（驼峰），不是 `streamable-http`，也不是 `sse`。
- Cherry Studio 也接受单服务器对象（不带 `mcpServers` 外壳）：

```json
{
  "rimforge": {
    "type": "streamableHttp",
    "url": "http://127.0.0.1:18971/mcp",
    "headers": {
      "Authorization": "Bearer rfk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
    }
  }
}
```

- Cherry Studio 内部字段叫 `baseUrl`；它导入时会把 `url` 映射过去。如果你的版本提示 URL 为空，把 `url` 改成 `baseUrl` 再试。
- 保存后打开该服务器的启用开关。

### 3.4 VS Code（HTTP）

工作区里新建 `.vscode/mcp.json`（或命令面板执行 `MCP: Open User Configuration` 配到用户级）：

```json
{
  "servers": {
    "rimforge": {
      "type": "http",
      "url": "http://127.0.0.1:18971/mcp",
      "headers": {
        "Authorization": "Bearer rfk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
      }
    }
  }
}
```

说明：

- VS Code 用 `servers`，不是 `mcpServers`。
- `type` 是 `http`，不是 `streamableHttp`。
- 保存后在 MCP 面板里启动该服务器。

### 3.5 Claude Code（HTTP）

终端执行：

```bash
claude mcp add --transport http rimforge http://127.0.0.1:18971/mcp --header "Authorization: Bearer rfk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
```

查看是否登记成功：

```bash
claude mcp list
```

如果要用 stdio：

```bash
claude mcp add rimforge -- "C:\Program Files\RimForge\RimForge.exe" serve-mcp
```

### 3.6 其他客户端

找 Streamable HTTP / HTTP MCP 的配置项，填两样：

```text
URL:    http://127.0.0.1:18971/mcp
Header: Authorization: Bearer rfk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

如果客户端只提供 `command` / `args`（stdio），就用 RimForge 的可执行文件路径加 `serve-mcp`，不需要密钥。

## 4. 确认客户端真的连上了

连接成功后，RimForge 底部状态栏会显示：

- HTTP：`MCP 127.0.0.1:18971`；
- Claude Desktop / 其他 stdio 客户端：`MCP 已连接 · stdio ×1`。

设置 → MCP 的「MCP HTTP 服务」下面还有一行 stdio 状态，显示客户端 PID、最近活动时间和累计调用次数。

要点：

- stdio 客户端是**独立进程**，由 Claude Desktop 直接拉起 `RimForge.exe serve-mcp`，不经过 GUI 的 HTTP 开关；所以 HTTP 显示「未启动」并不代表 stdio 没连上。
- 关闭 RimForge 主窗口会停止 GUI 内的 MCP HTTP 线程、日志 tail 并结束 GUI 进程；默认还会结束**本安装目录**启动的 `serve-mcp` 进程（设置 → MCP 的「退出 RimForge 时结束后台 stdio 进程」可关闭）。其它安装副本、或客户端手动启动的 stdio 进程不受影响，退出对应客户端即可。
- stdio 心跳文件同时写到应用数据目录和 `%LOCALAPPDATA%\RimForge\mcp_stdio`，GUI 从任意安装目录启动都能看到。
- 如果底部仍显示「MCP 未启动」：
  1. 确认 Claude Desktop 配置里的 `command` 指向当前正在运行的 RimForge.exe；
  2. 完全退出 Claude Desktop（托盘也退）再启动；
  3. 看任务管理器里有没有 `RimForge.exe serve-mcp` 进程；
  4. 检查 RimForge 数据目录 `data/mcp_stdio/` 是否出现 `<pid>.json`。

## 5. 验证连通

先确认服务在跑，再用 curl 发一个 `initialize`：

```bash
curl -s http://127.0.0.1:18971/mcp \
  -H "Authorization: Bearer rfk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"curl","version":"0.0.0"}}}'
```

返回里能看到 `serverInfo` 和 `protocolVersion` 就说明密钥和端点都对了。返回 `401` 看下一节。

## 5. 常见错误

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| `401 missing or invalid MCP key` | 没带 `Authorization`、少了 `Bearer `、key 写错或已吊销 | 重新复制明文；确认格式是 `Bearer rfk_...` |
| 一开始能匿名读，建了密钥后变 401 | 没有密钥时匿名只读；一旦签发过密钥，匿名通道关闭 | 给客户端配上密钥，或吊销全部密钥回到匿名只读 |
| 客户端报找不到 `RimForge.exe` | stdio 只写了文件名 | 改成完整路径；Windows 用 `\\` 或 `/` |
| 连接被拒绝 | 服务没启动，或端口不是配置里的端口 | 设置 → MCP → 启动服务；URL 端口与设置一致 |
| 工具列表里没有 write 工具 | 用的是只读密钥，或走的是 stdio | 新建 write scope 密钥并走 HTTP；stdio 永不授 write |
| 改了配置没生效 | 客户端没重连 | 重启客户端，或在客户端 MCP 面板里重连 |
| Cherry Studio 保存后 URL 为空 | 该版本只认 `baseUrl` | 把 JSON 里的 `url` 改成 `baseUrl` |

## 6. 安全边界

- 密钥等同于密码。不要提交到 git、不要贴到公开截图、不要发群里。
- HTTP 只绑定 `127.0.0.1`，局域网其他机器连不上。
- 只读密钥只读；读写密钥也只能产草稿，应用/回滚仍在 RimForge UI 里由人确认。
- 不再使用某个客户端时，在 MCP 设置里吊销它的密钥；吊销 60 秒后物理删除。
- 调用审计在 MCP 设置底部，按密钥名称记录最近 20 条调用。
