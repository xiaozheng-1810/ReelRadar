# 技术架构与代码导读

> 适用对象：接手开发、代码审查人 ｜ 最后核对：2026-12-31 ｜ 基线：`main` `c9eb8dc`
> 本文帮助快速定位代码、理解数据流与不变量。开发前仍需完整阅读 [DEVELOPMENT_CONSTITUTION.md](../DEVELOPMENT_CONSTITUTION.md)、[AGENTS.md](../AGENTS.md)、[TASK_CHECKLIST.md](../TASK_CHECKLIST.md) 与匹配的项目技能。

## 1. 技术栈与运行形态

- 后端：Python 3.11+，FastAPI、SQLAlchemy 2、SQLite（WAL）、Pydantic 2、Uvicorn；抓取使用 Playwright（Chromium 引擎 + 系统 Chrome/Edge 可执行文件）。
- 前端：Vue 3、Vite 6、Vue Router 4、lucide-vue-next 图标；无外部 CDN，离线可用。
- 调度：进程内后台线程（每约 8 秒 tick）+ SQLite 任务状态；不引入 Redis/Celery。抓取执行器为单 worker 线程池。
- 打包：PyInstaller onedir；入口 `backend/run_server.py`；产物 `dist/ChanmamaLiveManager/`；前端构建产物复制进包内 `frontend_dist`。
- 运行方式：本地 `127.0.0.1:8765`，同一个后端进程同时提供 `/api` 与静态前端（SPA fallback）。

## 2. 目录地图与职责

```text
AGENTS.md / DEVELOPMENT_CONSTITUTION.md   开发入口与最高项目约束
TASK_CHECKLIST.md                         任务编号、验收条件、状态（唯一任务状态来源）
README.md                                 启动/使用/备份/打包最小说明
docs/
  HANDOVER.md                             交接总览与任务清单（先读）
  DEPLOYMENT_ROLLBACK.md                  部署发布与回滚手册
  OPERATIONS.md                           运维手册
  USER_MANUAL.md                          后台与业务使用手册
  ARCHITECTURE.md                         本文（技术架构与代码导读）
  KNOWN_ISSUES.md                         已知问题与改造待办（持续维护）
  CURRENT_STATUS.md / HANDOFF.md          带日期的状态与历史批次交接（以 Git 为准）
  DEVELOPMENT_SETUP.md / GIT_WORKFLOW.md  环境安装与 Git 规范
  VERIFICATION_LOG.md                     验证记录（命令/退出码/证据）
  M6_EXECUTION_PLAN.md / TASK_BOARD_RULES.md  历史计划与看板规则
backend/
  run_server.py                           打包/开发入口、--version、--self-check、自动打开浏览器
  app/main.py                             FastAPI 应用、CORS、路由挂载、健康检查、SPA fallback、lifespan 启动
  app/config.py                           环境变量与路径、冻结模式数据目录、路径安全校验
  app/database.py                         SQLAlchemy 引擎、SQLite PRAGMA、init_db
  app/models.py                           全部 ORM 模型（表结构）
  app/schemas.py                          Pydantic 入参约束
  app/security.py                         密码哈希（PBKDF2）、会话令牌创建/校验/撤销
  app/deps.py                             Bearer/Cookie/query token 解析、当前用户依赖
  app/api_auth.py                         /api/auth 注册/登录/me/退出
  app/api_core.py                         /api/dashboard、/schema、/target、/settings、/audit-logs
  app/api_manage.py                       /api/conditions、/jobs、/ranking、/videos、/media、/schedules
  app/services/
    crawler.py                            TargetCrawler：浏览器真实交互、风控识别、媒体捕获、Mock 抓取
    filters.py                            默认筛选结构、规范化、指纹、结构感知合并
    library.py                            入库、文件归档/判重、快照差异、彻底删除、序列化视图
    jobs.py                               CrawlManager：单并发任务执行、取消、错误分类、启动恢复、风控暂停定时
    scheduler.py                          SchedulerService：到期扫描、入队、抓取闸门检查
    crawl_gate.py                         真实抓取闸门：风控冷却/最小间隔/每日上限
    target_login.py                       交互式目标站登录、会话验证与保存/清除
    runtime.py                            运行时选项、目标站状态、审计 helper
    serializers.py                        条件/任务/定时/用户/详情序列化
  tests/                                  pytest 用例（当前 104 passed, 1 warning）
frontend/
  package.json / package-lock.json / vite.config.js / index.html
  src/main.js / App.vue / router.js / api.js / auth.js / format.js / toast.js / styles.css
  src/components/                        AppLayout、Drawer、ConfirmDialog、VideoCard、分页、状态、Toast 等
  src/views/                             Dashboard/Conditions/Ranking/Jobs/Library/Schedules/Settings/Login/NotFound
  public/                                app-icon 系列、brand-logo.png
scripts/                                 setup_dev / start_backend / start_frontend / run_checks / build_desktop
skills/cmm-*/                           项目领域技能（开发前按领域读取）
desktop.spec                            PyInstaller 配置
.env.example                            环境变量模板（无真实凭据）
```

