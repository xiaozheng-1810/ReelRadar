# 验证记录

本文件记录实际执行过的验证命令和结果。只有在此有证据的任务，才能在 `TASK_CHECKLIST.md` 勾选完成。

### 2026-12-24 · M0-04 现有后端骨架复核
- 改动：逐文件检查后端骨架，修正 SQLAlchemy `Video.files` 双外键关系歧义、彻底删除必须来自回收站、删除后目录 ID 读取、MP4 文件头校验四处问题。
- 验证命令：`.venv\Scripts\python.exe -m compileall -q backend`；`.venv\Scripts\python.exe -m pytest backend\tests -q`
- 结果：编译通过；预检测试 5 项通过（1 条 Starlette TestClient 依赖弃用警告，不影响当前功能）。
- 备注：骨架仍处于 M0 基础状态，完整数据/抓取/调度测试分别在 M1-M4 补齐。

### 2026-12-24 · M0-05 项目版本管理
- 改动：创建 `.gitignore`，初始化 Git 仓库并提交治理文档与后端骨架。
- 验证命令：`git status --short --branch`、`git log -1 --oneline`
- 结果：通过，提交 `d4488c7 chore: initialize project governance and backend skeleton`。
- 备注：`.env`、`.venv`、`data/`、媒体、会话、构建、日志和本地技能入口均被忽略。

### 2026-12-24 · M0-06 环境模板与启动脚本
- 改动：新增 `.env.example`、`scripts/setup_dev.ps1`、`scripts/start_backend.ps1`、`scripts/start_frontend.ps1`、`scripts/run_checks.ps1`、`README.md`、`docs/DEVELOPMENT_SETUP.md`。
- 验证命令：`powershell -ExecutionPolicy Bypass -File scripts\setup_dev.ps1 -SkipFrontend`；启动 `backend/run_server.py` 后请求 `/api/health`、`/`、`/api/not-exist`；`scripts\run_checks.ps1`。
- 结果：安装脚本退出码 0，创建 `.venv` 和空 `.env`；健康检查返回 200，未构建前端根路径返回预期 503，未知 API 返回 404；后端测试 5 项通过。
- 备注：脚本已保存为 UTF-8 BOM，兼容 Windows PowerShell 5.1 和 PowerShell 7；前端依赖安装将在 M5-01 创建 `frontend/package.json` 后自动启用。

### 2026-12-24 · M0-07 测试数据隔离
- 改动：新增 `backend/tests/conftest.py`、`test_preflight.py` 和 `backend/pytest.ini`；测试会话在导入应用前创建临时数据目录，关闭调度线程，逐测试重建临时数据库。
- 验证命令：连续运行 `scripts\run_checks.ps1`，比较正式 `data/app.db` 修改前后时间戳。
- 结果：5 项预检测试通过；`data_db_unchanged=True`；测试未写入正式 `data/`。
- 备注：测试临时目录在会话结束时清理；真实目标站抓取测试不得放入默认 pytest 自动执行。

### 2026-12-24 · M0-08 任务看板规则
- 改动：新增 `docs/TASK_BOARD_RULES.md`，规定任务状态、验证记录格式、阻塞记录和勾选前检查；建立本验证日志。
- 验证命令：人工核对 `TASK_CHECKLIST.md`、`docs/TASK_BOARD_RULES.md`、`docs/VERIFICATION_LOG.md` 的流程一致性。
- 结果：规则一致；M0-09/M0-10 与本次 M0-04～M0-08 均按“实现 + 证据后勾选”执行。
- 备注：后续每个任务在验证日志追加记录后再更新任务清单。

### 2026-12-24 · M1-01～M1-24 后端基础、认证、条件管理与结构接口
- 改动：完善配置中心与数据路径校验；增强 SQLite 初始化与有效条件指纹唯一索引；修复筛选规范化幂等、设置接口 `top_n` 契约、目标站凭据配置状态；补充认证审计与软删除/恢复/回收站审计回归；新增认证、条件与基础接口测试。
- 验证命令：
  - `.venv\Scripts\python.exe -m compileall -q backend`
  - `.venv\Scripts\python.exe -m pytest backend\tests\test_auth.py backend\tests\test_conditions.py -q`
  - `.venv\Scripts\python.exe -m pytest backend\tests -q`
  - `powershell -ExecutionPolicy Bypass -File scripts\start_backend.ps1` 后请求 `/api/health` 与 `/api/openapi.json`
- 结果：编译退出码 0；M1 退出条件测试 **16 passed**；完整后端测试 **27 passed**（仅 1 条 Starlette TestClient 弃用警告）；服务启动成功，健康检查 200，OpenAPI 暴露 31 个路径；凭据扫描 0 命中。
- 备注：M1 所有 24 项已勾选；真实目标站登录/结构探测将在 M2 使用受控浏览器验收，本阶段使用 Mock 探测结果验证接口与落库契约。

### 2026-12-24 · M2-01～M2-42 浏览器登录与抓取器
- 改动：修复 Python Playwright 媒体请求头中的 HTTP/2 伪头与重复 Range 头；媒体下载改为 2 MiB 分段 Range 并校验 MP4 文件头；增加风控响应全局停止信号、媒体 ID 回退、下载失败降级、单 Worker 属性、登录器可选 headless 验证模式；结构感知合并时保留默认选项并追加实时选项；新增登录、爬虫、筛选编排、结构探测测试。
- 验证命令：
  - `.venv\Scripts\python.exe -m pytest backend\tests\test_target_login.py -q`
  - `.venv\Scripts\python.exe -m pytest backend\tests\test_crawler.py -q`
  - `.venv\Scripts\python.exe -m pytest backend\tests\test_filter_execution.py -q`
  - `.venv\Scripts\python.exe -m pytest backend\tests\test_schema_probe.py -q`
  - `.venv\Scripts\python.exe -m pytest backend\tests -q`
- 结果：登录器测试 2 项通过；爬虫单元/本地 DOM 测试 14 项通过；筛选编排 4 项通过；结构探测 1 项通过；完整后端测试 **48 passed**（1 条 Starlette TestClient 弃用警告）。
- 真实验收：环境变量登录返回 `logged_in`；真实 2 条受控抓取 2/2 视频、2/2 封面成功；真实前 10 条受控抓取 10/10 抖音 ID、10/10 MP4、10/10 封面成功，耗时 224.4 秒，列表响应 2 次，视频合计 321,111,731 字节，封面合计 257,188 字节，未触发风控。真实结构感知返回 5 种搜索方式、4 个热门筛选、29 个品类、4 个素材形式、3 种账号类型、7 个时间范围、7 个排序项、16 个弹层筛选项，其中 11 个已支持、5 个待适配。
- 备注：真实媒体仅在临时目录验证后清理；会话文件位于被 Git 忽略的 `data/target_session/`；凭据未写入源码、测试或日志；风控和登录失效不会自动重试。

### 2026-12-24 · M3-01～M3-24 本地作品库、判重与快照差异
- 改动：修复文件归档时未定义视频目录变量、同一会话文件关系集合滞后、彻底删除共享媒体目录误删风险；快照服务直接保存条件快照并补充删除抑制统计；作品库与导出共用同一筛选条件，导出支持关键字、删除状态、条件和排序；媒体接口验证 Range 播放。
- 验证命令：
  - `.venv\Scripts\python.exe -m pytest backend\tests\test_library.py -q`
  - `.venv\Scripts\python.exe -m pytest backend\tests\test_videos_api.py -q`
  - `.venv\Scripts\python.exe -m pytest backend\tests -q`
- 结果：作品库/快照服务测试 **6 passed**；作品库 API/导出/媒体测试 **6 passed**；完整后端测试 **60 passed**（1 条 Starlette TestClient 弃用警告）。两次 Mock 抓取正确产生新增、保留、上升、下降、移出；同一视频 ID 不重复建库；软删除后再次抓取仍保持回收站；哈希相同文件复用路径；共享文件只有在最后一个引用删除后才清理；CSV/JSON 导出遵循当前筛选；媒体 Range 请求返回 206。
- 备注：M3 全部 24 项已勾选；本阶段不访问真实目标站，仅使用本地临时数据和 Mock 抓取结果。

### 2026-12-24 · M4-01～M4-18 任务队列、日志、异常与定时调度
- 改动：调度器支持可注入当前时间；任务管理器增加 shutdown、排队取消日志、入库阶段进度和风控重试人工确认；补充队列串行、取消、错误码、日志脱敏、定时到期/占用/禁用/未来任务及 API 测试。
- 验证命令：
  - `.venv\Scripts\python.exe -m pytest backend\tests\test_jobs.py -q`
  - `.venv\Scripts\python.exe -m pytest backend\tests\test_jobs_api.py -q`
  - `.venv\Scripts\python.exe -m pytest backend\tests -q`
- 结果：任务管理器/调度器测试 **8 passed**；任务与定时 API 测试 **2 passed**；完整后端测试 **70 passed**（1 条 Starlette TestClient 弃用警告）。3 个任务按提交顺序串行完成；登录失效、风控、待适配筛选、页面改版和普通错误均保留明确错误码；运行中任务可取消，排队任务可直接取消；风控任务未确认时拒绝重试；到期定时任务只入队一次，条件占用时推迟 5 分钟，禁用和未来任务不执行。
- 备注：M4 全部 18 项已勾选；测试使用 Mock 抓取器，不访问真实目标站。

