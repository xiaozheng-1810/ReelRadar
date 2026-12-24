# 开发环境安装与启动

## 1. 环境要求

- Windows 10/11
- Python 3.11+（当前开发机为 Python 3.14）
- Node.js 20+（前端脚手架建立后需要）
- Google Chrome 或 Microsoft Edge
- Git

## 2. 首次安装

```powershell
cd D:\Desktop\电商素材拉取项目
powershell -ExecutionPolicy Bypass -File scripts\setup_dev.ps1
```

脚本会：

1. 在项目根目录创建 `.venv`；
2. 安装 `backend/requirements.txt`；
3. 若 `frontend/package.json` 已存在，执行 `npm install`；
4. 若 `.env` 不存在，从 `.env.example` 复制一份空模板。

> `.venv`、`.env`、`data/` 和构建产物已被 `.gitignore` 忽略。

## 3. 配置环境变量

编辑本机 `.env`。常用变量：

| 变量 | 说明 | 默认 |
|---|---|---|
| `CMM_HOST` / `CMM_PORT` | 本地服务监听地址 | `127.0.0.1:8765` |
| `CMM_DATA_DIR` | 数据目录；开发时默认 `data/`，打包后默认 `%LOCALAPPDATA%\ChanmamaLiveManager` | 自动 |
| `CMM_TARGET_URL` | 目标页面 | 蝉妈妈直播引流素材页 |
| `CMM_CHROME_PATH` | Chrome/Edge 路径 | 自动探测 |
| `CMM_TARGET_PHONE` / `CMM_TARGET_PASSWORD` | 可选的自动登录凭据；也可留空并人工登录 | 空 |
| `CMM_TOP_N` | 每次抓取数量，最大 10 | `10` |
| `CMM_MIN_DELAY_SECONDS` / `CMM_MAX_DELAY_SECONDS` | 卡片切换随机等待 | `5` / `12` |
| `CMM_SCHEDULER_MIN_INTERVAL_MINUTES` | 定时任务最低周期 | `15` |
| `CMM_DISABLE_SCHEDULER` | 测试时设为 `1` 关闭后台调度 | 未设置 |

**禁止**把填写了真实凭据的 `.env` 提交到 Git。

## 4. 启动后端

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start_backend.ps1
```

启动后访问 `http://127.0.0.1:8765/api/health` 确认服务正常。前端尚未构建时，根路径返回 503 提示，API 文档在 `/api/docs`。

## 5. 启动前端（M5 建立脚手架后）

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start_frontend.ps1
```

Vue 开发服务器默认使用 Vite 端口并把 `/api` 代理到后端。

## 6. 运行检查

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_checks.ps1
```

测试使用临时目录和临时 SQLite，不会写入正式 `data/`。真实目标站受控验收见 `skills/cmm-test-release/SKILL.md`。

## 7. 常见问题

- **未找到 Chrome/Edge**：设置 `CMM_CHROME_PATH` 指向 `chrome.exe` 或 `msedge.exe`。
- **登录失效**：在系统设置中打开目标站登录窗口人工完成，或临时在 `.env` 配置凭据后重启；不要把密码写入其他文件。
- **端口占用**：修改 `.env` 的 `CMM_PORT`，并同步前端代理配置。
- **前端尚未建立**：目前处于 M0，前端脚手架将在任务 M5-01 创建。
