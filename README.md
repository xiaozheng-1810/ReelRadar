# 归领素材雷达（电商素材拉取项目）

面向电商部门的本地直播引流素材管理工具：按筛选条件抓取蝉妈妈「直播引流素材」当前排序前 10 条视频，保存 MP4、封面、账号与投放指标、来源链接和榜单快照；同条件再次抓取时与上次快照比较更新；提供中文 Vue 运营后台、任务中心、回收站、定时任务和 Windows 本地 exe。

> 本工具只做本地素材管理，不破解目标站加密/签名/验证码/权限控制；抓取采用已登录浏览器单并发、随机等待、风控即停，不自动重试。

## 交付物与启动

- **打包版（推荐）**：双击 `dist\ChanmamaLiveManager\ChanmamaLiveManager.exe`，程序启动本地服务并自动打开 `http://127.0.0.1:8765/`。
  - 运行数据默认写入 `%LOCALAPPDATA%\ChanmamaLiveManager`（数据库 `app.db`、媒体 `media\`、目标站会话 `target_session\`）。
  - 需要系统已安装 Chrome 或 Edge；找不到时设置 `CMM_CHROME_PATH` 指向浏览器可执行文件。
  - 首次打开后在页面注册本地应用账号（与目标站账号无关），再到「系统设置」打开目标站登录窗口人工登录。
- **本地开发版**：项目根目录执行 `powershell -ExecutionPolicy Bypass -File scripts\setup_dev.ps1`，再分别运行 `scripts\start_backend.ps1` 与 `scripts\start_frontend.ps1`；开发时数据默认在项目 `data\`。

## 使用流程

1. 注册并登录本地应用（所有本地用户共享作品库）。
2. 到「系统设置」登录目标站、刷新结构感知；待适配筛选项会明确标注原因，后端拒绝执行，不会静默忽略。
3. 在「筛选条件」创建条件，点击「立即抓取」；任务中心可看到进度、日志和错误原因。
4. 在「榜单」查看新增/保留/移出与排名变化；在「作品库」播放视频、查看封面、软删除到回收站；彻底删除仅限回收站并检查共享文件引用。
5. 可按需在「定时任务」创建自动抓取（最低 15 分钟）；风控停止后关联定时任务会自动暂停，需人工确认后手动重新启用。

## 数据目录与备份

- 打包版：`%LOCALAPPDATA%\ChanmamaLiveManager\`；开发版：项目 `data\`（可用 `CMM_DATA_DIR` 覆盖）。
- **备份**：先关闭应用（或确认无任务运行），**整体复制整个数据目录**（包括 `app.db`、可能存在的 `app.db-wal`/`app.db-shm`、`media\`、`target_session\` 等）到备份位置；不要只复制 `app.db`（WAL 模式下可能丢失最新数据），也不要手工删除 WAL/SHM 文件。恢复时停止应用后用备份整体替换整个数据目录。备份可能含目标站登录会话等敏感信息，不得放入 Git 或公开位置；完整步骤与发布/回滚流程见 [部署发布与回滚手册](docs/DEPLOYMENT_ROLLBACK.md)。
- `data\`、`.env`、会话文件、日志、`dist\` 均被 Git 忽略，不要提交，也不要放进交付目录。

## 环境变量（模板见 `.env.example`）

- `CMM_HOST`（默认 `127.0.0.1`）、`CMM_PORT`（默认 `8765`）、`CMM_NO_BROWSER=1` 不自动开浏览器。
- `CMM_DATA_DIR` 数据目录；打包版默认 `%LOCALAPPDATA%\ChanmamaLiveManager`，开发版默认项目 `data\`。
- `CMM_TARGET_URL` 目标页地址；`CMM_TARGET_ORIGIN` 目标站源。
- `CMM_CHROME_PATH` 系统 Chrome/Edge 路径；留空自动探测。
- `CMM_TARGET_PHONE` / `CMM_TARGET_PASSWORD` 可选自动登录凭据，只能写在本机 `.env` 或临时环境变量，禁止提交；不填则通过可见登录窗口人工登录。
- `CMM_TARGET_LOGIN_TIMEOUT` 登录窗口等待秒数（默认 240）。
- `CMM_TOP_N`（固定最多 10）、`CMM_MIN_DELAY_SECONDS`（默认 5）、`CMM_MAX_DELAY_SECONDS`（默认 12）、`CMM_SCHEDULER_MIN_INTERVAL_MINUTES`（最低 15）、`CMM_SESSION_DAYS`（本机会话天数）。
- 真实抓取本地保护（0 表示关闭对应限制）：`CMM_RISK_COOLDOWN_MINUTES`（风控后全局冷却，默认 120 分钟）、`CMM_REAL_CRAWL_MIN_INTERVAL_MINUTES`（两次真实抓取最小间隔，默认 60 分钟）、`CMM_REAL_CRAWL_DAILY_LIMIT`（每日真实抓取上限，默认 2 次，按本地自然日）。
- 仅开发/测试：`CMM_STATIC_DIR`、`CMM_DISABLE_SCHEDULER=1`、`CMM_MOCK_CRAWL=1`（本地 Mock，不启动浏览器、不访问目标站）、`CMM_MOCK_MEDIA_DIR`（Mock 素材目录，需含 `mock_video.mp4` 与 `mock_cover.png`）。

## 打包与自检

```powershell
# 在项目根目录；前端无改动时可 -SkipFrontend 复用 frontend/dist
powershell -ExecutionPolicy Bypass -File scripts\build_desktop.ps1 -SkipFrontend
```

- 产物：`dist\ChanmamaLiveManager\ChanmamaLiveManager.exe`（onedir，需整个目录一起分发，不能只拷 exe）。
- 自检：`ChanmamaLiveManager.exe --version`、`ChanmamaLiveManager.exe --self-check`（检查前端资源、Playwright 驱动、系统 Chrome，不访问目标站）。
- `desktop.spec` 定义入口与资源；依赖检查可用 `scripts\build_desktop.ps1 -CheckOnly`。

## 风控与数据红线

- 全系统单并发抓取；页面切换、筛选、卡片切换使用随机等待（最低间隔 5 秒），可随时取消。
- 遇到 403/429、验证码/滑块/安全验证、访问频繁、账号风险、登录失效、权限不足、页面改版，以及平台 `/v1/live/search` 返回 `code=180027` 或“批量/自动化读取产品数据”提示时，立即按 `RISK_CONTROL` 停止并给出中文提示，**不自动重试**。
- 风控停止后同条件下已启用的定时任务自动暂停（`enabled=false`），需人工确认账号状态后在「定时任务」页面手动重新启用；手动重试风控任务必须经过页面确认。
- 真实抓取本地闸门（全局）：最近一次风控停止后冷却 120 分钟内拒绝任何真实抓取；两次真实抓取至少间隔 60 分钟；每日最多 2 次。被拒时直接给出中文提示和剩余时间，不发出任何平台请求；本地 Mock 模式不受限。冷却结束后仍须人工确认账号状态再发起。
- 视频按 `platform + platform_video_id` 主判重，文件按 SHA-256 二次判重；同条件由规范化筛选 JSON 的 SHA-256 指纹保证，已有历史的条件下不得直接改筛选字段。
- 软删除作品再次抓取绝不自动恢复；彻底删除仅限回收站并检查共享文件引用；删除文件前确认路径在数据目录内。
- 真实账号密码、Cookie、Token 不得进入源码、日志、截图、测试数据、README 或构建产物；日志会脱敏。

## 故障排查

- 页面打不开：确认 `http://127.0.0.1:8765/api/health` 返回 `ok=true`；端口被占用时改 `CMM_PORT`。
- 找不到浏览器/启动失败：先跑 `--self-check`，按提示安装 Chrome/Edge 或设置 `CMM_CHROME_PATH`。
- 目标站登录失效：到「系统设置」重新打开登录窗口人工登录；应用状态 `logged_in` 不等于平台允许继续查询。
- 任务显示 `RISK_CONTROL`：这是平台风控主动停止，不要连续重试；按要求等待并人工确认账号状态后再手动发起。
- 任务显示 `PAGE_STRUCTURE_CHANGED`：目标页可能改版，先刷新结构感知并检查页面；`UNSUPPORTED_FILTER` 表示条件含待适配筛选项。
- 更多开发细节见 `docs/DEVELOPMENT_SETUP.md`，任务与证据见 `TASK_CHECKLIST.md` 和 `docs/VERIFICATION_LOG.md`。

## 交接与运维文档

- [交接总览与任务清单](docs/HANDOVER.md)（先读）
- [部署发布与回滚手册](docs/DEPLOYMENT_ROLLBACK.md) ｜ [运维手册](docs/OPERATIONS.md) ｜ [后台与业务使用手册](docs/USER_MANUAL.md)
- [技术架构与代码导读](docs/ARCHITECTURE.md) ｜ [已知问题与改造待办](docs/KNOWN_ISSUES.md)