### 2026-12-24 · M5-01～M5-47 Vue 管理端
- 改动：初始化 Vue 3 + Vite + Vue Router + 图标库工程；建立暖白/深炭/橙色设计系统、主布局、通用弹窗/抽屉/Toast/分页/状态组件；实现登录注册、工作台、条件管理与动态筛选编辑器、当前榜单与作品详情、任务中心、作品库/回收站、定时任务、系统设置和审计日志；修复首次路由初始化前的未认证布局请求；后端补充作品库 `has_video`、已选 ID 导出和定时任务默认关闭契约。
- 验证命令：
  - `cd frontend && npm install`
  - `cd frontend && npm run build`
  - `powershell -ExecutionPolicy Bypass -File scripts\run_checks.ps1`
  - `.venv\Scripts\python.exe work\m5_smoke.py`（临时数据目录 + Mock 快照）
- 结果：`npm install` 退出码 0、0 个漏洞（图标包有弃用提示但不影响构建）；`npm run build` 退出码 0，Vite 构建 1600 个模块，`dist` 无 `.map` 文件；完整门禁 **71 backend passed + frontend build passed**；浏览器冒烟 `smoke_ok=true`、`errors=[]`、`bad_responses=[]`，完成注册→创建条件→Mock 快照→工作台→榜单详情→作品库删除→回收站恢复→任务→新建定时任务→保存设置；1366×768、1440×900、1920×1080 × 8 条主路由均无横向溢出。
- 备注：冒烟截图保存在被 Git 忽略的 `work/m5_*.png`；真实目标站未在 M5 中访问。M5 全部 47 项已勾选。

### 2026-12-24 · M6-32 品牌与侧边栏微调
- 改动：移除 `AppLayout.vue` 侧边栏顶部关闭“×”按钮及未使用的 `X` 图标导入；将 AppLayout、LoginView、页面标题和 FastAPI 应用标题统一改为「归领素材雷达」。
- 验证命令：`npm run build`；`.venv\Scripts\python.exe -m pytest backend\tests -q`；检查运行中首页 `http://127.0.0.1:8765/`。
- 结果：Vite 构建成功（1600 modules），`frontend/dist` 构建产物包含「归领素材雷达」且不包含 `sidebar-close`；后端 **71 passed**（仅 Starlette TestClient 弃用警告）；运行中首页返回 HTTP 200，标题品牌检查通过。
- 备注：变更未涉及抓取逻辑、数据库结构或凭据；本机 `data/` 与运行会话仍保持忽略状态。

### 2026-12-25 · M6-33 项目 Logo 替换
- 改动：新增 `frontend/public/brand-logo.png`（R&L Medical / 归领医疗 Logo，2267×854，53116 bytes）；`AppLayout.vue` 与 `LoginView.vue` 用本地 Logo 卡片替换原“雷”品牌标识；`index.html` 增加 favicon 引用；`styles.css` 适配侧边栏与登录页 Logo 尺寸。
- 验证命令：`npm run build`；静态检查 `frontend/dist/brand-logo.png`、`frontend/dist/index.html` 和 `rg -n "brand-logo" frontend/src frontend/index.html`。
- 结果：Vite 生产构建成功，**1601 modules transformed**；`frontend/dist/brand-logo.png` 存在且为 **2267×854 / 53116 bytes**，`frontend/dist/index.html` 与源码均引用 `/brand-logo.png`；本机 `127.0.0.1:8765` 仍处于 LISTENING 状态。当前沙箱内 HTTP 直连请求受权限策略限制，未将 HTTP 响应作为通过证据。
- 备注：变更仅涉及前端 Logo、静态资源和文档，未改动后端业务代码；后端 pytest 重跑在当前会话中长时间无输出并已终止，M6-01 仍需重新验证。

### 2026-12-25 · M6-34 前后端开发启动脚本
- 改动：完善 `scripts/start_backend.ps1` 与 `scripts/start_frontend.ps1`，支持任意目录定位项目、启动前检查、中文错误提示、`-CheckOnly`、后端 `-NoBrowser` 和前端 `-Port`；同步更新 README、开发环境说明与任务清单。
- 验证命令：
  - PowerShell AST 语法解析 `scripts/start_backend.ps1`、`scripts/start_frontend.ps1`、`scripts/setup_dev.ps1`、`scripts/run_checks.ps1`
  - `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/start_backend.ps1 -CheckOnly`（项目根目录与 `C:\` 各执行一次）
  - `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/start_frontend.ps1 -CheckOnly`（项目根目录与 `C:\` 各执行一次）
  - 隔离后端启动：`CMM_PORT=8876`、临时 `CMM_DATA_DIR`、`-NoBrowser` 启动 `scripts/start_backend.ps1`；请求 `http://127.0.0.1:8876/api/health`
  - 隔离前端启动：`scripts/start_frontend.ps1 -Port 5174`；请求 `http://127.0.0.1:5174/`
- 结果：PowerShell AST 解析全部通过；`-CheckOnly` 全部通过；后端实际启动后 `127.0.0.1:8876` 正常监听，健康检查返回 200 且 `ok=true`；前端实际启动后 `127.0.0.1:5174` 正常监听，页面返回 200 且标题包含「归领素材雷达」；两个测试进程树均已停止，临时数据目录已清理。
- 备注：未改动后端业务逻辑、数据库结构或凭据；现有 `127.0.0.1:8765` 后端服务与工具运行时 Node 进程未受影响。
### 2026-12-25 · M6-35 开发辅助小批次技能
- 改动：新增项目级 `cmm-batch-delivery` 技能，明确单任务小批次、最小必要上下文、命令超时、真实验收停止条件、证据勾选、阻塞记录和短交接格式；同步 `skills/README.md` 与 `AGENTS.md` 技能入口。
- 验证命令：`.venv\Scripts\python.exe C:\Users\GLYL\.codex\skills\.system\skill-creator\scripts\quick_validate.py skills\cmm-batch-delivery`；检查技能索引与任务清单。
- 结果：校验器输出 `Skill is valid!`；技能目录包含 `SKILL.md` 与 `agents/openai.yaml`，索引已同步。
- 备注：技能用于后续 M6 小批次推进，下一批执行 B01 / M6-01。

### 2026-12-25 · M6-01 后端单元测试
- 改动：无业务代码改动；按 B01 先逐个运行全部 12 个后端测试文件，再运行全量 pytest；测试会话使用临时数据目录并关闭浏览器与调度。
- 验证命令：
  - `.venv\Scripts\python.exe -m pytest backend\tests\<file>.py -q`（逐个运行 12 个 `test_*.py`，单文件上限 120 秒）
  - `.venv\Scripts\python.exe -m pytest backend\tests -q`（全量上限 300 秒）
- 结果：12/12 测试文件退出码 0，共 **71 passed**；全量 pytest 退出码 0，**71 passed, 1 warning in 5.96s**；唯一警告为 Starlette TestClient 对 httpx 的弃用提示。
- 备注：首次在沙箱内运行时，`test_auth.py` 在 TestClient 启动阶段触发 120 秒超时；`faulthandler` 堆栈显示停在 Windows asyncio 的本地 socketpair `socket.accept()`，与认证逻辑无关。在获准的非沙箱环境重跑后逐文件和全量均通过；未访问真实目标站，也未写入正式 `data/`。

### 2026-12-25 · 测试基线提交 c331a92
- 改动：提交工作区已有两处未提交测试改动：`backend/tests/test_auth.py` 扩展未登录 401 权限边界（覆盖 34 个受保护路由及请求体）；`backend/tests/test_foundation.py` 新增工作台、目标站登录窗口、清除会话和审计日志冒烟。
- 验证命令：`.venv\Scripts\python.exe -m pytest backend\tests\test_auth.py backend\tests\test_foundation.py -q`
- 结果：**14 passed, 1 warning**，退出码 0。
- 备注：该提交只包含此前的测试改动，不属于 B02 实现；B02 的验证见下条。

### 2026-12-25 · M6-02 API 冒烟测试
- 改动：新增 `backend/tests/test_api_smoke.py`，5 项 TestClient 冒烟覆盖认证与共享作品库、条件 CRUD、任务与定时任务、榜单/作品库/回收站/导出/媒体、工作台/设置/结构/目标站状态/审计，并断言 404/409/422 错误契约。未修改业务代码。
- 验证命令：
  - `.venv\Scripts\python.exe -m pytest backend\tests\test_api_smoke.py -q`（上限 120 秒）
  - `.venv\Scripts\python.exe -m pytest backend\tests -q`（上限 300 秒）
- 结果：冒烟 **5 passed, 1 warning**；全量 **77 passed, 1 warning in 11.96s**，退出码 0；唯一警告为 Starlette TestClient 对 httpx 的弃用提示。
- 备注：测试使用临时数据目录，未访问真实目标站、未写入正式 `data/`；首次运行发现两处测试期望与实际契约不符（同条件活动任务时立即执行返回现有任务、注册不写 login 审计），已按实际契约修正测试期望，业务代码未改。

### 2026-12-25 · M6-03 Mock 抓取集成测试
- 改动：新增 `backend/tests/test_mock_crawl_integration.py`，通过 monkeypatch 注入 Mock Crawler 到真实 `CrawlManager`/API 链路，覆盖四个场景：成功任务、风控失败、页面改版失败、运行中取消。未修改业务代码。
- 验证命令：
  - `.venv\Scripts\python.exe -m pytest backend\tests\test_mock_crawl_integration.py -q`（上限 120 秒）
  - `.venv\Scripts\python.exe -m pytest backend\tests -q`（上限 300 秒）
