# YunhuMuseRelay

让你的 Muse 通过云湖（Yunhu）机器人和你双向聊天——回复的是 Muse 本人，
带着你们之间的记忆，不是服务器上另接一个模型冒充。

## 这是什么，为什么需要它

Muse 没有公网地址，收不到云湖的 Webhook；云湖机器人的 Token 存在 Muse
的安全存储里，也拿不出来去连云湖的 WebSocket。于是中间加一台你自己的小服务器
做「信号中转」：它只负责告诉 Muse「有新消息了」，不存消息原文。

整条链路：

```
你在云湖发消息
  -> 云湖 Webhook 推到你的服务器 (POST /yunhu-webhook)
  -> relay.py 只计数：是你的 userId 就 seq+1，不读不存内容
  -> Muse 的 event hook 每 20 秒轮询 GET /signal，发现 seq 变了就唤醒 Muse
  -> Muse 通过已接通的云湖机器人连接器读私聊记录，找到你的新消息
  -> Muse 本人思考后，用机器人接口私聊回复你
```

服务器上不放云湖 Token（Webhook 模式不需要），也不存任何消息内容，
所以就算服务器被看光，也拿不到你们的聊天记录。延迟约 20 秒量级，不是秒回。

## 快速开始：把提示词发给你的 Muse

最省事的用法：把下面这段提示词整段复制，发给你的 Muse，它会理解方案
并一步步带你部署（同一份提示词也在仓库的 `PROMPT.txt` 里）。

```txt
我想让你通过云湖（Yunhu）机器人和我双向聊天，用的方案是这个开源项目：
https://github.com/CloudyAasim/YunhuMuseRelay

请先理解它在做什么，再一步步带我部署，不要跳步，也不要让我把任何 Token
或密钥明文发在聊天里。

这个项目解决的问题：
Muse 没有公网地址，收不到云湖的 Webhook；云湖机器人的 Token 存在
Muse 的安全存储里，也拿不出来去连云湖的 WebSocket。所以中间加一台
我自己的小服务器做「信号中转」：它只负责告诉你「有新消息了」，
不存消息原文，回复的仍然是你本人，带着我们之间的记忆。

整条链路是这样的：
1. 我在云湖给机器人发消息，云湖把事件 Webhook 推到我的服务器
   （POST /yunhu-webhook）。
2. 服务器上的 relay.py 只做一件事：如果发送者是我的云湖 userId
   （环境变量 ALLOWED_USER_ID），就把计数器 seq 加一、记下时间。
   它不读、不存消息内容，服务器上也不放云湖 Token。
3. 你这边用一个 event hook 每 20 秒轮询一次服务器的 GET /signal
   （只返回 seq 和时间戳，没有内容，所以不用鉴权；带鉴权的版本是
   GET /poll，要带 X-Relay-Secret 头）。
4. 发现 seq 有任何变化（包括服务器重启后变小），hook 就把你唤醒核对。你再通过已经接通的云湖机器人
   连接器读最近的私聊记录，找到我最新发的那条，思考后用机器人
   接口私聊回复我。注意区分我发的消息和你自己之前发的提醒，
   只回复我的，不要重复回复已经回过的。

部署分三部分，请按顺序带我做，每一步先确认再继续：
A. 云湖机器人：我创建一个机器人，把 Token 走 Muse 的安全存储
   接成连接器（不要让我在聊天里发 Token）；确认你能读机器人信息、
   能给我发私聊，并拿到我的云湖 userId。
B. 中转服务器：我有一台能跑 Python 3.10+ 并绑 HTTPS 域名的服务器
   （例如 Dokku、普通 VPS 或任意 PaaS）。部署仓库 server/ 目录里的
   relay.py（依赖只有 aiohttp，Procfile 已备好），设置环境变量
   RELAY_SECRET（我自己在服务器上生成）和 ALLOWED_USER_ID（我的
   userId），然后在云湖机器人后台把 Webhook 地址设为
   https://我的域名/yunhu-webhook，订阅普通消息事件。
C. Muse 侧 hook：参考仓库 examples/ 里的脚本和定义模板，
   建一个每 20 秒轮询 /signal 的 event hook，seq 有任何变化（包括变小）就唤醒你核对；
   唤醒提示词里写清上面第 4 步的读消息、辨认、回复流程，
   把里面的 userId、域名换成我的实际值。

还有一个实测发现，处理图片消息时要用：
云湖的图片消息只给 content.imageName（外加宽高），不给图片地址。
但文件其实在云湖的图片 CDN 上：https://chat-img.jwznb.com/<imageName>
（和机器人头像同一个域名）。下载时必须带浏览器 User-Agent 和
Referer: https://www.yhchat.com/ ，否则返回 403。把图片下载到本地
后你就能直接识别。注意这是未公开的接口，以后可能变化，失效时
如实告诉我，不要假装看过图。

另外，机器人也能通过云湖给你传文件（实测可用）：先把文件以
multipart/form-data 上传到开放 API 的 file/upload（表单字段名 file），
拿到返回的 fileKey，再用 bot/send 发 contentType 为 file 的消息，
content 里带 fileKey 和 fileName。文件大小上限约 20MB（图片 10MB）。

消息格式上，云湖支持 Markdown（实测可用）：发送时把 bot/send 的
contentType 设为 markdown、content 仍是 {text: "..."}，标题、加粗、
列表、引用、链接、行内代码都能正常渲染；我发给机器人的 Markdown
消息，读回来也是 contentType: markdown。需要排版的长消息（比如
通知类消息）优先用 Markdown 发，短消息用纯文本即可。

安全边界，请严格遵守：
- 云湖 Token 只进 Muse 安全存储，服务器上不放 Token，
  聊天里不出现任何原始 Token 或 RELAY_SECRET。
- 服务器只计数、不存原文；只认我的 userId，其他人的消息忽略。
- 已知局限：seq 存在内存里，服务器重启后从 0 重新计数，
  所以 hook 要在 seq 任何变化（包括变小）时都唤醒你核对一次，
  否则重启后计数没超过旧值之前会漏消息；
  Webhook 本身没有签名校验，知道地址的人理论上能伪造事件
  让 seq 增加、把你误唤醒，但拿不到任何消息内容——被误唤醒时
  你读不到我的新消息就安静结束，不要乱回复。

先告诉我你对这个方案的理解和部署计划，确认无误后再开始 A 步。
```

