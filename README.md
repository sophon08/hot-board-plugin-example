# 小冒险插件示例

这是 [hot-board](https://github.com/sophon08/hot-board) 的工具插件示例。站长在后台「插件」页添加本仓库，同步并通过自检、启用，再在 bot 的工具白名单里勾上「小冒险示例」，模型就能掷骰、看场景图、读场景文字，并给出可点选项。热榜检索仍是内置工具，不从插件来。

主站只读**仓库根目录**的 `plugin.json`（`agent/plugins/install.ts` 用检出目录下的 `plugin.json`）。`python-example/` 是对照，安装本仓库时不会被加载。

插件 id 是 `adventure`。模型看到的工具名是 `adventure__roll_dice`、`adventure__show_scene`、`adventure__read_scene`、`adventure__show_choices`。打开存档后，主站还会加上 `adventure__save_state` 和 `adventure__load_state`。

## 目录结构

```
plugin.json                 主站读取的清单，必须在仓库根目录
server.mjs                  Node 入口，只用内置模块
assets/scenes/*.png         可对外显示的图片
materials/scenes/*.txt      只给工具读的原文，不走图片路由
art/*.svg                   上面三张 PNG 的手绘源文件
python-example/             Python 对照，主站不加载
LICENSE                     MIT
```

`assets/` 里的文件才会变成图片地址。`materials/` 里的文本由工具自己读，主站不把它当成图片。

## plugin.json

根目录这份清单决定插件是谁、用什么解释器、声明哪些工具。主站不执行清单里的命令，也不能在里面写参数、环境变量、网络或绝对路径。文件超过 64000 字节会被拒绝。

```json
{
  "id": "adventure",
  "name": "小冒险示例",
  "description": "掷骰、按场景显示手绘图片、给出可点选项，并朗读一小段原创场景文字。存档由主站代管。",
  "version": "0.1.0",
  "runtime": "node",
  "entry": "server.mjs",
  "state": true,
  "tools": [
    { "name": "roll_dice", "description": "……", "card": "dice" },
    { "name": "show_scene", "description": "……", "card": "image" },
    { "name": "read_scene", "description": "……" },
    { "name": "show_choices", "description": "……", "card": "choice" }
  ]
}
```

| 字段 | 含义 | 限制 |
| --- | --- | --- |
| `id` | 插件 id。白名单里的一项就是它，工具名前缀也是它 | 2–32 位。小写字母开头，其余为小写字母、数字、短横线，即 `^[a-z][a-z0-9-]{1,31}$`。不能是 `hot` 或 `hotboard`。同一站点里不能有第二个仓库使用同一个 id |
| `name` | 后台和白名单上的显示名 | 必填。去掉首尾空白后截到 40 字 |
| `description` | 插件简介 | 必填。截到 200 字 |
| `version` | 版本字符串，原样保存 | 必填。截到 32 字 |
| `runtime` | 解释器 | 只能是 `node` 或 `python` |
| `entry` | 入口文件 | 插件目录内的相对路径。不能是绝对路径，不能含 `..`、空段或反斜杠，字符只允许 `a-zA-Z0-9_./-` |
| `state` | 是否由主站代管存档 | 只有 JSON 布尔值 `true` 才打开。不写或写成别的值都是关闭 |
| `tools` | 工具声明 | 1–32 个，每项是对象 |
| `tools[].name` | 工具本地名 | 小写字母开头，后面最多 48 位小写字母、数字、下划线，即 `^[a-z][a-z0-9_]{0,48}$`。不能与热榜工具重名，也不能叫 `save_state` 或 `load_state` |
| `tools[].description` | 清单里的说明 | 截到 300 字。模型实际看到的说明来自进程 `tools/list` 的 `description`（同步时截到 500 字）。本示例两边写成同一句 |
| `tools[].card` | 卡片类型 | `dice`、`image` 或 `choice`，也可以不写。`read_scene` 不写，主站就不会为它画卡片 |

留给热榜和主站、不能当作插件工具名的名字：`list_dates`、`list_tags`、`read_daily`、`search_items`、`read_items`、`item_history`、`read_weekly`、`open_url`、`save_state`、`load_state`、`hb_ask_choice`、`hb_request_permission`、`hb_card`。

同步时，工具名集合必须和进程 `tools/list` 完全一致：少一个、多一个都不切换版本。卡片类型以清单为准；`inputSchema` 和给模型看的说明以 `tools/list` 为准。

模型看到的名字是 `<插件 id>__<工具名>`，例如 `adventure__roll_dice`。插件进程收到的仍是不带前缀的 `roll_dice`。

## 协议

一行一个 JSON-RPC，UTF-8，换行分隔。Node 和 Python 用同一份协议。标准输入结束后进程退出。不要往标准输出打日志；失败时主站会把标准错误的末尾附到错误信息里。

主站自检发给插件的是下面三行，一行一个 JSON：

```text
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"hot-board","version":"0.8.0"}}}
{"jsonrpc":"2.0","method":"notifications/initialized"}
{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}
```

`initialize` 的响应：

```json
{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-06-18","capabilities":{"tools":{}},"serverInfo":{"name":"adventure","version":"0.1.0"}}}
```

`notifications/initialized` 没有 `id`，插件不回复。

`tools/list` 的响应里，每个工具都要有非空 `description`，以及对象形式的 `inputSchema`（不能是数组）。`inputSchema` 序列化后不能超过 8000 字符。名字必须和 `plugin.json` 一致。

```json
{"jsonrpc":"2.0","id":2,"result":{"tools":[
  {"name":"roll_dice","description":"用安全随机掷骰，并返回骰子卡片。notation 填表达式，例如 1d20、2d6+3，面数只接受 4、6、8、10、12、20、100。返回文字用口语。对玩家说「掷一个 20 面骰子」，不要说 1d20、d20 或 NdM。","inputSchema":{"type":"object","properties":{"notation":{"type":"string","description":"骰子表达式，如 1d20 或 2d6+3"}},"required":["notation"],"additionalProperties":false}},
  {"name":"show_scene","description":"按场景 id 显示预制图片。可用 gate（村口石门）、cave（山腰洞窟）、shrine（林间神社）。","inputSchema":{"type":"object","properties":{"scene":{"type":"string","enum":["gate","cave","shrine"],"description":"场景 id：gate、cave、shrine"}},"required":["scene"],"additionalProperties":false}},
  {"name":"read_scene","description":"按场景 id 读取一段场景文字。可用 gate（村口石门）、cave（山腰洞窟）、shrine（林间神社）。","inputSchema":{"type":"object","properties":{"scene":{"type":"string","enum":["gate","cave","shrine"],"description":"场景 id：gate、cave、shrine"}},"required":["scene"],"additionalProperties":false}},
  {"name":"show_choices","description":"把一组可点选项交给用户。用户仍可自己打字。label 是按钮文字，value 是点下去发出的那句话；不写 value 就发 label。","inputSchema":{"type":"object","properties":{"prompt":{"type":"string","description":"可选提示，例如：接下来你打算做什么？"},"options":{"type":"array","description":"1–6 个选项。每项 label 必填，value 可选。","items":{"type":"object","properties":{"label":{"type":"string","description":"按钮文字，最多 80 字"},"value":{"type":"string","description":"点下去发出的用户消息，最多 200 字。不写就发 label"}},"required":["label"],"additionalProperties":false}}},"required":["options"],"additionalProperties":false}}
]}}
```

正式调用是 `tools/call`。参数名是不带前缀的本地名。

请求：

```json
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"roll_dice","arguments":{"notation":"2d6+3"}}}
```

响应（点数每次不同，下面只说明形状）：

```json
{"jsonrpc":"2.0","id":3,"result":{"content":[{"type":"text","text":"掷了 2 个 6 面骰子，点数是 4、5，再加 3，合计 12。"}],"isError":false,"card":{"type":"dice","notation":"2d6+3","rolls":[4,5],"modifier":3,"total":12}}}
```

参数不合法时仍返回 `result`，用 `isError: true`，不带 `card`：

```json
{"jsonrpc":"2.0","id":4,"result":{"content":[{"type":"text","text":"没有这个场景。可用 gate、cave、shrine。"}],"isError":true}}
```

未知方法且带了 `id` 时返回错误对象，码为 `-32601`：

```json
{"jsonrpc":"2.0","id":9,"error":{"code":-32601,"message":"method not found: foo"}}
```

空行和无法解析的行会被忽略。也实现了 `ping`，主站自检不会发它。

## 工具

白名单勾上的是整个插件 `adventure`，不是单个函数。对话里的名字带前缀。

### `roll_dice`（`adventure__roll_dice`）

掷骰，并返回骰子卡片。随机数用 `crypto.randomInt`。

| 参数 | 类型 | 说明 |
| --- | --- | --- |
| `notation` | string，必填 | `NdM`、`NdM+K` 或 `NdM-K`。空格会去掉。`N` 为 1–20，`M` 只能是 4、6、8、10、12、20、100，`K` 为 -100–100。这只是调用参数，不要原样说给玩家 |

返回给模型的文字用口语，不写 NdM。两颗 6 面再加 3：`掷了 2 个 6 面骰子，点数是 4、5，再加 3，合计 12。` 一颗且没有修正时不写合计，例如 `掷了一个 20 面骰子，点数是 14。` 修正为负时写「再减」。`card` 见下一节，主站凭它画出骰子。无法识别时 `isError` 为 true，说明允许的写法。

### `show_scene`（`adventure__show_scene`）

按场景 id 返回图片卡片。调用方只给 id，不给文件路径。

| 参数 | 类型 | 说明 |
| --- | --- | --- |
| `scene` | string，必填 | `gate`、`cave`、`shrine` |

| id | 标题 | 图片 | 说明文字 |
| --- | --- | --- | --- |
| `gate` | 村口石门 | `scenes/gate.png` | 夜色中的村口石门 |
| `cave` | 山腰洞窟 | `scenes/cave.png` | 山腰裂开的窄洞窟 |
| `shrine` | 林间神社 | `scenes/shrine.png` | 林间空地上的小神社 |

成功时文本是两行，例如：

```text
村口石门
图片 scenes/gate.png。
```

`card` 为 `{ "type": "image", "asset": "scenes/gate.png", "alt": "夜色中的村口石门" }`。未知 id 时 `isError` 为 true。

### `read_scene`（`adventure__read_scene`）

从 `materials/scenes/<id>.txt` 读取原文。参数与 `show_scene` 相同。返回去掉首尾空白后的全文，不带卡片。三篇都是为本示例写的中文短文，标题分别是「村口石门」「山腰洞窟」「林间神社」。

`gate` 的返回是：

```text
村口石门

夜色里的村口只剩一扇石门。左灯笼灭了，右灯笼还在晃。门内左手是客栈的窗光，右手一条土路没入山脚。门槛上有一串新泥印，朝山上走。
```

### `show_choices`（`adventure__show_choices`）

问玩家下一步时返回选项卡片。这次调用不暂停智能体，玩家也可以直接打字。不要改用主站的 `hb_ask_choice`（那个会暂停一轮等选择）。

| 参数 | 类型 | 说明 |
| --- | --- | --- |
| `prompt` | string，可选 | 按钮上方的提示。空白收成一行，最多 200 字。不写、或是空字符串，卡片里就不放 `prompt` |
| `options` | array，必填 | 1–6 个选项。少了、多了，或不是数组，都是错误 |

每个选项是对象：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `label` | string，必填 | 按钮文字。空白收成一行，最多 80 字 |
| `value` | string，可选 | 点下去当作玩家原话发出的句子。空白收成一行，最多 200 字。不写，或收成一行后和 `label` 一样，卡片里就不带 `value`，主站点击发送 `label` |

合法时文本形如：

```text
接下来你打算做什么？
可点选项：推开木门（发出「我推开木门」）、留在原地。用户也可以直接打字。
```

没有 `prompt` 时只有第二行。`card` 见下一节。选项个数、类型或长度不合法时 `isError` 为 true，不带 `card`。超长文字直接拒绝，不截断。

## 卡片

插件在 `tools/call` 的结果里加 `card`。主站再核对一遍，对不上就不画，文字仍然返回。

骰子卡片：

```json
{ "type": "dice", "notation": "1d20", "rolls": [14], "modifier": 0, "total": 14 }
```

主站用同一条规则重算：颗数 1–20，面数只能是 4、6、8、10、12、20、100，修正值 -100–100，每颗点数在 1 到面数之间，颗数与表达式一致，合计等于点数之和再加修正值。Node 必须用 `crypto.randomInt`（本示例的范围是 `randomInt(1, 面数 + 1)`）。Python 对照用 `secrets`。

图片卡片不要给网址，只给 `assets/` 里的相对路径：

```json
{ "type": "image", "asset": "scenes/gate.png", "alt": "夜色中的村口石门" }
```

主站确认文件就在这次检出的 `assets/` 下、非空、不超过 5MB，后缀是 png、jpg、jpeg、webp、gif，然后把它变成：

```text
/api/plugin-assets/adventure/<40位提交sha>/scenes/gate.png
```

`alt` 会被收成一行并截到 80 字。路径里不能有空段、`.` 或 `..`。

选项卡片让玩家点一句，主站就把对应文案当成玩家刚说的那句话发进当前对话。输入框一直可以打字，这张卡不暂停本轮。

```json
{
  "type": "choice",
  "prompt": "接下来你打算做什么？",
  "options": [
    { "label": "推开木门", "value": "我推开木门" },
    { "label": "留在原地" }
  ]
}
```

| 字段 | 限制 |
| --- | --- |
| `prompt` | 可选。空白收成一行，最多 200 字。不写就不出现在卡片里 |
| `options` | 必填，1–6 个。多了或少了都不画 |
| `options[].label` | 必填。空白收成一行，最多 80 字 |
| `options[].value` | 可选。空白收成一行，最多 200 字。不写，或和 `label` 一样时，点击发送 `label` |

不合法时插件返回 `isError: true`，并且不带 `card`。主站还会再核对一遍：超限、缺 `label` 或类型不对时不画卡片，把这次工具结果标成失败，错误写在返回文字里，例如 `选项卡片无效：最多 6 个选项。` 不截断，也不抛异常。

玩家点过之后，或后面又有了新的用户消息，按钮失效。同一轮里更早的选项卡同样失效。这和 `hb_ask_choice` 不是一回事：后者会暂停本轮等用户选完，选项卡不能禁止自由输入。

## 存档

`state: true` 只是向主站声明「这个插件要存档」。存档工具由主站提供，插件进程不实现、也不能在 `tools` 里声明 `save_state` / `load_state`。

启用并被 bot 勾上之后，模型会看到：

| 名字 | 作用 |
| --- | --- |
| `adventure__load_state` | 读取这个会话的存档。参数是空对象 |
| `adventure__save_state` | 用参数 `state` 整份替换存档。必须是 JSON 对象或数组 |

如果这次对话只挂了这一个打开存档的插件，另外还有不带前缀的 `load_state` 和 `save_state`，指向同一个插件。同时挂了多个会存档的插件时，不带前缀的名字会失败，必须用 `adventure__save_state` 这种带 id 的名字。

约定好的存档形状（由提示词约定，插件不解释里面的字段）：

```json
{ "scene": "gate", "hp": 12, "maxHp": 12 }
```

规则：

- 只对登录用户开放。访客得到的原文是 `存档只对登录用户开放。`
- 还没有存档时，读取得到 `这个会话还没有存档。`
- 保存成功得到 `已保存这个会话的存档。`
- 每次保存都是整份替换，不是合并字段。
- 正文是 `JSON.stringify` 的结果，UTF-8 字节数最大 65536（64KB）。超过时得到 `存档超过 65536 字节。`
- 字符串、数字、`null` 都不能作为存档，必须是对象或数组。
- 文件在 `HOT_BOARD_DATA/plugin-state/adventure/<threadId>.json`。线上数据目录是 `/opt/hot-board/shared/data`，所以实际文件在其中的 `plugin-state/`。删掉会话时一并删除；删除插件时会清掉这个 id 下的全部存档。
- 插件进程读不到这份文件。它在数据目录里，不在检出目录里。

HP 不由插件计算。示例提示词让模型自己读档、掷骰、再整份写回。

## 沙箱

自检和正式调用走同一条启动路径：监督器拉起插件进程，外面套 srt。

进程能做的：

- 读取本次检出（`plugin.json`、入口、`assets/`、`materials/`）和解释器所在目录。
- 把临时文件写到主站创建的那个临时目录。`HOME` 和 `TMPDIR` 都被指到这里。
- 工作目录是检出根目录。

进程不能做的：

- 没有网络：域名白名单是空的，不能监听本地端口，也没有 unix socket。
- 不能改检出里的文件。检出只读，所以不能写 `assets/`、`materials/` 或插件目录里的其他路径。
- 不能读服务器原来的家目录、`HOT_BOARD_DATA`（含数据库和存档）、站点代码目录、`local.env`，也读不到 agy / cursor 的登录目录。
- 看不到主站进程里的其他环境变量。实际只有 `PATH`（`/usr/bin:/bin:/usr/local/bin`）、指向临时目录的 `HOME` 和 `TMPDIR`、`LANG`、`LC_ALL`、`PYTHONUNBUFFERED`、`PYTHONDONTWRITEBYTECODE`、`PYTHONNOUSERSITE`、`NO_COLOR`、`NODE_ENV`。
- 临时目录在会话结束时删除，不能拿来当存档。

问答沙箱里的 agent 仍然只连接名为 `hot-board` 的 MCP。插件调用经本机套接字转给监督器。套接字上的令牌只在这次会话有效，不进数据库，也不进页面。

Node 用 `HOT_BOARD_NODE`，没设置时用主站自己的 `node`。Python 用 `HOT_BOARD_PYTHON`（必须是绝对路径），否则用 `python3`。服务器上还需要 `srt`（或 `HOT_BOARD_SRT`）、`git`，以及和问答沙箱一样的 bubblewrap、socat、ripgrep。

## 依赖

不要装依赖。主站不会为插件运行 `npm install` 或 `pip`。Node 只能使用语言自带模块；本入口用的是 `node:crypto`、`node:fs`、`node:readline`、`node:path`。Python 只能使用标准库，或已经放进仓库的纯 Python 文件。本仓库没有 `package.json`。

## 本地自测

不需要主站。在仓库根目录把 JSON-RPC 喂给入口，标准输入结束后进程会退出。把下面整段贴进终端即可：

```sh
printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"hot-board","version":"0.8.0"}}}' \
  '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}' \
  '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"roll_dice","arguments":{"notation":"2d6+3"}}}' \
  '{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"show_scene","arguments":{"scene":"gate"}}}' \
  '{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"read_scene","arguments":{"scene":"gate"}}}' \
  '{"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"show_choices","arguments":{"prompt":"接下来你打算做什么？","options":[{"label":"推开木门","value":"我推开木门"},{"label":"留在原地"}]}}}' \
  | node server.mjs
```

Python 对照（主站不会这样启动它）：

```sh
printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"hot-board","version":"0.8.0"}}}' \
  '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}' \
  '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"roll_dice","arguments":{"notation":"1d20"}}}' \
  '{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"show_scene","arguments":{"scene":"shrine"}}}' \
  '{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"read_scene","arguments":{"scene":"cave"}}}' \
  '{"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"show_choices","arguments":{"prompt":"接下来你打算做什么？","options":[{"label":"推开木门","value":"我推开木门"},{"label":"留在原地"}]}}}' \
  | python3 python-example/server.py
```

主站同步时的自检只确认进程能起来，并且 `tools/list` 的名字集合和 `plugin.json` 一致，同时每个工具有非空说明和对象形式的 `inputSchema`。自检不负责把每个工具都调用一遍。上面的命令把四个工具都调用了。自检在服务器上跑在 srt 里；没有 `srt` 时，主站自己的测试会改走不进沙箱的直接启动。

## 在后台添加

页面标题是「工具插件」。只接受 `https://github.com/所有者/仓库`，不能填命令或路径。

本仓库是公开的，填写：

| 表单项 | 填写 |
| --- | --- |
| 仓库地址 | `https://github.com/sophon08/hot-board-plugin-example` |
| 分支 | `main` |
| 提交 | 留空，表示用这个分支的最新提交 |

地址可以带 `.git`，主站会收成不带 `.git` 的形式。提交若要钉死，填 7–40 位十六进制 SHA。公开仓库不需要 `HOT_BOARD_GITHUB_TOKEN`。

然后：

1. 点添加。新记录是未启用，还没有检出。
2. 点同步。主站浅克隆指定分支或提交，在沙箱里做自检。通过之后，`current` 指向这次检出，并留下上一版（第一次同步没有上一版）。失败不切换，错误显示在这张卡片上。
3. 自检通过后点启用。插件 id `adventure` 出现在 bot 的工具勾选里，显示名是「小冒险示例」。
4. 打开要测试的 bot，在工具白名单里勾上这一项并保存。一项对应整个插件。
5. 以后更新：再点同步。想退回上一版就点回滚；回滚前会再对上一版做自检，没有上一版时按钮不可用。
6. 停用后，对话里不再挂载。已经勾过的项会显示「未安装或未启用」，保存时可以留着。删除前要先停用；删除会清掉检出和这个插件的存档。

没有 webhook，推了新提交要自己再点同步。

同一套操作可以用站点目录里的命令（`HOT_BOARD_DATA` 指向共享数据目录）。`<id>` 是 `list` 第一列的数字，不是 `adventure`：

```sh
node bin/plugin.ts list
node bin/plugin.ts sync <id>
node bin/plugin.ts enable <id>
node bin/plugin.ts rollback <id>
node bin/plugin.ts disable <id>
```

## 给 bot 的示例系统提示词

贴到该 bot 的提示词里。插件不强制这些规则，HP 全靠模型读档、掷骰、再整份写回。

```text
你在带一位玩家玩一个很小的中文冒险。场景只有三处：gate 村口石门、cave 山腰洞窟、shrine 林间神社。不要编造工具没有返回的地点、原文或图片。

使用这些工具：
- 开场先调用 adventure__load_state。没有存档就从 gate 开始，HP 12，上限 12。
- 进入一个场景时，先 adventure__read_scene，再 adventure__show_scene。讲述时用读到的原文，不要改写里面的事实。
- 问玩家下一步做什么时，调用 adventure__show_choices，不要只在正文里列举选项。
- label 用短动作，value 写成玩家会说的那一句。主站会把 value（没有则 label）当成玩家的原话发回来，按这句话继续冒险。
- 玩家仍然可以自己打字。不要拒绝自由输入，也不要改用 hb_ask_choice。
- 玩家已经点过或打过字之后，不要再为同一个问题发一张新的选项卡。
- 玩家的行动有风险时调用 adventure__roll_dice。掷一个 20 面骰子，需要 12 点以上才成功。调用时 notation 仍写 1d20。失败扣 2 点 HP，最低为 0；成功回复 1 点，不超过上限。按工具返回的口语把点数告诉玩家。不要自己编点数。
- 向玩家描述掷骰时用口语，不出现 NdM 记法，也不要说「1d20」「d20」或「检定」。
- 每次结算后立刻 adventure__save_state。参数 state 是整份存档，例如 {"scene":"cave","hp":10,"maxHp":12}。存档会整份替换，不要只传变化的字段。
- HP 到 0 就结束这次冒险，并仍保存一次。

如果同时还挂了别的会存档的插件，不要用没有前缀的 save_state / load_state，改用 adventure__save_state 和 adventure__load_state。
```

## Python 对照

`python-example/` 用标准库实现同一份协议和同样的四个工具。骰子用 `secrets`。它带自己的 `plugin.json`（id 为 `adventure-py`）、`assets/` 和 `materials/`，可以单独用上面的 `python3` 命令自测。

主站安装 `sophon08/hot-board-plugin-example` 时只认根目录的 `plugin.json`，运行时是 `node`，入口是 `server.mjs`。子目录里的清单不会被同步进去。

## 图片

`assets/scenes/` 下的三张 PNG 由 `art/*.svg` 光栅化而来。图形是为本示例画的简单几何场景：村口石门、山腰洞窟、林间神社。没有使用第三方图库，也没有来历不明的图片。Python 目录里的 PNG 是同一批文件的副本，方便那个目录单独运行。

## 许可

[MIT](LICENSE)。