- 结果：Mock 集成 **4 passed, 1 warning in 0.92s**；全量 **81 passed, 1 warning in 9.72s**，退出码 0。
- 备注：每场景断言 Mock 只被调用一次、`cleanup_incoming` 被调用且无后续自动请求；风控场景断言无快照/无新任务、未确认重试返回 409；取消场景无快照且不写 ErrorLog。测试全程使用临时数据目录，未访问真实目标站。首次运行两处失败来自测试写法：`CrawlCancelled()` 不接受位置参数、成功日志文本在 `stage` 字段而非日志消息，已修正测试；另有调试脚本 `work/dbg_mock.py`、`work/dbg_cancel.py`、`work/probe_public_routes.py`、`work/check_protected_coverage.py` 位于被 Git 忽略的 `work/`。

### 2026-12-25 · M6-04 前端构建测试
- 改动：无源码改动；执行干净安装和生产构建。首次 `npm ci` 因既有 Vite 开发服务器（PID 25844，由 `scripts/start_frontend.ps1` 启动）占用 `node_modules/@rollup/rollup-win32-x64-msvc/rollup.win32-x64-msvc.node` 报 EPERM；停止该开发服务器进程树（PID 16504 包装进程、24340/25756/25844）后重试成功；未升级依赖，锁文件未变化。
- 验证命令：
  - `cd frontend; npm.cmd ci`（上限 300 秒）
  - `cd frontend; npm.cmd run build`（上限 300 秒）
- 结果：`npm ci` 退出码 0，**added 37 packages, 0 vulnerabilities**（仅 lucide-vue-next 弃用提示）；`npm run build` 退出码 0，**✓ built in 2.10s**；`frontend/dist` 25 个文件，`.map` 数量为 0，`index.html` 与 `brand-logo.png` 存在。
- 备注：本机 PowerShell 默认禁止运行 `npm.ps1`，故使用 `npm.cmd`；Vite 开发服务器已停止（5173 不再监听），后端 8765 仍在监听；工作区干净。B05 使用隔离端口自启服务。

### 2026-12-25 · M6-05 本地服务冒烟
- 改动：无业务代码改动；新增被 Git 忽略的冒烟脚本 `work/m6_05_smoke.py`，使用隔离 `CMM_DATA_DIR` 与隔离端口 `8891` 启动 `backend/run_server.py`，Playwright + 系统 Chrome（headless）打开生产构建页面完成关键流程。
- 验证命令：`$env:PYTHONIOENCODING='utf-8'; .venv\Scripts\python.exe work\m6_05_smoke.py`（上限 240 秒）
- 结果：`smoke_ok=true`、`errors=[]`、`bad_responses=[]`，退出码 0。流程：打开构建后页面→注册（`m6_smoke_operator`）→退出→用注册账号登录→新建条件「M6冒烟-食品饮料近7天」→工作台显示该条件；6 条主路由（conditions/ranking/jobs/library/schedules/settings）无横向溢出；`/api/health` 返回 `frontend_built=true`，静态 index JS 返回 200（122229 字节）。
- 备注：测试数据目录位于 `%TEMP%\cmm_m6_05_smoke_20261225`，正式 `data/` 文件的 mtime/size 校验无变化；结束后隔离后端进程已退出（8891 不再监听），临时数据目录已删除；既有 8765 后端仍在监听。截图保存于被 Git 忽略的 `work/m6_05_*.png`。


### 2026-12-25 · M6-06 登录验收
- 改动：无业务代码改动；新增被 Git 忽略的 `work/b06_login.py` 登录验收脚本与 `work/b06_login_result.json` 结果。
- 验证命令：`$env:PYTHONIOENCODING='utf-8'; .venv\Scripts\python.exe work\b06_login.py`（上限 300 秒，后台任务）
- 结果：返回 `status=logged_in`、`message=目标站点登录成功`；会话文件 `data/target_session/state.json` 存在、23247 字节、mtime 在本次运行后更新；`git check-ignore` 确认该文件由 `.gitignore` 的 `target_session/` 规则忽略；状态接口 `status=logged_in`、`has_state=true`、`login_window_running=false`、`credentials_configured=false`。
- 备注：用户此前已在外部 Chrome 登录目标站；应用按 B06 打开可见登录窗口，复用本机会话校验目标素材页并保存，只执行一次、未重试。未输出或写入账号密码、Cookie、Token 或完整 storage_state；工作区仅文档变更。


### 2026-12-25 · M6-06 登录验收（误判更正）与 M6-07 阻塞
- 现象：B06 后将 `status=logged_in` 写入清单；随后执行 B07 一次真实结构探测 `POST /api/schema/probe` 返回 **409 `TARGET_LOGIN_REQUIRED`**。只读诊断（一次页面加载，不重试）显示最终 URL 仍为 `/case/liveDrainageSearch/`、页面含“注册/登录”与 4 张 `.card-item`、搜索接口返回 `code=180200 权限不足`；`data/target_session/state.json` 中 10 个 cookie 无登录态 cookie（仅统计/风控类）。
- 根因：`app/services/target_login.py::_verify_target` 只判断 `body` 不同时含“密码登录+请输入11位手机号”以及 `.search-menu, .card-item` 数量 > 0；游客页也会渲染 `.search-menu` 与示例卡片，因此把游客页误判成已登录并保存了游客会话。B06 的“成功”不成立，已把 `TASK_CHECKLIST.md` 中 **M6-06 改回 `[ ]`** 并记录原因。
- 修复（`backend/app/services/target_login.py`）：新增 `_is_guest_page`（页面含“注册/登录”或 `.btn-login` 存在）；`_verify_target` 增加 URL 含 `/login`、页面含“注册/登录/密码登录/短信登录/注册”文本、以及搜索响应 `180200/权限不足` 的拒绝条件；`run_interactive_login` 打开目标页发现游客态时点击登录入口进入 `/login` 等待用户在可见窗口人工登录，登录后重新加载目标页并清空旧搜索信号，若仍权限不足则返回 `login_failed` 且**不保存** `state.json`。新增响应观察器 `_observe_search_response`。
- 测试：`backend/tests/test_target_login.py` 新增 2 项回归（游客页不判已登录且会重新打开登录入口；登录后仍权限不足不保存会话）。命令：`.venv\Scripts\python.exe -m pytest backend\tests\test_target_login.py -q` → **4 passed, 1 warning**；`.venv\Scripts\python.exe -m pytest backend\tests -q` → **83 passed, 1 warning in 7.82s**，退出码 0。
- 备注：一次调试运行曾因 `timeout_seconds=0` 被 `or` 回退为 240 秒默认值挂起，已终止测试进程并改用 `CMM_TARGET_LOGIN_TIMEOUT=0` 环境变量，随后测试通过。未访问真实目标站做任何重试；只读诊断两次（一次加载页面、一次点击游客登录按钮确认跳转 `/login`）。没有输出 Cookie/Token/密码。下一步需重启后端加载修复后，再由用户在实际打开的可见登录窗口完成登录。


### 2026-12-25 · M6-06 登录验收（真实登录通过）与 B07 重试
- 修复：提交 `214f414` 修复登录校验（游客页/登录页/权限不足均不判已登录）；重启 8765 后端加载新代码（新 PID，健康检查 ok）。
- 验证命令：`$env:PYTHONIOENCODING='utf-8'; .venv\Scripts\python.exe work\b06_login.py`（可见登录窗口，上限 300 秒）。用户在窗口内于官方 `/login` 页面完成登录后返回 `status=logged_in`，会话文件 24732 字节（mtime 更新）。
- 只读复核（`work/b07_diag.py`，一次页面加载）：最终 URL `/case/liveDrainageSearch/`；`card_item_count=48`；`search_responses=[{"status":200,"code":0,"msg":"success"}]`；`login_words=[]`；会话 cookie 名单含 `MTL-TOKEN`（不输出值）。
- 结果：B06 / M6-06 真正通过（旧游客态误判已更正）。
- 下一步：重做 B07 / M6-07 一次真实结构感知探测。


### 2026-12-25 · M6-07 结构感知验收
- 改动：无业务代码改动；新增被 Git 忽略的 `work/b07_schema_probe.py`、`work/b07_ui_verify.py` 等验收脚本。
- 验证命令：`.venv\Scripts\python.exe work\b07_schema_probe.py`（真实 `POST /api/schema/probe` 一次，上限 360 秒）；随后用 `work/b07_ui_verify.py` 以本地短时 token 打开构建版条件页。
- 结果：探测 HTTP 200，耗时 30.1 秒；结构版本由 `2026.12-seed` 更新为 **`2026.12.25-0841`**，`source=live_probe`、`detected_at=2026-12-25T08:41:06Z`；`GET /api/schema` 读到相同版本；审计 `probe_filter_schema` 已记录。规模：搜索方式 5、热门筛选 4、品类 29、素材形式 5、账号类型 3、时间范围 7、排序项 7、弹层筛选 16 中已支持 11 / 待适配 5（发现城市、受众画像、广告属性、素材属性、直播筛选，均有原因）。品类相比 seed 新增 1 个（`快速检索品类`），其余列表无变化。
- UI 核对：构建版 `/conditions` 的 `.alert-warning` 文案包含全部 5 个待适配标签及原因；新建条件抽屉头部显示“选项来自最新筛选结构；待适配项不会出现在可选区域”，底部显示“当前有 5 个待适配筛选项未显示”。截图 `work/b07_conditions_after_probe.png`、`work/b07_conditions_drawer.png`（Git 忽略）。页面无 JS 报错。
- 备注：`work/b07_schema_probe.py` 的 UI 段因前端认证守卫读 `localStorage.cmm_token`（不是 Cookie）而超时；已用 `work/b07_ui_verify.py` 补做 UI 核对。探测本身只执行一次、未自动重试；第一次（游客态误判期间）的 409 已记录在 M6-06 更正条目中。


