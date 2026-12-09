# AGENT.md — BFV-Tonga-AI-Patch 开发与维护指南

本文件为 AI 编程助手与贡献者提供项目架构索引、核心约束与常见改动流程，帮助快速定位文件并避免破坏上游兼容性。

## 一、项目定位

- **目标**：为《战地 5》TONGA 服务端插件 `Tonga-Bots`（v0.1.0）提供**非破坏性 AI 平衡与行为优化补丁**，以及零第三方依赖的本地中文 Web 调校台。
- **核心原则**：
  1. **不打包上游源码**：仓库只存放独立新增模块（`overlay/`）和基于文本锚点 + SHA-256 校验的差量规则（`patches/manifest.json`）。
  2. **薄挂钩（Minimal Diff）**：所有复杂逻辑（误差公式、隐蔽追踪、反坦克并发锁、装备黑名单、进点与洞穴脱困策略）集中在 `overlay/Server/Tune.lua`；上游脚本仅插入 1–5 行挂钩调用。
  3. **纯标准库**：补丁器与本地 Web 控制台均只使用 Python 3.10+ 标准库，无需 `pip install` 或 Node 构建链。

## 二、目录结构与职责索引

```text
BFV-Tonga-AI-Patch/
├── overlay/                      # 直接复制到 Tonga-Bots 的独立 Luau 模块
│   ├── Shared/TunePresets.lua    # 内置 4 套预设数值与键注册表
│   └── Server/Tune.lua           # 全部运行期 AI 调优逻辑与统计摘要
├── patches/
│   └── manifest.json             # 适配的上游 17 个文件 SHA-256 基线与精确锚点补丁
├── schema/
│   └── params.json               # 单一参数元数据真源（58 项参数、预设、101 项资产对照表）
├── scripts/
│   ├── patcher.py                # 补丁安装/校验/备份/还原、settings.txt 读写、TONGA 日志解析、自定义预设存储
│   └── build_release.py          # 自动拉取官方 Python Embeddable 并打包免安装 win-x64 Release ZIP
├── gui/
│   ├── server.py                 # 127.0.0.1 本地 ThreadingHTTPServer 与 JSON API
│   └── static/
│       ├── index.html            # 调校台页面结构（参数调校 / 资产对照表 / 对局统计 / 安装与还原）
│       ├── styles.css            # 浅色战术制图样式与零平移布局约束
│       └── app.js                # 前端交互、实时 SVG 交战剖面图、预设与资产同步
├── 一键安装.bat                  # 纯 ASCII + CRLF，调用 patcher.py install --friendly
├── 一键卸载还原.bat              # 纯 ASCII + CRLF，调用 patcher.py uninstall --friendly
├── 校验状态.bat                  # 纯 ASCII + CRLF，调用 patcher.py status --friendly
├── 参数控制台.bat                # 纯 ASCII + CRLF，启动 gui/server.py
├── .gitignore                    # 排除 backups/、patcher_config.json、custom_presets.json 等本地文件
└── .gitattributes                # 强制 *.bat 使用 CRLF 行尾，避免 cmd.exe 解析异常
```

## 三、关键技术约束（改动前必读）

### 1. Luau 语法与模块路径
- TONGA 服务端运行 **Luau**（支持 `+=`、`-=`、`continue`、`math.clamp`、`vector.create`、`table.clear`），但也兼容标准 Lua 5.1 写法。新增代码请避免 Lua 5.2+ 独有语法（如 `goto`）。
- 模块 `require` 路径遵循 `Tonga-Bots` 相对规范：
  - `Server/*.lua` 中写 `require('Tune')`
  - `Server/Combat/*.lua`、`Server/Movement/*.lua`、`Server/Objectives/*.lua` 中写 `require('../Tune')`
  - `Server/Tune.lua` 中写 `require('../Shared/Config')` 和 `require('../Shared/TunePresets')`
- `Server/Commands.lua` 的 `parse()` 仅接受 `number >= 0`、`boolean`、`string`，因此**所有新增数值参数必须非负**。

### 2. 新增一个调优参数的完整同步清单
新增或修改任何参数时，必须保持以下 **4 处完全一致**：
1. `overlay/Shared/TunePresets.lua`：4 套预设（`vanilla` / `balanced` / `casual` / `armour_friendly`）均需包含该键，且 `vanilla` 必须 100% 还原原版行为。
2. `patches/manifest.json` -> `Shared/Config.lua` 补丁块：写入 `balanced` 默认值。
3. `overlay/Server/Tune.lua` + 对应上游文件 hunk：接入运行期读取逻辑。
4. `schema/params.json`：添加参数元数据（`min` / `max` / `step` 必须使全部预设值精确对齐步进）及 4 套预设值。

### 3. 上游 Tonga-Bots 更新后的适配流程
- 不要盲目覆盖 `manifest.json`：先运行 `python scripts/patcher.py status` 查看哪些文件变为 `upstream_compatible` 或 `incompatible`。
- 只需更新失效文件的 `vanilla_sha256` 与对应 hunk 的 `find` 上下文，保持每个 `find` 在原文件中**唯一匹配（count == 1）**。
- `backups/vanilla_snapshot/` 仅在首次安装时创建，用于一键回退；绝不要提交到 Git。

### 4. Windows 批处理与编码规范
- 所有 `.bat` 文件**禁止写入中文字符**且**必须使用 CRLF（`\r\n`）行尾**（受 `.gitattributes` 保护），优先调用同目录 `runtime\python.exe`（免安装版），缺失时再回退系统 `python`，中文提示统一交由 `patcher.py --friendly` 在 `chcp 65001` + `PYTHONUTF8=1` 下输出。

### 5. 前端 GUI 设计与防偏移约束
- 保持冷矿石浅色战术制图视觉体系与 3 级正文排版，不堆砌装饰性徽章/嵌套卡片。
- `html { overflow-y: scroll; scrollbar-gutter: stable; }` 与标签 `data-label` 粗体宽度预留不可删去，它们用于保证切换不同高度分类页时 **0 px 水平平移**。

## 四、常用验证命令

```powershell
# 1. 仅校验锚点与上游文件兼容性（不写入游戏目录）
python scripts/patcher.py status
python scripts/patcher.py dry-run

# 2. 启动本地调校台（不自动弹浏览器，便于调试）
python gui/server.py --no-browser --port 18865

# 3. 检查 schema/params.json 中全部滑块步进与预设值是否精确对齐
python -c "import json; s=json.load(open('schema/params.json',encoding='utf-8')); pm={p['key']:p for p in s['params'] if p['type']=='number'}; bad=[(pr['id'],k) for pr in s['presets'] for k,p in pm.items() if abs((pr['values'][k]-p['min'])/p['step']-round((pr['values'][k]-p['min'])/p['step']))>1e-4]; assert not bad, bad; print('OK:', len(s['params']), 'params,', len(s['assetCatalog']), 'assets')"
```

## 五、安全边界

- 本项目仅修改离线 / 私人 TONGA 服务端插件目录内的 Lua 文件，不注入任何 DLL，严禁用于官方联机服务器。
- 修改 `patcher.py` 时须确保任何锚点校验失败均在写入磁盘前中止，保证原版插件不被半途写坏。