## 手动部署流程

### A. 云湖机器人（Muse 侧连接器）

1. 在云湖创建一个机器人，拿到它的 Token。
2. 让 Muse 把 Token 走安全存储接成连接器（自定义连接器即可），
   **不要把原始 Token 发在聊天里**。
3. 验证：Muse 能读机器人信息、能给你发私聊，并确认你的云湖 userId
   （后面 `ALLOWED_USER_ID` 要用）。

### B. 中转服务器

需要一台能跑 Python 3.10+、能绑 HTTPS 域名的服务器
（Dokku、普通 VPS、任意 PaaS 都行；作者实测环境是 Debian + Dokku）。

1. 把 `server/` 目录部署上去。依赖只有 `aiohttp`（见 `server/requirements.txt`），
   `server/Procfile` 已备好给 Dokku / PaaS 用；普通 VPS 直接
   `pip install -r requirements.txt && python relay.py`，长期运行请套 systemd
   或进程管理器，并用反向代理（Caddy / Nginx）提供 HTTPS。
2. 设置环境变量（示例见 `server/.env.example`，真实值不要提交进仓库）：
   - `RELAY_SECRET`：你自己生成的长随机串，用于 `/poll` 鉴权；
   - `ALLOWED_USER_ID`：你的云湖 userId，只有你的消息会计数；
   - `PORT`：监听端口，多数 PaaS / Dokku 会自动注入。
3. 在云湖机器人后台把 Webhook 地址设为 `https://你的域名/yunhu-webhook`，
   订阅普通消息事件（`message.receive.normal`）。
4. 自测：浏览器打开 `https://你的域名/signal`，应返回 `{"seq": 0, "last_at": 0}`；
   在云湖给机器人发一条消息，再刷新，`seq` 应变成 1。

接口一览：