### 2026-12-25 · M6-08 单条件抓取验收
- 改动：B08 前置小改动 `backend/app/services/library.py` 将 `search_response_count` 写入快照 `summary`，`backend/tests/test_library.py` 增加断言（提交 `d193a42`，全量 83 passed）。随后重启 8765 后端（PID 20812，健康检查 ok）。
- 验证命令：`.venv\Scripts\python.exe work\b08_real_crawl.py`（通过运行中后端 API 创建条件并依次执行 `top_n=2`、`top_n=10` 两阶段真实抓取；上限 420s + 900s）。
- 结果：
  - 条件：`M6-08 食品饮料真实抓取验收`，filters `{category: 食品饮料}`，结构版本 `2026.12.25-0841`。
  - **阶段 1（top_n=2，job #1）**：success，100%，耗时 **62.3 秒**（DB started→finished 60.6s）；ranked 2 条，`new_count=2`、video_downloaded 2、cover_downloaded 2、total_results 4800、search_response_count 2。
  - **阶段 2（top_n=10，job #2）**：success，100%，耗时 **203.3 秒**（DB 202.6s）；ranked 10 条（前 2 条 retained、后 8 条 new），`new_count=8`、`retained_count=2`、`dropped_count=0`、video_downloaded 10、cover_downloaded 10、cover_failed 0、total_results 4800、search_response_count 2，`previous_snapshot_id=1`。
  - 数据：10 个 Video 记录、24 个 VideoFile 行（video downloaded 12 行含旧 non-current 2 条、cover downloaded 12 行）；4 个路径为哈希复用共用（旧 non-current + 新 current），磁盘 20 个不同文件；video 总大小 597,749,977 字节、cover 399,933 字节（按 VideoFile 行）；媒体目录实际占用约 437,977,720 字节。无 `unknown_` 回退 ID、无 `deleted_at`、无重复视频记录。
  - 规则：任务 1 finished 09:32:57.558，任务 2 started 09:32:59.308（无重叠）；job2 拟人等待日志 9 条：7.8/5.5/8.9/10.7/5.4/7.1/7.8/6.8/8.6 秒，均在 5–12 秒；无 risk_detected、无 error_code。`_incoming` 目录已清空。
- 备注：`run_score` 多数为 0.0 是页面显示值（raw `run_score_text='0'`），不是解析失败；前 2 条 `run_score_text` 分别为 87、0，第 8 条为 3。结果文件 `work/b08_real_crawl_result.json`、`work/b08_stage1_result.json`（Git 忽略）。`ranked_preview` 字段为空因脚本读取位置不对（video 信息在 `item.video`），实际用 `work/b08_ranked.py` 从 `snapshot_to_dict` 复核到 10 条标题/分数/`has_video=True`/`has_cover=True`。**未开始 B09 文件验收、未开始 B10 二次抓取**。


### 2026-12-25 · M6-09 文件验收
- 改动：无业务代码改动；只读检查 B08 产出（未再次抓取）。验收脚本位于被 Git 忽略的 `work/b09_*.py`。
- 验证命令/结果：
  - `work/b09_file_check2.py`：10/10 当前视频与 10/10 当前封面 `status=downloaded`、磁盘存在、`size_bytes` 与磁盘大小一致、流式 SHA-256 与库中 64 位哈希一致；10 个 MP4 顶层 box 均为 `ftyp`+`moov`+`mdat`（部分含 `free`）；视频合计 **437,647,831 字节**、封面 **329,889 字节**；`ALL_VIDEO_OK=True ALL_COVER_OK=True ALL_OK=True`。第一次用“仅读头尾 1MB 查 mdat”的临时检查误报 mdat 缺失，改为按 MP4 box 结构遍历后确认存在（不是文件问题）。
  - `work/b09_playback.py`（Chrome headless + 构建后同源页面，经 `/api/media/{id}/video?token=` 实际播放、经 `/api/media/{id}/cover?token=` 加载）：**OK_VIDEOS 10/10、OK_COVERS 10/10**；视频 `readyState=4`、`canplay`、`currentTime≈3s`、canvas 抽样像素非零（1920 点中 1914–1920 非零）、时长 26.749–267.772 秒、分辨率 720×1280 或 1080×1920；封面 naturalWidth 360、naturalHeight 640（个别 639）、抽样像素非零。
  - `work/b09_api_detail.py`：`GET /api/videos` 10 条 + `GET /api/videos/{id}` 都有 `files.video/cover` 的 status/size_bytes/sha256/error 字段；10 条均 downloaded，`failed_items=[]`。
- 失败项：本次 B08 全部成功（`video_failed=0`、`cover_failed=0`），无真实失败项可核对；失败中文原因路径由已有单元测试覆盖：`backend/tests/test_library.py::test_hash_duplicate_reuses_file_and_failed_download_keeps_current`（`archive_file` 写 `error_message`）与 `backend/tests/test_crawler.py`（下载失败/文件头校验错误文案）。全量后端 83 passed（本次未改代码，沿用 B08 验证）。
- 备注：媒体位于 `data/media/{1..10}/`，任何文件未改动、未删除；`data/media/_incoming` 为空。B09 未调用抓取接口。


### 2026-12-28 · B10 / M6-10 二次抓取验收（阻塞，未通过）
- 改动：无业务代码改动；新增被 Git 忽略的验收驱动 `work/b10_second_crawl.py`、基线 `work/b10_before.json`、失败核对脚本 `work/b10_verify_failure.py`。文档记录本次阻塞，`M6-10` 保持 `[ ]`。
- 预检：重启 8765 后端（PID 1672，`/api/health` ok=true、frontend_built=true）；条件 #1「M6-08 食品饮料真实抓取验收」`filters={category:食品饮料}` 未变、无活动任务；`runtime_options` 为 `top_n=10`、`min_delay_seconds=5`、`max_delay_seconds=12`、`download_video=true`、`download_cover=true`；抓取前基线保存快照 #2 的 10 条排名与文件信息。
- 验证命令：`.venv\Scripts\python.exe work\b10_second_crawl.py`（退出码 1）。
- 结果：唯一一次 `POST /api/conditions/1/crawl` 入队任务 #3（queued → running）；约 6.1 秒后在“打开目标页面并检查登录状态”阶段失败，`status=failed`、`error_code=TARGET_LOGIN_REQUIRED`、`risk_detected=false`、`progress=12`、`stage=已停止`、`ranked_count=0`、`summary={}`；中文提示“目标站点登录已失效，请到「系统设置」重新登录蝉妈妈”。`TargetLoginRequired` 分支把 `AppSetting.target_session_status` 更新为 `login_required`（updated_at 2026-12-28T01:34:28Z）。任务日志只有“开始执行抓取任务 / 打开目标筛选页面 / 目标站点登录已失效…”，无敏感字段。
- 数据复核（只读 `work/b10_verify_failure.py`、`work/b10_post_files_check.py`）：jobs = #1/#2 success + #3 failed；snapshots 仍只有 #1/#2（无新快照）；Videos 仍 10、无 deleted_at；当前 VideoFile 仍 cover 10 + video 10 downloaded，全部文件记录 24 条；无 queued/running 任务；`data/media/` 20 文件 437,977,720 字节未变；会话文件仍为 25,019 字节、mtime 2026-12-25 17:36:21（未被本次失败改动）。`data/` 总大小变化仅为 `app.db-wal`，不是媒体或作品变化。
- 停止依据：项目红线——登录失效立即停止、禁止自动重试；本次未重试、未进入 B11。下一步需用户先在应用可见登录窗口重新登录目标站。


### 2026-12-28 · M6-36 Git 分支与提交规范
- 用户确认的规范：分支前缀 `feature/`、`fix/`、`docs/`、`test/`、`refactor/`、`chore/`；命名 `<type>/<任务号>-<英文短描述>`（如 `docs/m6-10-second-crawl-verify`）；提交信息中文主题 + 中文正文；所有改动都走分支，验证通过后 `--no-ff` 合并到 `main` 并删除分支。
- 改动：新增 `docs/GIT_WORKFLOW.md`；`AGENTS.md` 强制入口增加 Git 规范；`DEVELOPMENT_CONSTITUTION.md` 第八条增加分支要求；`docs/HANDOFF.md` 增加规范入口；`TASK_CHECKLIST.md` 新增 M6-36 并更新统计。
- 验证：规范在 `docs/m6-36-git-workflow-convention` 分支提交，经 `--no-ff` 合并到 `main` 后删除；分支与合并记录见 `git log`；工作区干净。
- 后续：从 `main` 创建 `docs/m6-10-second-crawl-verify` 分支执行 B10 重试（同条件只抓一次）。