`data/`、`.env`、`work/`、`dist/`、`build/`、`frontend/dist/`、会话与媒体文件均被 `.gitignore` 忽略，不应进入提交或交付包（交付包本身是构建产物）。

## 3. 启动流程与配置

`backend/run_server.py`：解析 `--version`、`--self-check`；Mock 模式会强制关闭调度并打印提示；随后 `uvicorn.run("app.main:app", host, port)`，并在约 1.8 秒后打开浏览器（`CMM_NO_BROWSER` 可关闭）。

`app/main.py` lifespan：`init_db()` → 种子筛选结构（表为空时写入默认结构）→ `crawl_manager.recover_stuck_jobs()`（把上次中断的 queued/running 任务标为失败 `APP_RESTARTED`）→ 非 Mock 且未禁用时启动调度线程。

`app/config.py` 要点：
- 数据目录（未配置 `CMM_DATA_DIR` 时）：冻结（打包）模式为 `%LOCALAPPDATA%\ChanmamaLiveManager`；开发模式为项目 `data/`。冻结模式**不读取**项目 `.env`。
- 所有可写运行时路径（数据库、媒体、incoming、目标站会话）通过 `validate_data_paths()` 强制位于数据目录内。
- 配置值在模块导入时加载为常量 `settings`；改环境变量/`.env` 需要重启进程。页面“系统设置”里的运行参数存数据库 `app_settings`，优先级与初始默认值相互独立。
- 最小延迟在配置与运行时都被强制不低于 5 秒；定时最小周期不低于 15 分钟；`top_n` 1–10。

## 4. 数据模型（`app/models.py`）

| 表/模型 | 关键字段与作用 |
|---|---|
| `User` | 本地应用账号（username 唯一、password_hash、display_name） |
| `SessionToken` | 本地会话令牌哈希（token_hash）、过期时间，支持撤销；前端 Bearer + HttpOnly Cookie |
| `Condition` | 名称、筛选 JSON、`fingerprint`、软删除 `deleted_at`；活动条件指纹唯一（部分索引 `uq_condition_active_fingerprint`） |
| `CrawlJob` | 条件、触发方式（manual/schedule/mock）、状态、进度/阶段、错误码/信息、`risk_detected`、`cancel_requested`、时间等 |
| `CrawlLog` | 任务日志（级别、message、脱敏 details、时间） |
| `CrawlSnapshot` | 每次成功抓取一条（job 唯一）、条件、抓取时间、结果总数、状态、filters_snapshot、summary 统计 |
| `Video` | 平台视频主键 `platform + platform_video_id` 唯一；指标、作者、来源、软删除 `deleted_at/deleted_by_id/delete_reason`、首次/最近发现 |
| `VideoFile` | 作品文件（kind=video/cover）、本地相对路径、mime、大小、SHA-256、状态、是否当前、`duplicate_of_video_id`、错误信息 |
| `RankingItem` | 快照排名项：rank（移出为 null）、previous_rank、change_type、suppressed、metrics |
| `MetricHistory` | 指标历史追加（video、snapshot、metrics、时间） |
| `ScheduledTask` | 定时任务：条件、enabled、周期（分钟）、next_run_at、last_run_at、last_job_id |
| `AuditLog` | 审计操作：用户、action、实体、detail、时间 |
| `ErrorLog` | 错误记录（code、message、脱敏 details） |
| `FilterSchema` | 结构感知版本（source_url、version、schema、detected_at） |
| `AppSetting` | 运行时选项与目标站会话状态等键值 JSON |

时间：`utils.utcnow()` 存 naive UTC；`iso_utc()` 输出 `Z`；前端 `format.js` 转本地时区。