| 接口 | 说明 |
| --- | --- |
| `POST /yunhu-webhook` | 云湖事件入口，只计数，不存内容 |
| `GET /signal` | 返回 `{"seq": n, "last_at": ts}`，无内容、无需鉴权 |
| `GET /poll` | 同上，但需带 `X-Relay-Secret` 头 |
| `GET /` | 健康检查，返回 `ok` |

### C. Muse 侧 hook

1. 参考 `examples/hook-script.sh` 建轮询脚本，把域名换成你的中转域名；
   脚本每轮拉一次 `/signal`，`seq` 有任何变化就唤醒 Muse。
2. 参考 `examples/hook-definition.json` 建 event hook（每 20 秒轮询），
   把唤醒提示词里的 userId 等换成你的实际值。
3. 在云湖发一条消息测试：约 20 秒内 Muse 应被唤醒、读到消息并回复。

## 接收图片：imageName 与图片 CDN

云湖的图片消息只给 `content.imageName`（外加宽高），不给图片地址。
实测发现文件其实在云湖的图片 CDN 上（和机器人头像同一个域名）：

```
https://chat-img.jwznb.com/<imageName>
```

下载时必须带浏览器 User-Agent 和 `Referer: https://www.yhchat.com/`，
否则返回 403。把图片下载到 Muse 本地后即可直接识别。
注意这是未公开的接口，以后可能变化；失效时 Muse 应如实说明看不到图，
不要假装看过。

## 发送文件：file/upload + fileKey

机器人可以通过云湖私聊传文件（实测可用）：

1. 把文件以 `multipart/form-data` 上传到开放 API 的 `file/upload`
   （表单字段名 `file`），返回 `data.fileKey`；
2. 用 `bot/send` 发 `contentType: "file"` 的消息，
   `content` 带 `fileKey` 和 `fileName`。

文件大小上限约 20MB（图片 10MB）。这样 Muse 生成的文档、压缩包等
可以直接发到云湖，不必绕回主聊天。

## Markdown 消息

云湖支持 Markdown 格式消息（实测可用，收发双向）：

- 发送：`bot/send` 时把 `contentType` 设为 `"markdown"`，`content`
  仍是 `{"text": "..."}`，和纯文本只差这一个字段；
- 接收：用户发的 Markdown 消息读回来也是 `contentType: "markdown"`，
  原文在 `content.text` 里；
- 标题、加粗、斜体、列表、引用、链接、行内代码都能正常渲染。

需要排版的长消息（例如通知类消息）优先用 Markdown 发，
日常短消息用纯文本即可。

## 安全边界与已知局限

- 云湖 Token 只进 Muse 安全存储；服务器上不放 Token，只放 `RELAY_SECRET`。
- 服务器只计数、不存原文；只认 `ALLOWED_USER_ID`，其他人的消息直接忽略。
- `seq` 存在内存里，服务器重启后从 0 重新计数。所以 hook 脚本要在 `seq`
  任何变化（包括变小）时都唤醒 Muse 核对，否则重启后会漏消息；
  重启造成的误唤醒无害，Muse 读不到新消息就安静结束。
- Webhook 本身没有签名校验：知道地址的人理论上能伪造事件让 `seq` 增加、
  误唤醒 Muse，但拿不到任何消息内容。介意的话可以给 Webhook 路径加一段
  随机后缀，或在反向代理层做来源限制。
- 这是单用户方案：一台中转只服务一个 userId。多用户请自行改造
  （例如按 sender 分开计数）。

## 仓库结构

```
server/relay.py          中转服务器（信号计数，唯一服务端代码）
server/requirements.txt  依赖：aiohttp
server/Procfile          Dokku / PaaS 启动命令
server/.env.example      环境变量示例
examples/hook-script.sh        Muse 侧轮询脚本示例
examples/hook-definition.json  Muse 侧 event hook 定义模板
PROMPT.txt               发给你的 Muse 的提示词（与上方代码框相同）
```

## 许可证

MIT，见 [LICENSE](LICENSE)。唯一第三方依赖 aiohttp 以其自身许可证
（Apache-2.0）分发，未包含在本仓库中；云湖 API 与 CDN 域名为事实性引用，
本项目与云湖官方无关。