### 2026-12-28 · B10 / M6-10 二次抓取验收（重试通过）
- 分支：`docs/m6-10-second-crawl-verify`（从 `main` 83106e0 创建）；用户已确认并执行新的 Git 工作规范（M6-36）。首轮阻塞记录保留在上一节：任务 #3 `TARGET_LOGIN_REQUIRED`，未重试。
- 预检：用户 2026-12-28 09:37 通过应用可见登录窗口重新登录；`/api/target/status` 返回 `logged_in`（`has_state=true`、`updated_at=2026-12-28T01:37:28Z`）；后端 PID 1672、`/api/health` ok=true；无活动任务；未修改条件 #1 或运行参数（`top_n=10`、5–12 秒、下载视频与封面）。
- 验证命令：`.venv\Scripts\python.exe work\b10_second_crawl.py` → **退出码 0**。
- 抓取：唯一一次 `POST /api/conditions/1/crawl` → 任务 #4（queued → running → success）；完整耗时 **159.3 秒**（DB started→finished 159.2 秒）；`top_n=10`、`status=success`、`error_code=null`、`risk_detected=false`、`progress=100`、`ranked=10`、`summary.top_n=10`、`previous_snapshot_id=2`、`total_results=4800`、`search_response_count=2`。抓取日志 24 条，拟人等待 9 条（5.5、6.1、6.6、9.0、9.2、9.3、10.1、10.3、11.3 秒，均 5–12 秒），无 warning/error。
- 快照差异（只读 `work/b10_verify_result.py`、`work/b10_ranking_detail.py`）：快照 #3 `ranked=10`，快照 #2 `/api/ranking` 最新快照与数据库一致；`ranked` 全部为 `change_type=new`、`previous_rank=null`，`dropped=10` 条均 `rank=null`、`previous_rank=1..10`、`change_type=dropped`；`new_count=10`、`retained_count=0`、`dropped_count=10`、`moved_up=0`、`moved_down=0`、`suppressed_*=0`。快照 #3 共 20 条 RankingItem（10 ranked + 10 dropped）。前 10 与快照 #2 的 10 条 `video_id` 和 `platform_video_id` 交集均为 0，说明本次榜单完全轮换；旧作品未被删除、只是不在最新前十。
- 判重：视频总数从 10 增至 20，distinct `(platform, platform_video_id)` 20，重复分组空，`unknown_` 回退 ID 0，deleted videos 0；Video 仍是 20 条、未重复建同一平台视频。
- 文件：VideoFile 共 44 行（含旧记录）；当前文件 video 20 + cover 20 共 40 条均 `downloaded` 且磁盘存在、大小与 64 位 SHA-256 全量流式一致；仅 5 个共享路径（视频 15/16 封面按 SHA-256 复用，另一条 `duplicate_of_video_id=15`；视频 1/2 各沿用旧路径的 non-current 记录）；磁盘 `data/media/` 39 个文件、**583,837,819 字节**；当前 video 合计 **583,280,244 字节**、cover 合计 **568,119 字节**；`_incoming` 为空。
- 其他只读验证：当前快照 API `/api/ranking` 返回 snapshot #3、`ranked=10`、`dropped=10`，`history` 含 #1/#2/#3；任务 #4 日志 24 条；目标站设置保持 `logged_in`（updated_at 2026-12-28T01:47:26Z）；`MetricHistory` 22 行（快照 #1/#2/#3 分别 2/10/10，只追加）。无 active job。
- 自动化测试：`.venv\Scripts\python.exe -m pytest backend\tests\test_library.py -q` → **6 passed, 1 warning**，退出码 0（其中 `test_two_snapshots_produce_new_retained_dropped_and_rank_changes` 覆盖 retained 2/dropped 1/moved_up 1/moved_down 1；真实本次无 retained/升降样本，未用测试冒充真实结果）。
- 结论：真实二次抓取成功、未触发风控；不重复建 Video、新增/保留/移出/排名变化与快照差异字段核对一致（本次实际仅 new 10 + dropped 10）。M6-10 勾选；不进入 B11。


### 2026-12-28 · M6-37 精简交付范围（文档/治理）
- 用户指示：对剩余 20 项左右工作“精简精简”；确认可省略/合并的部分，保留最少必要交付。
- 改动（仅文档/治理，无业务代码、无数据修改）：`TASK_CHECKLIST.md` 新增 §6.6，把原 M6-11～M6-31 的 21 项待办压缩为 D1 打包、D2 本地验收与安全检查、D3 一份 README；旧编号逐项标注并入/省略/暂缓并保留历史勾选；新增本地可选 `M6-38`（识别平台 `code=180027` 为风控停止并补 Mock 测试，待用户指定）；`docs/HANDOFF.md` 同步新范围/停止状态/下一步；`docs/M6_EXECUTION_PLAN.md` 下一批指针改为精简范围；`AGENTS.md` 入口同步。
- 省略：M6-24 可选 onefile；旧 M6-25～M6-31 六篇拆分文档；最终验收 14 项逐条复盘。暂缓：M6-11 真实站删除保护（用户已要求停止平台拉取；平台前次返回 `code=180027` 自动化读取提示；作品 #11 留在回收站）。保留：全部历史勾选、真实站阻塞记录、单元测试覆盖但不冒充真实验收。
- 验证：文档改动 `git diff --check` 通过；未启动后端、未访问目标站、未恢复平台拉取；分支 `docs/m6-37-simplify-delivery-scope` 按规范 `--no-ff` 合并 main 后删除并推送。
- 精简后执行范围：**D1 打包 Windows onedir 程序；D2 本地验收与安全检查；D3 一份 README 与交付整理**。三项全部不需要访问目标站。


### 2026-12-28 · M6-39 记录当前工作状态（文档/治理）
- 用户指示：记录当前工作状态和没有完成的工作，并提交推送。
- 只读核对（未启动后端、未访问目标站、未改业务代码/数据）：`main` = `origin/main` = `522a1cd`，工作区干净；8765/5173 无监听、无自动化浏览器；DB jobs #1/#2/#4 success、#3/#5/#6 failed；快照 #1/#2/#3；Video 20（19 活动 + #11 回收站：`deleted_at=2026-12-28T01:57:16.403864Z`、原因“M6-11 删除保护验收”）；VideoFile 44（当前 40 均 downloaded）、RankingItem 32、MetricHistory 22；`data/media/` 39 文件 583,837,819 字节；`data/` 44 文件 584,231,480 字节；无 queued/running 任务、无 ScheduledTask；`frontend/dist/index.html` 存在；无 `desktop.spec`、`dist/`、`outputs/`；README 29 行。
- 改动：新增 `docs/CURRENT_STATUS.md`（状态、运行环境、数据、构建产物、历史验证、未完成 D1/D2/D3 + M6-38 + 暂缓 M6-11、阻塞与下一步）；同步 `docs/HANDOFF.md` 头部分支/数据/状态与恢复入口；本记录。**未改代码、未勾选任何任务。**
- 验证：`git diff --check` 通过；分支 `docs/m6-39-record-current-status` 提交后按规范推送并 `--no-ff` 合并 main 后删除。

### 2026-12-28 · D1 打包 Windows onedir 程序
- 分支：`chore/d1-windows-onedir`（从 `main` `fdbc97f` 创建；通过后按 `docs/GIT_WORKFLOW.md` `--no-ff` 合并、推送并删除）。
- 改动（仅本地打包与显式 Mock 模式，未访问真实目标站）：
  - `desktop.spec`：入口 `backend/run_server.py`；`frontend/dist` 作为 `frontend_dist` 数据；收集 `playwright`、`uvicorn` 等隐藏导入；onedir、console 模式。
  - `scripts/build_desktop.ps1`：UTF-8 BOM（Windows PowerShell 5.1 下中文提示不乱码）；支持 `-SkipFrontend`、`-CheckOnly`。
  - `backend/run_server.py`：新增 `--version`、`--self-check`（只检查本地资源、Playwright 驱动和 `about:blank` 系统 Chrome 启动，不访问目标站）；Mock 模式提示并禁用调度。
  - `backend/app/config.py`、`api_core.py`、`main.py`、`services/runtime.py`、`services/crawler.py`、`frontend/src/format.js`、`.env.example`：新增显式 `CMM_MOCK_CRAWL=1` 本地 Mock 模式（`CMM_MOCK_MEDIA_DIR` 指向本地 `mock_video.mp4` + `mock_cover.png`，默认数据目录下 `mock_media`）。Mock 模式不启动 Playwright、不访问目标站、不读取/使用目标站会话；目标站登录、清除会话、结构探测返回 409；Mock 任务走原有 `persist_crawl_result`/`archive_file` 入库；frozen 模式不读取 `.env`，默认数据写 `%LOCALAPPDATA%\ChanmamaLiveManager`。
  - `backend/tests/test_mock_mode.py`（5 项）、`backend/tests/test_desktop_entry.py`（1 项）：覆盖 Mock 状态与目标站入口阻断、不启动浏览器、文件归档/去重路径、缺素材错误、缺 Chrome/Edge 的中文指引。