**数据库迁移现状**：`database.py::init_db()` 只有 `Base.metadata.create_all()` 加一个幂等部分唯一索引创建，没有 Alembic/版本化迁移；`create_all()` 不会给已有表补列。开发时若新增字段，必须考虑已有 `app.db` 的升级/迁移与备份（见待办）。

## 5. API 地图

所有业务路由除健康检查与认证入口外均依赖 `get_current_user`（Bearer、Cookie `cmm_session` 或 query `token` 之一）；未登录返回 401。

| 模块 | 方法与路径 | 说明 |
|---|---|---|
| 健康 | `GET /api/health` | 返回 ok、version、data_dir、frontend_built、mock_crawl |
| 认证 `api_auth.py` | `POST /api/auth/register`、`POST /api/auth/login`、`GET /api/auth/me`、`POST /api/auth/logout` | 注册即登录；登录写 Cookie 并返回 token；退出撤销令牌 |
| 核心 `api_core.py` | `GET /api/dashboard` | 统计、目标站状态、运行选项、近期任务/条件、最新快照 |
| | `GET /api/schema`、`POST /api/schema/probe` | 当前筛选结构与实时结构探测（会访问目标站） |
| | `GET /api/target/status`、`POST /api/target/login`、`DELETE /api/target/session` | 目标站会话状态、启动登录、清除会话 |
| | `GET /api/settings`、`PUT /api/settings` | 运行时设置、真实抓取闸门状态、目标站状态与风控策略文案 |
| | `GET /api/audit-logs?limit=` | 最近审计记录（1–300） |
| 条件/任务 `api_manage.py` | `GET/POST /api/conditions`、`GET/PUT/DELETE /api/conditions/{id}` | 条件 CRUD；历史条件不可改筛选；删除为软删除并禁用定时 |
| | `POST /api/conditions/{id}/crawl` | 入队立即抓取（检查活动任务与闸门） |
| | `GET /api/jobs`、`GET /api/jobs/{id}`、`POST /api/jobs/{id}/cancel`、`POST /api/jobs/{id}/retry?confirm_risk=` | 任务列表/详情/取消/重试 |
| | `GET /api/ranking?condition_id=` | 该条件最新成功快照 + 历史快照摘要（最多 14 条） |
| | `GET /api/videos`、`GET /api/videos/export`、`GET /api/videos/{id}`、`DELETE /api/videos/{id}` | 作品列表/导出 CSV/JSON/详情/软删除 |
| | `POST /api/videos/bulk-delete`、`POST /api/videos/restore`、`POST /api/videos/purge` | 批量软删除、恢复、彻底删除（仅回收站） |
| | `GET /api/media/{video_id}/{kind}` | 本地视频/封面（登录授权，支持 Range/下载） |
| | `GET/POST /api/schedules`、`PUT/DELETE /api/schedules/{id}`、`POST /api/schedules/{id}/run` | 定时任务 CRUD、启用暂停、立即执行 |
| 前端静态 | `GET /`、`GET /{full_path}` | SPA fallback；未知 `/api/*` 返回 404，不吞接口；`/api/docs` 为自动接口文档 |

序列化：`services/serializers.py` 负责条件/任务/定时/用户与详情；`services/library.py` 的 `video_to_dict()`、`snapshot_to_dict()` 负责作品与快照；前端只依赖这些稳定结构。

## 6. 关键服务与数据流

### 6.1 筛选与条件

`services/filters.py`：`default_schema()` 内置默认结构（含已适配/待适配标记和原因）；`schema_with_probe()` 合并实时探测结果并更新版本；`normalize_filters()` 规范化（去空白、数组排序、popover 按标签排序等），未知键与 `extra_filters` 被保留并标记以便之后拒绝；`condition_fingerprint()` 对规范化 JSON 做 SHA-256。**存在成功快照的条件下不允许修改筛选字段**，在 `api_manage.py::update_condition()` 中按 `CrawlSnapshot` 数量判断并强制。

### 6.2 抓取任务生命周期

`api_manage.py` 的立即抓取/重试或 `scheduler.py` 创建 `CrawlJob` → `crawl_manager.submit(job_id)` → 单 worker 线程执行 `jobs.py::_run_job()`：
1. 条件有效性检查 → `check_real_crawl_gate()` 真实抓取闸门 → 标记 running 并更新进度/日志；
2. `get_runtime_options()` 读取运行时选项，构造 `TargetCrawler`，调用 `crawler.crawl(filters, cancel_event, progress_callback)`；
3. 抓取结果经 `library.persist_crawl_result()` 写视频/文件/指标/快照；
4. 更新任务状态成功并记录日志；异常按 `CrawlCancelled`、`TargetLoginRequired`、`RiskControl`、`CrawlError`、其他异常分别处理并写 `ErrorLog`。