- 验证命令与结果：
  - `.venv\Scripts\python.exe -m pytest backend\tests\test_mock_mode.py -q` → 开发中先失败 3 项（测试断言误用了不存在的字段与返回结构），修正测试后 **5 passed, 1 warning**；非业务缺陷。
  - `.venv\Scripts\python.exe -m pytest backend\tests -q` → **89 passed, 1 warning in 8.54s**（退出码 0）。
  - `npm.cmd run build`（工作目录 `frontend`）→ **退出码 0**（Vite 生产构建通过）。
  - `powershell -ExecutionPolicy Bypass -File scripts\build_desktop.ps1 -SkipFrontend` → **退出码 0**；产物 `dist\ChanmamaLiveManager\ChanmamaLiveManager.exe` 12,326,458 字节；onedir 223 个文件、约 149 MB；`_internal\frontend_dist\index.html`、`_internal\playwright\driver\node.exe`、`_internal\playwright\driver\package\cli.js` 均存在；dist 内无 `data/`、`app.db`、`.env`、日志、会话或 MP4。
  - 将 dist 复制到 `%TEMP%\cmm_d1_clean_check`（无 `backend/`、`frontend/`、`data/`、`.env`、`app.db`）后执行：
    - `ChanmamaLiveManager.exe --version` → `ChanmamaLiveManager 1.0.0`（退出码 0）。
    - `ChanmamaLiveManager.exe --self-check` → 退出码 0，输出 `frozen=true`、`data_dir=C:\Users\GLYL\AppData\Local\ChanmamaLiveManager`、`static_dir=...\cmm_d1_clean_check\_internal\frontend_dist`、`frontend_built=true`、`chrome_path=C:\Program Files\Google\Chrome\Application\chrome.exe`、`playwright_driver_ok=true`、`chrome_launch_ok=true`。
    - 启动 exe（`CMM_MOCK_CRAWL=1`，不设 `CMM_DATA_DIR`）→ `/api/health` 返回 ok=true、frontend_built=true、mock_crawl=true、data_dir=`%LOCALAPPDATA%\ChanmamaLiveManager`；通过本地 `BROWSER` 记录器捕获到自动打开地址 `http://127.0.0.1:8765/`。
    - 未登录 `/api/dashboard`、`/api/settings`、`/api/media/1/video` 均 **401**；`POST /api/auth/register` **200**；Mock 模式下 `POST /api/target/login`、`POST /api/schema/probe` 均 **409**；`GET /api/target/status` 为 `mock`；`GET /api/health` 的 `mock_crawl=true`。
    - 创建条件并发起 Mock 抓取：任务 #1 **success**、快照 #1；`video_downloaded=3`、`cover_downloaded=3`、`video_failed=0`、`cover_failed=0`、`search_response_count=0`、`previous_snapshot_id=null`；DB 本次测试目录：users=1、conditions=1、jobs=1、snapshots=1、videos=3（`mock-local-20261228033433352633-1..3`）、video_files=6（全部 downloaded）；`target_session/state.json` 不存在；媒体实际落盘 `media/1/video_9c4be8580bf8.mp4`（135,651 字节，MP4 `ftyp`）与 `media/1/cover_83e70ecc1d8f.png`（27,417 字节，PNG 头），媒体接口返回长度与库中 `size_bytes` 一致。
    - 系统 Chrome headless 打开 exe 提供的前端：登录后进入工作台，截图 `work\d1_e2e_library.png`；榜单/作品库显示“本地 Mock 素材”；详情中实际播放本地视频：`readyState=4`、`duration=3`、`currentTime=1.781`、`videoWidth=360`、`videoHeight=640`、`error=null`；`console_errors=[]`、`bad_api_responses=[]`。另以隔离临时数据确认仪表盘明确显示“本地 Mock 模式 / 本地 Mock 演示模式：不会访问真实目标站或使用目标站会话。”
    - 验证后 exe 进程已退出、8765 无监听；`%LOCALAPPDATA%\ChanmamaLiveManager` 下本次验证数据仅含 `d1_clean_operator`、1 条 Mock 条件、3 条 `mock-local-` 视频、6 条文件且无目标站会话，已清理；`%TEMP%\cmm_d1_*` 临时目录已清理。验证结果（已脱敏会话令牌）保存在被 Git 忽略的 `work\d1_e2e_result.json`。
- 正式 `data/` 只读核对（未改动）：用户 1、条件 1、任务 6、快照 3、Video 20（19 活动 + 作品 #11 回收站，`delete_reason=M6-11 删除保护验收`）、VideoFile 44（当前 40 条 downloaded）、RankingItem 32、MetricHistory 22；`data/media/` 39 文件 583,837,819 字节；`data/target_session/state.json` 25,021 字节、mtime 2026-12-28 10:08:25 保持不变；`data/` 42 文件 584,198,712 字节（SQLite 关闭后仅 `app.db` 335,872 字节）。
- 结论：**D1 通过并勾选**；覆盖 M6-18～M6-23 的验收（旧编号保留不单独勾选）；不访问真实目标站、不恢复平台视频拉取、不修改正式 `data/`；下一步 D2，未启动 D3。