异常处理要点（`jobs.py`）：
- `RiskControl`：任务失败、`risk_detected=true`、不自动重试；调用 `_pause_risk_schedules()` 暂停**同一条件**下所有 `enabled=true` 的定时任务（置 `enabled=false`、`next_run_at=null`），其他条件不受影响。
- `TargetLoginRequired`：标记目标站会话状态为 `login_required`。
- 取消：排队中直接取消；运行中由 `cancel_event` 让等待/循环尽快停止，最终标 `cancelled` 或用户取消码；任务开始前与结束后也检查。
- 启动恢复：`recover_stuck_jobs()` 把遗留的活动任务标失败 `APP_RESTARTED`。
- 日志脱敏：`utils.redact()` 按键名替换 password/token/cookie/authorization 等值。

### 6.3 真实抓取闸门 `crawl_gate.py`

`evaluate_crawl_gate()` 只读判断（Mock 直接允许，不限制），顺序：① 最近风控任务结束后冷却（默认 120 分钟）→ `RISK_COOLDOWN`；② 排除 Mock 和仅被闸门拒绝的任务后，最近一次真正发起过的真实任务是否在最小间隔内（默认 60 分钟）→ `MIN_INTERVAL`；③ 按本地自然日换算 UTC 范围统计真正发起过的任务数（默认上限 2）→ `DAILY_LIMIT`。未通过时抛出带中文提示、剩余时间和限制的拒绝；手动抓取/重试/定时立即执行接口返回 HTTP 429；定时调度到期未通过会推迟 `next_run_at`（15–120 分钟）不入队；执行前再检查一次（如被拒则任务失败并记录，不启动浏览器）。被拒任务不计入当日次数。

### 6.4 抓取器 `services/crawler.py`

- `TargetCrawler` 负责：启动 Playwright（`chrome_executable()` 探测配置/常见路径，headless）；新上下文加载 `target_state_path`；打开目标页；应用筛选（`apply_filters()`：关键词/排序/品类/时间/热门/账号类型/更多筛选；遇到 `extra_filters` 或待适配 popover 抛 `UnsupportedFilter`，找不到控件抛 `PageStructureChanged` 或 `UnsupportedFilter`）；读取卡片（`EXTRACT_CARDS_JS`）；逐条点击捕获 aweme_id/MP4 请求并下载媒体（`_capture_one_media` / `_download_media`）；保存会话状态；清理 incoming。
- 风控与登录识别：`_on_response` 记录 `/v1/live/search` 响应数量与信号（403/429、验证码/繁琐提示、登录失效、180027 或自动化读取提示等）；`_raise_if_login_or_risk()` 在关键等待点抛出 `RiskControl` / `TargetLoginRequired`；页面文本关键字检查在 `_raise_if_login_or_risk()` 中。遇到风控立即停止，不重试、不绕过。
- 媒体：通过浏览器真实点击产生的请求捕获 MP4 URL 与必要请求头；无 aweme_id 时从 URL/请求体提取，仍无则用标题+作者的 SHA-256 前缀生成 `unknown_` 临时 ID 并告警；封面从卡片 DOM 读取后下载。
- Mock：`CMM_MOCK_CRAWL=1` 时 `_crawl_mock()` 直接读取本地 `mock_video.mp4`/`mock_cover.png`，生成最多 3 条 `mock-local-*` 作品并走同一入库流程，不启动浏览器、不访问网络。Mock 每次生成新的随机 ID，**不能证明真实 ID 判重或软删除后真实抓取不恢复**，这些由 `test_library.py` 单元测试覆盖。

### 6.5 入库、判重、快照与删除 `library.py`

- `upsert_video_from_item()`：按 `platform='douyin' + platform_video_id` 找或建 `Video`，更新元数据与 `last_seen_at`；保留 `deleted_at/deleted_by_id/delete_reason`（**软删除不会被抓取恢复**）；写入 `MetricHistory` 追加记录；归档封面/视频文件。
- `archive_file()`：失败/无临时文件时若已有当前文件则保留，否则写失败记录；有文件时算 SHA-256，若同类型已存在其他作品的已下载文件且文件存在则复用该路径并记录 `duplicate_of_video_id`（不重复占用空间）；否则移动到 `media/<video_id>/<kind>_<sha12><ext>`（内容不一致时追加时间戳避免覆盖）。旧当前文件标记 `is_current=false`，新记录 `is_current=true`。
- `persist_crawl_result()`：取该条件最近一次成功快照；以 `items[:10]` 建新快照与 `RankingItem`（rank、previous_rank、new/retained、升降计数、suppressed）；上次存在但本次不在的项以 `rank=null, change_type=dropped` 保留并把已删除项计入删除抑制；统计视频/封面成功失败数，写 `summary`、任务 `total_items` / `downloaded_items`；在同一数据库事务中提交（由上层任务提交）。
- `purge_video()`：只允许 `deleted_at` 非空的视频；删除记录后检查剩余 `VideoFile.local_path` 引用，仅无引用才删除文件；并在目录无剩余引用时删除该视频目录；所有路径经 `resolve_local_path()` 校验在数据目录内。
- 序列化视图：`video_to_dict()` 给出文件状态/URL（仅 downloaded 时）/哈希/错误/重复来源；`snapshot_to_dict()` 给出 ranked 与 dropped 分组及变化信息。

### 6.6 调度 `scheduler.py`

`tick()` 每约 8 秒检查 `enabled=true` 且 `next_run_at` 到期（或 `None`）的任务；`enqueue_task()` 检查条件有效、同条件是否已有活动任务（有则下次检查推迟 5 分钟）、闸门（不允许则推迟 15–120 分钟）、创建 `CrawlJob(trigger='schedule')`、设置 `last_run_at/last_job_id/next_run_at = now + interval` 并提交执行器。`GET /api/schedules/{id}/run` 立即执行入口目前**不检查该定时任务是否启用**，见待办。

### 6.7 认证与安全

- 密码：PBKDF2-HMAC-SHA256（310,000 次迭代，随机盐）；登录失败统一提示。
- 会话：随机令牌原文只返回给客户端（Cookie + JSON token），数据库只存 SHA-256；过期删除；退出撤销。前端用 localStorage 存 token 并在请求头带 `Authorization: Bearer`；媒体 URL 通过 `authUrl()` 拼 `?token=`（注意当前设计会把本地会话令牌放入浏览器请求 URL/历史，是本地工具权衡，见待办）。
- 路径：运行时路径强制位于数据目录；媒体访问按数据库相对路径并 `resolve_local_path()` 检查是否逃逸；SPA fallback 拒绝未知 `/api/*`；删除文件前校验数据目录与引用。
- 日志：任务/错误日志通过 `redact()` 过滤敏感键；真实凭据只在环境变量或人工登录窗口出现；目标站会话只保存在 `target_session/state.json`。

## 7. 前端结构导读

- `src/api.js`：统一 `fetch` 封装（默认 25s 超时、自动带 token、401 清理并派发 unauthorized 事件、中文错误解析、`authUrl` / `downloadFile`）；`src/auth.js`：登录态与 `ensureAuth()`；`src/router.js`：页面路由与登录守卫（`/login` 公开，其余需认证）。
- 页面：`DashboardView`（统计/目标站/榜单摘要/最近任务/条件）、`ConditionsView`（条件列表、编辑抽屉、结构感知刷新、立即抓取、删除确认）、`RankingView`（条件选择、快照摘要、排名卡片、移出区、详情）、`JobsView`（状态筛选、进度时间线、日志、取消/重试确认）、`LibraryView`（列表/卡片、筛选排序分页、详情、批量操作、导出；同时用于回收站，通过 `mode` 区分）、`SchedulesView`（定时任务表格与抽屉、开关/立即执行/删除）、`SettingsView`（目标站登录、限速设置、环境、闸门提示、审计）、`LoginView`（登录/注册切换）。
- 组件：`AppLayout`（侧栏）、`ConfirmDialog`（危险操作确认，支持输入确认词）、`Drawer`、`EmptyState`、`LoadingState`、`Pagination`、`StatusPill`（状态映射）、`ToastHub`、`VideoCard`。
- 构建：`frontend/vite.config.js` 仅代理 `/api` 到 `http://127.0.0.1:8765`；构建脚本 `npm run build` 输出 `frontend/dist`；打包时复制到 `frontend_dist`。

## 8. 打包与入口