### 2026-12-30 · M6-40 再次压缩交付范围（文档/治理）
- 分支：`docs/m6-40-compress-delivery-scope`（从 `main` `5532858` 创建；按规范提交、推送、`--no-ff` 合并并删除）。
- 用户要求：后续工作太冗杂，能减少的再压缩减少一点。
- 改动（仅文档/治理，无业务代码、无测试、无数据修改）：
  - `TASK_CHECKLIST.md`：§6.6 压缩为 D1（已通过）+ 唯一必做项 D2 打包交付收尾（原 D2+D3 合并）；D3 保留编号并注明已并入；取消 D2 的独立风控/验证码/权限不足 Mock 专项、日志哨兵专项、凭据扫描专项，改为复用现有自动化验证与项目红线；取消“必须新建 `outputs/`”，交付路径以 `dist\ChanmamaLiveManager\` 为准；M6-38 移出本次交付范围（不做）；M6-11 保持暂缓、不阻塞交付；新增 M6-40 范围压缩记录。
  - `AGENTS.md`、`docs/CURRENT_STATUS.md`、`docs/HANDOFF.md`、`docs/M6_EXECUTION_PLAN.md`：同步唯一必做项 D2、M6-38 移出、M6-11 暂缓与不重启/不访问目标站边界。
  - 本记录。
- 验证：`git diff --check` 退出码 0；文档交叉搜索确认当前范围内不再把 D3、M6-38 列为待办；未运行 pytest/前端构建/打包（无代码变更，沿用 D1 的 89 passed 与构建证据）。
- 结论：**范围压缩完成**；当前唯一必做项为 D2 打包交付收尾；M6-38 不做；M6-11 暂缓。未改代码/数据、未启动服务、未访问目标站。

### 2026-12-30 · M6-38 平台 180027 风控识别优化
- 分支：`fix/m6-38-risk-180027-detection`（从 `main` `89cdea4` 创建；按规范提交、推送、`--no-ff` 合并并删除）。
- 用户要求：前天已被平台风控识别，恢复并完成风控识别优化，同时继续压缩冗杂开发工作。
- 改动：
  - `backend/app/services/crawler.py`：新增 `AUTOMATION_RISK_CODE=180027`、自动化读取提示标记与 `_is_automation_risk`；`_on_response` 对 `/v1/live/search` 的 180027/自动化读取提示写入 `_risk_signal`（只保留 code/msg 截断/url，不存完整响应体或凭据）；`_raise_if_login_or_risk` 在检查点抛 `RiskControl("平台检测到自动化读取，任务已停止，未自动重试，请人工确认")`；既有 403/429/180200/验证码路径保持不变。
  - `backend/app/services/target_login.py`：登录/结构探测阶段同步识别 180027 与自动化读取提示、403/429 风控，停止且不保存会话，给出中文提示。
  - `backend/tests/test_crawler.py`：新增 180027 入站识别且后续正常响应不覆盖风控信号、无 180027 的自动化读取提示也按风控处理两条回归；`backend/tests/test_target_login.py`：新增登录后 180027 不保存会话一条回归。
  - 文档：TASK_CHECKLIST、AGENTS、CURRENT_STATUS、HANDOFF、M6_EXECUTION_PLAN、本记录同步；当前剩余为 M6-38（已完成本地验证）+ D2 打包交付收尾；M6-11 暂缓。
- 验证：`.venv\Scripts\python.exe -m pytest backend\tests -q` → **92 passed, 1 warning**（退出码 0）；`git diff --check` 退出码 0。
- 边界：未访问目标站、未重启正式后端、未改正式 `data/`；未改前端（沿用现有 RISK_CONTROL 提示与人工确认重试弹窗）。
- 结论：**M6-38 通过本地自动化验证并勾选**；真实站行为未验证、平台当前是否解除风控未知。

### 2026-12-30 · M6-41 风控后暂停关联定时任务（补必要功能）
- 分支：`fix/m6-41-pause-schedules-on-risk`（从 `main` `1e87d69` 创建；按规范提交、推送、`--no-ff` 合并并删除）。
- 起因：用户追问是否忽略必要功能；排查发现风控失败后同条件的 `ScheduledTask.enabled` 仍为 true，下一周期调度器会自动再次入队，违反“风控后不自动重试、人工确认后再继续”的红线。
- 改动：`backend/app/services/jobs.py` 新增 `_pause_risk_schedules`，`RiskControl` 分支暂停同条件所有 `enabled=True` 的定时任务（`enabled=False`、`next_run_at=None`），失败信息追加“已暂停该条件关联的定时任务（N 个），需人工确认后手动启用”；其他条件定时任务不受影响。`backend/tests/test_jobs.py` 新增 `test_risk_control_pauses_enabled_schedules_for_same_condition`。
- 验证：`.venv\Scripts\python.exe -m pytest backend\tests -q` → **93 passed, 1 warning**（退出码 0）。
- 边界：未访问目标站、未改正式 `data/`；手动重试仍需 `confirm_risk=true`，定时任务需人工重新启用。

### 2026-12-30 · D2 打包交付收尾（重新打包 + README + 交付目录确认）
- 分支：`chore/d2-delivery-wrapup`（从 `main` `d46c9a5` 创建；按规范 `--no-ff` 合并并删除）。
- 改动：重新打包 exe（含 M6-38/M6-41）；根目录 `README.md` 更新为最小可用说明（打包版/开发启动、使用流程、数据目录与 `app.db`+`media/` 备份、环境变量、打包/自检、风控红线、故障排查）；同步任务清单与状态文档。
- 验证：`scripts\build_desktop.ps1 -CheckOnly` 退出码 0；`scripts\build_desktop.ps1 -SkipFrontend` 退出码 0，生成 `dist\ChanmamaLiveManager\ChanmamaLiveManager.exe` 12,328,725 字节（2026-12-30 10:07:35，晚于 M6-41 源码），onedir 266 文件约 158.6 MB；PyInstaller 归档只读核对确认包内 `app.services.crawler`/`target_login` 含 `180027` 与“平台检测到自动化读取”，`app.services.jobs` 含“已暂停该条件关联的定时任务”；复制到 `%TEMP%\cmm_d2_clean_check` 后 `--version` 退出码 0、`--self-check` 退出码 0（`frozen=true`、前端资源/Playwright 驱动/Chrome 启动均正常）；隔离数据目录 `CMM_MOCK_CRAWL=1` 启动后 `/api/health` 返回 `ok=true`、`mock_crawl=true`、`frontend_built=true`，随后进程停止、8765 无监听；`dist\ChanmamaLiveManager\` 无 `data/`、`app.db`、`.env`、会话、日志或媒体；README 引用路径均存在且无敏感词；临时目录已清理。
- 沿用全量后端 pytest 93 passed（2026-12-30，含 M6-38/M6-41 回归）。
- 结论：**D2 通过并勾选**；当前范围内 D1、M6-38、M6-41、D2 全部完成；未访问目标站、未改正式 `data/`。

### 2026-12-30 · M6-42 真实抓取本地保护闸门
- 分支：`feature/m6-42-real-crawl-gate`（从 `main` `ad53e73` 创建；按规范 `--no-ff` 合并并删除）。
- 用户确认默认方案（可以比现在强就行，开工）：全局风控冷却 120 分钟、两次真实抓取最小间隔 60 分钟、每日真实抓取上限 2 次（本地自然日）。
- 改动：新增 `backend/app/services/crawl_gate.py`；`config.py` 增加 `CMM_RISK_COOLDOWN_MINUTES`/`CMM_REAL_CRAWL_MIN_INTERVAL_MINUTES`/`CMM_REAL_CRAWL_DAILY_LIMIT`；`api_manage.py` 立即抓取/重试/定时立即执行在创建任务前闸门校验（429 + 中文 message/code）；`scheduler.py` 冷却/限流期暂缓到期任务（推迟 next_run_at，不自动入队）；`jobs.py` 执行前兜底（写 error_code 与中文原因、不启动浏览器）；`/api/settings` 返回 crawl_gate 供设置页显示；设置页增加真实抓取保护状态；Mock 模式不受限。
- 测试：新增 `backend/tests/test_crawl_gate.py`（7 项）与 `backend/tests/test_crawl_gate_api.py`（3 项）；`conftest.py` 测试会话默认将三项限制设为 0 以隔离既有队列/调度用例；全量 `.venv\Scripts\python.exe -m pytest backend\tests -q` → **104 passed, 1 warning**（退出码 0）；`npm.cmd run build` 退出码 0。
- 边界：未访问目标站、未改正式 `data/`；历史交付 exe 尚未重新打包以包含 M6-42。

### 2026-12-30 · M6-42 重新打包与交付确认
- 在 `main`（`ac1c1b7`）上执行 `scripts\build_desktop.ps1 -SkipFrontend` → 退出码 0，生成新 exe `dist\ChanmamaLiveManager\ChanmamaLiveManager.exe`（12,336,186 字节，2026-12-30 11:58:18，266 文件）。
- PyInstaller 归档只读核对：`app.config` 含 `CMM_RISK_COOLDOWN_MINUTES`/`CMM_REAL_CRAWL_MIN_INTERVAL_MINUTES`/`CMM_REAL_CRAWL_DAILY_LIMIT`；`app.services.crawl_gate` 含 `RISK_COOLDOWN`/`MIN_INTERVAL`/`DAILY_LIMIT`/`CRAWL_GATE_BLOCKED`。
- 干净目录 `%TEMP%\cmm_m642_clean_check`：`--version` 退出码 0；`--self-check` 退出码 0（`frozen=true`、前端资源/Playwright 驱动/Chrome 启动正常）；隔离数据目录 Mock 启动后 `/api/health` 返回 `ok=true`/`mock_crawl=true`/`frontend_built=true`，随后进程停止、8765 无监听。
- `dist\ChanmamaLiveManager\` 无 `data/`、`app.db`、`.env`、会话、日志或媒体；临时文件与 `%TEMP%\cmm_m642_*` 已清理。
- 结论：交付 exe 已包含 M6-38/M6-41/M6-42；未访问目标站、未改正式 `data/`。

### 2026-12-30 · 最终状态同步
- 用户要求梳理项目并推送；核对 `main` = `origin/main` = `dfac805`，工作区干净；任务清单当前范围 D1/M6-38/M6-41/M6-42/D2 全部勾选，M6-11 暂缓未勾选。
- 仅修正过期状态文档：CURRENT_STATUS/HANDOFF 当前分支改为 `main`、打包 exe 描述更新为最新交付（12,336,186 字节、2026-12-30 11:58:18）；TASK_CHECKLIST §6.6 当前范围、交付依据与退出条件补入 M6-41/M6-42 并标注当前范围内无剩余开发项。
- 验证：`git diff --check` 退出码 0；未改代码/数据、未启动服务、未访问目标站。
- 结论：当前范围内工作全部完成，交付 exe 含 M6-38/M6-41/M6-42；M6-11 真实站删除保护验收保持暂缓、不阻塞交付。

### 2026-12-30 · M6-43 真实抓取 3 条与本地功能复验（项目 data/ 首次阻塞）
- 分支：`docs/m6-43-three-video-live-smoke`（记录首次阻塞时未合并、未推送；后续已在打包版完成并合并到 `main`，见下方“打包版真实抓取 3 条成功”）。
- 授权与范围：用户明确要求“上号拉3条视频 然后你本地测试测试功能?”；不新增业务代码，不触碰 M6-11 真实站删除保护验收。
- 预检：备份正式 `data/app.db`（SQLite 完整性 `ok`，与当前库一致）与目标站会话到 `work\real_crawl_backup_20261230_132218\`；正式后端 `/api/health` 为 `ok=true`、`mock_crawl=false`、`data_dir` 指向项目 `data\`；目标站会话 `logged_in/has_state=true`；`runtime.top_n=10`、延迟 5–12 秒；闸门 `allowed=true`；无活动任务/定时任务；`.env` 中目标站账号/密码为空（只检查是否存在非空值，不输出内容）。
- 真实尝试（仅一次）：设置 `top_n=3`（不改条件 #1 的筛选字段/指纹），向条件 #1 发起一次 `POST /api/conditions/1/crawl` → HTTP 200、任务 #7 入队；任务在「打开目标筛选页」阶段失败：`TARGET_LOGIN_REQUIRED`、`risk_detected=false`、`downloaded_items=0`、`snapshot=null`，错误信息“目标站点登录已失效，请到「系统设置」重新登录蝉妈妈”。**未重试**；目标站会话文件大小/mtime 未变；未新增视频、媒体或快照。事后已恢复 `top_n=10`，应用目标站状态为 `login_required`，闸门为 `MIN_INTERVAL`（任务 #7 于 13:25:04 结束，60 分钟窗口约至 14:25:04 +08）。
- 正式环境只读浏览器复验（Playwright，1440×900；未点击重试/删除）：任务 #7 详情显示“目标站登录失效”及“请到系统设置重新登录蝉妈妈”；设置页显示“真实抓取已暂停”和 `top_n=10`；榜单显示条件 #1 快照 #3；作品库 19 条；回收站 1 条（作品 #11 保留）；正式库已有视频本地播放 `readyState=4`、`currentTime≈1.83s`；无 console/page/API 错误。证据：`work\m643_formal_browser.json`、`work\m643_shots\`（均已忽略，不提交）。
- 隔离 Mock E2E（`work\m643_mock_e2e.py`，独立端口 8776 + `%TEMP%\cmm_m643_mock_*`，自动停服清理）：**38 项检查全部通过**，含注册/登录、未登录 401、Mock 目标站保护 409、创建条件、`top_n=3` 手动抓取任务成功、3 条视频 + 3 张封面下载与 `ftyp`/PNG 校验、第二次手动抓取生成新快照（Mock 每次生成新随机 ID）、定时任务立即可执行（最终 9 条视频、3 个快照、9 MP4 + 9 封面）、软删除/回收站/恢复、定时任务创建/启用、CSV 导出、浏览器登录与视频播放（`readyState=4`、360×640、`currentTime≈1.80s`）、无 console/API 错误；临时目录与 8776 进程已清理。注意：**Mock 每次生成新视频 ID，不能用于证明真实 ID 判重或软删除后再次真实抓取不恢复**；这两项由 `backend/tests/test_library.py` 的 6 项单元测试覆盖（6 passed, 1 warning）。
- 全量后端：`.venv\Scripts\python.exe -m pytest backend\tests -q` → **104 passed, 1 warning**（退出码 0）；未改业务代码、未重新打包。
- 结论：**真实新视频 0 条，M6-43 未完成并保持未勾选**；正式库仍为 20 条 Video（19 活跃 + 1 回收站，作品 #11 未动），快照仍为 #3；后端 8765 与隔离端口 8776 均已停止。下一步需用户在「系统设置」重新登录目标站，等本地最小间隔结束后再明确发起，禁止自动重试。

### 2026-12-30 · M6-43 打包版真实抓取 3 条成功（完成）
- 背景：用户已重新登录**打包版 exe**（`dist\ChanmamaLiveManager\ChanmamaLiveManager.exe`，PID 12416，监听 8765，数据目录 `%LOCALAPPDATA%\ChanmamaLiveManager`；目标站 `logged_in`，会话 mtime 13:36:22）。此前项目 `data/` 的记录为保存会话失效阻塞（任务 #7，`TARGET_LOGIN_REQUIRED`），本次未改写该项目 `data/` 目录下的目标站会话。
- 备份：`work\packaged_backup_20261230_133748\`（`app.db` 204,800 字节，完整性 `ok`；`target_state.json` 23,326 字节），均在 Git 忽略的 `work/` 下，不进入提交。
- 执行（唯一一次）：在打包版 API 创建条件 #1「M6-43 真实抓取 3 条」`{category: 食品饮料}`；设置 `min_delay_seconds=5`、`max_delay_seconds=12`、`generate video/cover=true`、`top_n=3`；对条件 #1 只发起一次 `POST /api/conditions/1/crawl` → HTTP 200，任务 #1（13:38:26–13:39:08 +08，约 42 秒）`success`、`risk_detected=false`、`total_items=3`、`downloaded_items=3`；日志：打开目标筛选页、读取 3 条候选（结果总数约 4800）、第 1/2/3 条完成，2 次列表响应、拟人等待 7.6 秒/9.9 秒；未重试；执行后 `top_n` 恢复 10。
- 真实结果：快照 #1 `top_n=3`、ranked=3、new=3、retained=0、dropped=0、video_downloaded=3、cover_downloaded=3、video_failed=0、cover_failed=0、total_results=4800、search_response_count=2；Video 3 条，3 个不同 `platform_video_id`（伊利奶粉直播间，无删除）；VideoFile 6 行全部 `downloaded`（3 MP4 + 3 WebP 封面，共约 24.5 MB），6 个文件大小与 SHA-256 与数据库一致、MP4 `ftyp` 与 WebP 头有效、全部位于打包版 `media/`；回收站 0、定时任务 0。
- 本地功能复验（打包版真实数据，无 Mock）：API + 浏览器（1440×900）检查工作台、条件、任务 #1 详情（成功、3 条、快照提示、拟人等待日志）、榜单（伊利奶粉直播间）、作品库 3 条（视频已存/封面已存）、回收站为空、定时任务为空、设置页（`top_n=10`、目标站已登录、显示 60 分钟最小间隔提示）；3 条视频均实际播放到 `readyState=4`（时长约 48.8/36.5/31.0 秒；尺寸 720×1280/540×960/720×1280；`error=null`），无 console/page/API 错误。证据：`work\m643_packaged_live_run.json`、`work\m643_packaged_data_check.json`（19 项检查全 true）、`work\m643_packaged_browser.json`、`work\m643_shots_packaged\`（均被 Git 忽略，不提交）。
- 回归：全量 `.venv\Scripts\python.exe -m pytest backend\tests -q` → **104 passed, 1 warning**（退出码 0）；`test_library.py` 6 passed；此前隔离端口 8776 的 Mock E2E 38 项通过（覆盖登录、条件、抓取、入库、软删除/恢复、定时任务、导出等）；未改业务代码、未重新打包。
- 结论：**M6-43 真实抓取 3 条完成并勾选**；本次任务 #1 成功后未再发起第二次抓取；项目 `data/` 仍为 20 条（19 活跃 + 1 回收站，作品 #11 未动）、3 个历史快照，用户当前界面对应的打包版数据为 3 条视频/快照 #1。M6-11 真实站删除保护验收仍未执行、保持暂缓；本次真实抓取通过本地保护闸门（60 分钟最小间隔/每日上限未触发额外限制）。分支 `docs/m6-43-three-video-live-smoke` 记录已合并并推送 `main`。

### 2026-12-30 · M6-44 应用图标设计与接入（完成）
- 分支：`feature/m6-44-app-icon`（从 `main` `bc6d7e8` 创建；按规范 `--no-ff` 合并并推送后删除）。
- 设计：新增 `frontend/public/app-icon.svg`（512 网格原创矢量）：深炭圆角底板（#181a20 渐变）+ 橙色（#f26b3a）雷达主环/内环 + 指向右上方的扫描指针 + 金色信号亮点（#ffd166）+ 中央暖白播放三角（#fff7ef）；无文字、无外部资源，16px 仍可辨认；沿用应用深炭/橙色品牌色。
- 资源：Chrome 无头渲染 `app-icon-16/32/48/180/256/512.png`（RGBA、透明边、角像素 alpha=0）；Pillow 生成多帧 `app-icon.ico`（16/24/32/48/64/128/256、32bpp、60,740 字节，7 个 entry 回读一致）。
- 接入：`frontend/index.html` favicon 改 `app-icon.svg` 并加 16/32 PNG 与 180 apple-touch-icon；`AppLayout.vue` 侧栏产品名旁加 36px 图标、`LoginView.vue` 登录页加 52px 图标（保留企业横版 `brand-logo.png`）；`styles.css` 加 `.brand-product`/`.login-product`/`.app-icon` 布局；`desktop.spec` EXE 指定 `icon=frontend/public/app-icon.ico`。
- 验证：`npm.cmd run build` 退出码 0，`frontend/dist` 含 8 个图标资源且 index 引用正确；隔离端口 8777 + 临时数据目录的 Mock 浏览器检查 **15 项全过**（8 个图标资源 200、登录页/侧栏图标 `naturalWidth=512`、企业 Logo 保留、1366×768 与 1440×900 `scrollWidth==clientWidth`、无 console 错误）；全量 `pytest backend\tests -q` → **104 passed, 1 warning**；重新打包 `scripts\build_desktop.ps1 -SkipFrontend` 退出码 0，exe **12,337,722 字节、274 文件、2026-12-30 14:56:09**；PE 资源解析 RT_GROUP_ICON 为 7 帧 16–256/32bpp，逐帧字节数与源 ICO 一致；干净目录 `--version` 退出码 0、`--self-check` 退出码 0（`frozen=true`、前端/Playwright/Chrome 正常）；隔离 exe 浏览器检查 **10 项全过**（favicon 为 `app-icon.svg`、登录/侧栏图标加载、企业 Logo 保留、1366×768 无溢出、无 console/API 错误）。临时目录清理完毕，8765/8777 无监听。
- 边界：未访问目标站；未启动正式服务；未改动打包版数据目录 `%LOCALAPPDATA%\ChanmamaLiveManager` 或项目 `data/`；仅图标/前端/打包配置与文档改动。证据：`work\m644_icon_browser.json`、`work\m644_exe_icon_browser.json`、`work\m644_exe_icon_resource.json`（均已忽略，不提交）；M6-11 仍暂缓。

### 2026-12-31 · M6-45 项目交接文档（6 份，完成）
- 分支：`docs/m6-45-handover-docs`（从 `main` `c9eb8dc` 创建）。
- 范围：按用户指定结构新增 `docs/HANDOVER.md`（交接总览与任务清单）、`docs/DEPLOYMENT_ROLLBACK.md`（部署发布与回滚手册）、`docs/OPERATIONS.md`（运维手册）、`docs/USER_MANUAL.md`（后台与业务使用手册）、`docs/ARCHITECTURE.md`（技术架构与代码导读）、`docs/KNOWN_ISSUES.md`（已知问题与改造待办）；同步 `README.md`（交接文档入口、备份须停服整体复制数据目录含 WAL/SHM）、`AGENTS.md`（交接入口）、`TASK_CHECKLIST.md`（M6-45 增补并勾选）、`docs/CURRENT_STATUS.md` 与 `docs/HANDOFF.md` 顶部历史指路说明。
- 内容依据：实际读取 `backend/run_server.py`、`backend/app/*` 与 `services/*`、`frontend/src/*`、`scripts/*`、`desktop.spec`、`.env.example`、`README.md`、`TASK_CHECKLIST.md` §6.6、`docs/CURRENT_STATUS.md`、`docs/HANDOFF.md`、`docs/VERIFICATION_LOG.md`；明确记录已核对的限制：无正式数据库迁移框架、无在线备份接口、暂停的定时任务“立即执行”当前不校验 enabled、`init_db` 只 create_all、打包版不读 `.env`、数据目录需隔离验收、运行日志仅数据库/控制台等。
- 验证：`.venv\Scripts\python.exe -m pytest backend\tests -q` → **104 passed, 1 warning**（退出码 0，9.76s；测试使用临时目录，不写正式 `data/`）；6 份新文档及 README 本地 Markdown 链接存在性检查全部通过；敏感信息模式扫描（真实手机号、Bearer/Token/Cookie、邮箱、CMM 凭据赋值等）无命中；`git diff --check` 退出码 0；未修改业务代码、数据库、媒体或构建产物；未访问目标站、未启动正式后端、未改动 `data/` 与 `%LOCALAPPDATA%\ChanmamaLiveManager`。
- 结论：M6-45 完成并勾选；文档内容为交接/运维/使用/架构/待办说明，不新增功能；剩余事项见 `docs/KNOWN_ISSUES.md`（M6-11 暂缓、真实抓取当前暂停需用户授权、P0 迁移/在线备份待评估等）。