- `desktop.spec`：入口 `backend/run_server.py`；`pathex=backend`；`datas` 把 `frontend/dist` 放入 `frontend_dist`；隐藏导入 Playwright/uvicorn/greenlet；不收集测试；EXE 图标 `frontend/public/app-icon.ico`；onedir COLLECT 名称 `ChanmamaLiveManager`；console=True。
- `scripts/build_desktop.ps1`：检查 venv/入口/spec/前端 dist；`-CheckOnly` 仅验证 PyInstaller+Playwright 可用；否则可选前端构建后执行 `python -m PyInstaller --noconfirm --clean desktop.spec`。
- `run_server.py --self-check` 输出 JSON：版本、frozen、data_dir、static_dir、frontend_built、chrome_path、playwright_driver_ok、chrome_launch_ok；不访问目标站。

## 9. 业务不变量对应的代码与测试

| 不变量 | 主要代码 | 相关测试（`backend/tests/`） |
|---|---|---|
| 条件规范化/指纹/去重/历史不可改筛选 | `services/filters.py`、`api_manage.py` | `test_conditions.py`、`test_api_smoke.py`、`test_foundation.py` |
| 视频主判重、文件 SHA-256 复用、软删除不自动恢复 | `services/library.py` | `test_library.py`、`test_crawler.py`、`test_mock_crawl_integration.py` |
| 快照差异与移出保留 | `services/library.py`、`api_manage.py` | `test_library.py`、`test_api_smoke.py`、`test_videos_api.py` |
| 单并发/随机等待/取消 | `services/jobs.py`、`services/crawler.py` | `test_jobs.py`、`test_jobs_api.py`、`test_crawler.py` |
| 风控/登录失效/页面改版即停不重试 | `services/crawler.py`、`services/jobs.py`、`services/target_login.py` | `test_crawler.py`、`test_target_login.py`、`test_jobs.py` |
| 风控后暂停同条件定时 | `services/jobs.py` | `test_jobs.py::test_risk_control_pauses_enabled_schedules_for_same_condition` |
| 真实抓取闸门（冷却/间隔/每日上限） | `services/crawl_gate.py`、`api_manage.py`、`services/scheduler.py` | `test_crawl_gate.py`、`test_crawl_gate_api.py` |
| 待适配筛选拒绝、不静默忽略 | `services/filters.py`、`services/crawler.py` | `test_filter_execution.py`、`test_crawler.py`、`test_preflight.py` |
| 彻底删除仅限回收站、共享文件保护 | `api_manage.py`、`services/library.py` | `test_library.py`、`test_videos_api.py` |
| 认证与权限边界（未登录 401） | `security.py`、`deps.py`、`api_auth.py` | `test_auth.py`、`test_api_smoke.py` |
| 打包入口/数据目录 | `config.py`、`run_server.py`、`desktop.spec` | `test_desktop_entry.py`、`test_foundation.py` |

## 10. 测试与验证入口

- 全量后端测试：`.venv\Scripts\python.exe -m pytest backend\tests -q`（2026-12-31 重跑：**104 passed, 1 warning**，退出码 0；测试使用临时数据，不写正式 `data/`）。
- 前端构建：`cd frontend; npm.cmd ci; npm.cmd run build`（当前环境 `npm` 脚本执行策略受限，使用 `npm.cmd`）。
- 快速检查：`powershell -ExecutionPolicy Bypass -File scripts\run_checks.ps1`。
- 项目领域技能与红线：`skills/cmm-*/SKILL.md`；尤其抓取/认证/删除/打包改动前读对应技能；真实目标站验收另需用户明确授权。
- 历史证据在 [VERIFICATION_LOG.md](VERIFICATION_LOG.md) 与 [CURRENT_STATUS.md](CURRENT_STATUS.md)；它们是带日期的记录，当前状态以代码、Git 与实际验证为准。

## 11. 接手后从哪里看起

1. 先读 [交接总览与任务清单](HANDOVER.md) → 本文第 2–6 节。
2. 想改业务规则：对照第 9 节的不变量与测试，先读开发宪法与对应技能。
3. 想改数据模型：先看第 4 节“迁移现状”与待办，务必先备份，设计幂等迁移与兼容方案。
4. 想改抓取/风控：读 `crawler.py`、`jobs.py`、`target_login.py` 与 `skills/cmm-crawler-maintenance`；不降低红线。
5. 想改前端：读 `router.js`、`api.js` 与对应 View；保持中文业务语言与四种状态覆盖。
6. 想发版：按 [部署发布与回滚手册](DEPLOYMENT_ROLLBACK.md) 与 `skills/cmm-test-release` 执行。
