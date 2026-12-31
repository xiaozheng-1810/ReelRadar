# 项目交接与当前状态（上下文压缩用）

> 说明（2026-12-31）：本文是 2026-12-30 的批次交接与上下文日志，保留作历史记录；请先读 [交接总览与任务清单](HANDOVER.md)（新交接入口），本文中的分支名、进程与数据快照可能已过期，以 Git 与实际状态为准。

> 快照时间：2026-12-30（M6-44 应用图标完成：原创矢量雷达/播放图标、多尺寸 PNG/ICO，接入 favicon、侧栏、登录页与 exe，并重新打包验证；D1、M6-38、M6-41、M6-42、M6-43、M6-44、D2 已完成；M6-11 暂缓）
> 项目根目录：`D:\Desktop\电商素材拉取项目`
> 当前分支：`feature/m6-44-app-icon`（按规范合并到 `main` 并推送；以 `git log -1` 为准）。
> 当前功能基线：`0ed7379 feat: complete M6-34 dev startup scripts`
> Git 规范：见 `docs/GIT_WORKFLOW.md`（2026-12-28 用户确认）。所有改动走分支（`feature/`、`fix/`、`docs/`、`test/`、`refactor/`、`chore/` + 任务号 + 英文短描述），提交用中文主题 + 中文正文，验证通过后 `--no-ff` 合并到 `main` 并删除分支。
> 当前本机运行状态：**M6-44 收尾时 8765 未监听、无项目后端或打包版 exe 进程**（M6-43 时用户运行过打包版 exe，现已退出）；前端 5173 未运行；无活动任务/定时任务/自动化浏览器进程。**不自动重试、不自动重启或停止用户应用、不访问目标站。** `frontend/dist/index.html` 存在（M6-44 重建，含新图标）；交付 exe `dist\ChanmamaLiveManager\ChanmamaLiveManager.exe` 为 **12,337,722 字节、274 文件（2026-12-30 14:56:09 构建，含 M6-38/M6-41/M6-42/M6-44）**；`desktop.spec` 已指定 `app-icon.ico`；`scripts/build_desktop.ps1` 存在；`outputs/` 不存在。
> **M6-43 真实结果在打包版数据目录 `%LOCALAPPDATA%\ChanmamaLiveManager`（用户当前界面查看的是这套）：** 条件 #1「M6-43 真实抓取 3 条」`{category: 食品饮料}`；任务 #1 `success`（13:38:26–13:39:08，约 42 秒，`risk_detected=false`，`total_items=3`、`downloaded_items=3`）；快照 #1 `top_n=3`、ranked=3、new=3、retained=0、dropped=0、video_downloaded=3、cover_downloaded=3、total_results=4800、search_response_count=2（拟人等待 7.6 秒/9.9 秒）；Video 3 条（3 个不同 platform_video_id，伊利奶粉直播间，无删除）；VideoFile 6 行全部 downloaded（3 MP4 + 3 张 WebP 封面），6 个文件大小与 SHA-256 全部匹配、MP4 `ftyp`/封面 WebP 有效、均在打包版 `media/` 内；回收站 0、定时任务 0；`runtime_options.top_n=10`（仅本次执行临时为 3，已恢复），延迟 5–12 秒；目标站 `logged_in`（会话 mtime 2026-12-30 13:36:22，任务后 updated_at 13:39:08）。备份：`work\packaged_backup_20261230_133748\`（数据库 204,800 字节、目标站会话 23,326 字节）。
> **项目 `data/`（另一套独立开发数据，M6-43 未改媒体）**：条件 1 条「M6-08 食品饮料真实抓取验收」；任务 #1/#2/#4 success、#3 failed（登录过期）、#5/#6 failed（`PAGE_STRUCTURE_CHANGED`，B11 两次尝试）、**#7 failed（M6-43 在项目 `data/` 的首次保存会话失效记录，`TARGET_LOGIN_REQUIRED`、`risk_detected=false`、下载 0、无快照）**；快照 #1/#2/#3（最新 #3 ranked=10、dropped=10、suppressed_deleted_count=0）；Video 20 条（19 活跃 + 1 回收站，**作品 #11 仍软删除、未动**）；VideoFile 44 行（40 条当前 downloaded）；`data/media/` 39 文件 583,837,819 字节；`data/app.db` 335,872 字节，存在 `app.db-wal`/`app.db-shm`（含任务 #7/设置/审计记录，不得手工删除）；`_incoming` 为空；`data/target_session/state.json` 25,021 字节、mtime 2026-12-28 10:08:25、应用状态 `login_required`。两套数据均被 Git 忽略，不得提交/无关删除/混用。
> **当前状态：核心功能（M0～M5、M6-01～M6-10、M6-32～M6-36）完成；平台视频拉取已按用户要求停止，后端未运行。执行范围见 `TASK_CHECKLIST.md` §6.6：**D1 打包 onedir 已通过**；**M6-38 风控识别优化已完成本地验证（`code=180027`/自动化读取提示 → `RISK_CONTROL`、`risk_detected=True`、不自动重试）；M6-41 风控后自动暂停同条件已启用的定时任务（`enabled=False`、`next_run_at=None`），需人工确认后手动启用；D2 打包交付收尾已完成**；**M6-42 真实抓取本地保护闸门已完成**（全局风控冷却默认 120 分钟、两次真实抓取最小间隔默认 60 分钟、每日上限默认 2 次；被拒返回中文提示且不发请求；Mock 不受限）；**M6-43 真实抓取 3 条 + 本地复验已完成**（在用户重新登录的打包版 exe 中仅发起一次：任务 #1 success、3 条视频/3 张封面、快照 #1 ranked=3、无风控，本地页面与 3 条视频播放通过）；**M6-11 真实站删除保护暂缓、不阻塞交付**。完整状态见 [docs/CURRENT_STATUS.md](CURRENT_STATUS.md)。**

### 2026-12-30 M6-44 应用图标设计与接入（完成）
- 设计：`frontend/public/app-icon.svg`（512 网格原创矢量）——深炭圆角底板 + 橙色雷达主环/内环 + 指向右上金色信号点的扫描指针 + 中央暖白播放三角；无文字、不依赖外部资源，沿用主色 `#f26b3a` / 深炭 `#181a20` 系列。
- 资源与接入：渲染 `app-icon-16/32/48/180/256/512.png`（RGBA 透明边）与 7 帧 `app-icon.ico`（16/24/32/48/64/128/256，60,740 字节）；`frontend/index.html` 使用 `app-icon.svg` favicon + 16/32 PNG + 180 apple-touch-icon；`AppLayout.vue` 侧栏产品名旁 36px 图标、`LoginView.vue` 登录页 52px 图标（企业横版 `brand-logo.png` 保留）；`styles.css` 添加 `.brand-product`/`.login-product`/`.app-icon`；`desktop.spec` 的 EXE 指定 `icon=frontend/public/app-icon.ico`。
- 验证：`npm.cmd run build` 退出码 0（dist 含全部 8 个图标文件，index 引用正确）；隔离端口 8777 + 临时数据目录的 Mock 浏览器检查 **15 项全过**（图标 URL 200、登录/侧栏图标加载、企业 Logo 保留、1366×768/1440×900 无横向溢出、无 console 错误）；全量后端 `pytest backend\tests -q` → **104 passed, 1 warning**；重新打包 `scripts\build_desktop.ps1 -SkipFrontend` 退出码 0，exe 12,337,722 字节、274 文件（2026-12-30 14:56:09）；PE 资源解析确认 RT_GROUP_ICON 含 7 帧 16–256/32bpp 且逐帧字节数与源 ICO 一致；干净目录 `--version`/`--self-check` 退出码 0（`frozen=true`、前端/Playwright/Chrome 正常）；隔离 exe 浏览器检查 **10 项全过**（favicon 新图标、登录/侧栏图标加载、企业 Logo 保留、1366×768 无溢出、无 console/API 错误）。
- 边界：临时目录已清理，8765/8777 无监听；未访问目标站，未启动正式服务，未改动 `%LOCALAPPDATA%\ChanmamaLiveManager` 或项目 `data/`；本次只改图标/前端/打包配置与文档，不改业务代码。M6-11 真实站删除保护仍暂缓、未执行。

### 2026-12-30 M6-43 真实抓取 3 条与本地复验（已完成）
- 用户明确授权“上号拉3条视频 然后你本地测试测试功能?”后，先备份正式库（`work/real_crawl_backup_20261230_132218/`，SQLite 完整性 `ok`）并核对基线：20 条 Video（19 活跃 + 1 回收站）、3 个快照、6 个历史任务、无定时任务；`.env` 中目标站账号/密码为空。
- 正式后端按当次授权临时启动并禁用调度器；`top_n=3`、延迟 5–12 秒，对条件 #1 **仅发起一次**抓取，HTTP 200、任务 #7 入队；随后在打开目标筛选页阶段失败：`TARGET_LOGIN_REQUIRED`、`risk_detected=false`、`downloaded_items=0`、无快照，提示去「系统设置」重新登录。**未自动重试**；已恢复 `top_n=10`；目标站会话文件未改写，应用状态为 `login_required`；正式数据未新增视频/媒体。
- 本地复验：全量后端 `pytest backend\tests -q` → **104 passed, 1 warning**（退出码 0）；正式环境只读浏览器复验通过（任务 #7 登录失效中文提示、设置页闸门暂停并显示 top_n=10、快照 #3、19 条作品、1 条回收站、既有视频播放 `readyState=4`、无 console/API 错误）；隔离端口 8776 + 临时数据目录的 Mock E2E **38 项全部通过**（注册登录、Mock 保护 409、创建条件、3 条抓取入库、9 条视频/3 个快照、9 MP4 + 9 封面、软删除/回收站/恢复、定时任务、导出、浏览器登录与视频播放；无 console/API 错误），临时目录和 8776 进程已清理。
- 后续（用户在**打包版 exe** 中重新登录目标站）：识别到用户界面使用的是 `%LOCALAPPDATA%\ChanmamaLiveManager`（13:36:22 保存 `logged_in` 会话），项目 `data/` 的旧会话未被改写。先备份打包版数据库/会话（`work\packaged_backup_20261230_133748\`，完整性 `ok`）。在打包版内创建条件 #1、`top_n=3`、仅发起一次任务 #1（13:38:26–13:39:08，约 42 秒）：`success`、`risk_detected=false`、2 次列表响应、拟人等待 7.6 秒/9.9 秒；快照 #1 ranked=3、new=3、video_downloaded=3、cover_downloaded=3；3 个不同 `platform_video_id`，6 个媒体文件（3 MP4 + 3 WebP）大小/SHA-256 匹配、`ftyp`/WebP 有效、均位于打包版 `media/` 内；`top_n` 恢复 10。打包版页面（工作台/条件/任务 #1 详情含快照与等待日志/榜单/作品库 3 条/回收站为空/定时任务为空/设置）与 3 条视频实际播放（`readyState=4`、时长约 48.8/36.5/31.0 秒、尺寸 720×1280/540×960/720×1280）全部通过，无 console/page/API 错误。
- 结论：**M6-43 已完成并勾选**；未访问真实站做任何额外请求（除该唯一一次抓取），未执行 M6-11 真实站删除保护验收；项目 `data/` 仍保持 20 条/3 快照/作品 #11 不动，打包版为当前用户真实数据（3 条视频/快照 #1）。分支 `docs/m6-43-three-video-live-smoke` 记录已合并到 `main`。

### 2026-12-30 M6-42 真实抓取本地保护闸门（完成）
- 用户确认“可以比现在的强就行 开工吧”，按已讨论默认参数实施：全局风控冷却 120 分钟、两次真实抓取最小间隔 60 分钟、每日真实抓取上限 2 次（按本地自然日）。
- 实现：新增 `backend/app/services/crawl_gate.py`（`evaluate_crawl_gate`/`check_real_crawl_gate`）；接入手动立即抓取、重试、定时立即执行（返回 HTTP 429 + 中文 message/code）、调度器到期入队（冷却期暂缓并推迟 `next_run_at`，不自动入队）、任务执行前兜底（写入 `error_code` 与中文原因，不启动浏览器）；`config.py` 新增 `CMM_RISK_COOLDOWN_MINUTES`/`CMM_REAL_CRAWL_MIN_INTERVAL_MINUTES`/`CMM_REAL_CRAWL_DAILY_LIMIT`；Mock 模式不受限；`/api/settings` 返回 `crawl_gate` 供设置页展示；`.env.example` 与 README 同步。
- 测试：新增 `backend/tests/test_crawl_gate.py`（7 项）与 `backend/tests/test_crawl_gate_api.py`（3 项）；`conftest.py` 测试会话默认将三项限制设为 0，避免既有队列/调度用例被限流干扰；全量后端 `pytest backend\tests -q` → **104 passed, 1 warning**（退出码 0）；前端 `npm.cmd run build` 退出码 0。未访问目标站、未改正式 `data/`。

### 2026-12-30 D2 打包交付收尾（完成）
- 分支 `chore/d2-delivery-wrapup`。重新执行 `scripts\build_desktop.ps1 -CheckOnly` 与 `scripts\build_desktop.ps1 -SkipFrontend`（均退出码 0），生成新 exe `dist\ChanmamaLiveManager\ChanmamaLiveManager.exe`（12,328,725 字节，2026-12-30 10:07:35，晚于 M6-41 源码；onedir 266 文件约 158.6 MB）。
- 只读检查 PyInstaller 归档：包内 `app.services.crawler`/`target_login` 含 `180027` 与“平台检测到自动化读取”，`app.services.jobs` 含“已暂停该条件关联的定时任务”，确认新 exe 包含 M6-38/M6-41 修复。
- 干净目录 `%TEMP%\cmm_d2_clean_check` 冒烟：`--version` 退出码 0、`--self-check` 退出码 0（`frozen=true`、前端资源/Playwright 驱动/Chrome 启动均正常）；隔离数据目录下 `CMM_MOCK_CRAWL=1` 启动后 `/api/health` 返回 `ok=true`、`mock_crawl=true`、`frontend_built=true`，随后进程停止、8765 无监听。临时目录已清理。
- `dist\ChanmamaLiveManager\` 无 `data/`、`app.db`、`.env`、会话、日志或媒体；根目录 `README.md` 更新为最小可用说明，引用路径均存在、无敏感词。交付路径：`dist\ChanmamaLiveManager\` 与 `README.md`；不要求新建 `outputs/`。
- 沿用全量后端 pytest 93 passed（2026-12-30，含 M6-38/M6-41 回归）；未访问目标站、未启动正式后端、未改正式 `data/`。

### 2026-12-30 补齐 M6-41：风控后暂停关联定时任务
- 用户追问“有没有忽略掉很重要的必要功能”，排查发现：风控失败只把该任务标为 `failed/risk_detected=True`，但同一条件关联的 `ScheduledTask.enabled` 仍为 `true`，下一周期调度器会自动再次入队抓取，违反“风控后不自动重试”红线。
- 实现：`backend/app/services/jobs.py` 新增 `_pause_risk_schedules`，`RiskControl` 分支暂停同条件（`condition_id`）下所有 `enabled=True` 的定时任务，置 `enabled=False`、`next_run_at=None`；在任务失败信息中追加“已暂停该条件关联的定时任务（N 个），需人工确认后手动启用”；其他条件的定时任务不受影响。手动重试仍需 `confirm_risk=true`，定时任务需人工在页面手动重新启用。
- 测试：`backend/tests/test_jobs.py` 新增 `test_risk_control_pauses_enabled_schedules_for_same_condition`（同条件定时任务被暂停、其他条件不受影响、再次 tick 不自动入队）。`.venv\Scripts\python.exe -m pytest backend\tests -q` → **93 passed, 1 warning**（退出码 0）。
- 边界：未访问目标站、未重启正式后端、未改正式 `data/`；不涉及前端改动。分支 `fix/m6-41-pause-schedules-on-risk`。

### 2026-12-30 恢复并完成 M6-38 风控识别优化
- 用户反馈“前天就被风控识别了，风控优化还是做吧”，并再次要求压缩冗杂开发工作。
- 实现：`backend/app/services/crawler.py` 识别 `/v1/live/search` 的 `code=180027` 及“自动化读取/批量读取/批量或自动化/数据抓取行为”类提示 → 写 `_risk_signal` 并在关键等待点抛 `RiskControl`（中文提示“平台检测到自动化读取，任务已停止，未自动重试，请人工确认”）；`backend/app/services/target_login.py` 在登录/结构探测阶段同步识别 180027/403/429 风控，不保存会话。任务层沿用现有 `RiskControl` → `risk_detected=True`、不自动重试。
- 测试：`backend/tests/test_crawler.py` 新增 180027 与自动化提示两条回归；`backend/tests/test_target_login.py` 新增登录后 180027 不保存会话一条回归。`.venv\Scripts\python.exe -m pytest backend\tests -q` → **92 passed, 1 warning**（退出码 0）；`git diff --check` 退出码 0。
- 边界：未访问目标站、未重启正式后端、未改正式 `data/`；不涉及前端改动。分支 `fix/m6-38-risk-180027-detection`。

### 2026-12-30 再次压缩交付范围（M6-40）
- 用户要求“后续的工作还是太冗杂了 能减少的再压缩减少一点”。
- 最终范围：**D1 已完成；唯一必做项 D2 打包交付收尾（原 D2 本地验收与安全检查 + D3 一份 README 与交付整理合并）**。D3 并入 D2，不再单列执行。
- D2 收尾只做三件事：① 复用现有自动化验证（pytest 已覆盖 429 风控停止、未登录 401 等红线；无代码变更不重跑，有变更只跑相关测试；不再新增 429/验证码/权限不足 Mock 专项、日志哨兵专项、凭据扫描专项）；② 根目录一份最小可用 README（打包版/开发启动二选一、数据目录与 `app.db`+`media/` 备份、打包命令、风控与数据红线、故障排查入口）；③ 确认交付目录 `dist\ChanmamaLiveManager\` 存在且不含 `data/`、`app.db`、`.env`、会话、日志、媒体；不要求新建 `outputs/`。
- 当时的结论是 M6-38 移出本次交付范围、不做；**2026-12-30 用户随后要求恢复并已完成（见上方 M6-38 记录）**。M6-11 真实站删除保护保持暂缓、不阻塞交付；不访问目标站、不重启正式后端、不改正式 `data/`。
- 改动：仅文档（`TASK_CHECKLIST.md` §6.6 与旧编号标注、`AGENTS.md`、`docs/CURRENT_STATUS.md`、`docs/HANDOFF.md`、`docs/M6_EXECUTION_PLAN.md`、`docs/VERIFICATION_LOG.md`）；无业务代码/数据变更。

### 2026-12-28 D1 打包 Windows onedir 程序（通过）
```text
批次：D1（并入 M6-18～M6-23）
结果：通过
分支：chore/d1-windows-onedir（从 main fdbc97f 创建；按规范提交、推送、--no-ff 合并 main 并删除）
改动：
  - desktop.spec：入口 backend/run_server.py；frontend/dist -> frontend_dist；收集 playwright/uvicorn 隐藏导入；onedir + console
  - scripts/build_desktop.ps1：UTF-8 BOM；支持 -SkipFrontend / -CheckOnly；执行 PyInstaller --noconfirm --clean
  - backend/run_server.py：--version、--self-check（只检查本地资源/Playwright 驱动/系统 Chrome about:blank，不访问目标站）；Mock 模式提示并禁用调度
  - 显式本地 Mock 模式 CMM_MOCK_CRAWL=1 + CMM_MOCK_MEDIA_DIR（mock_video.mp4 + mock_cover.png）：不启动 Playwright、不访问目标站、不读取/写入目标站会话；Mock 下目标站登录/清除会话/结构探测返回 409；走原 persist_crawl_result/archive_file 入库
  - frozen 模式不读取 .env；默认数据目录 %LOCALAPPDATA%\ChanmamaLiveManager
  - 新增测试 backend/tests/test_mock_mode.py（5 项）、backend/tests/test_desktop_entry.py（1 项）
验证：
  - .venv\Scripts\python.exe -m pytest backend\tests -q -> 89 passed, 1 warning, 退出码 0
  - npm.cmd run build -> 退出码 0
  - powershell -ExecutionPolicy Bypass -File scripts\build_desktop.ps1 -SkipFrontend -> 退出码 0
  - dist\ChanmamaLiveManager\ChanmamaLiveManager.exe 12,326,458 字节；223 文件约 149 MB；含 _internal\frontend_dist\index.html、_internal\playwright\driver\node.exe 与 package\cli.js；无 data/、app.db、.env、日志、会话或 MP4
  - 复制到无源码 %TEMP%\cmm_d1_clean_check：--version 退出码 0；--self-check 退出码 0（frozen=true、data_dir=%LOCALAPPDATA%\ChanmamaLiveManager、static_dir=_internal\frontend_dist、系统 Chrome 159.0.8154.113、Playwright 驱动与 Chrome 启动成功）
  - exe 启动（CMM_MOCK_CRAWL=1）-> /api/health ok=true、mock_crawl=true；自动打开 http://127.0.0.1:8765/；未登录 dashboard/settings/media 均 401；注册 200；目标站登录与结构探测 409
  - Mock 抓取任务 #1 success、快照 #1：3 条 mock-local- 作品、6 条 downloaded 文件、search_response_count=0、无目标站会话；media 实际落盘（135,651 字节 MP4 ftyp / 27,417 字节 PNG）
  - 系统 Chrome 打开 exe 前端：工作台/榜单/作品库显示 Mock 数据；详情本地视频播放 readyState=4、currentTime≈1.78s、360x640、error=null；console_errors=[]、bad_api_responses=[]；仪表盘显示“本地 Mock 模式”
证据：work\d1_e2e_result.json（已脱敏会话令牌）、work\d1_e2e_library.png；临时目录与本次 %LOCALAPPDATA% 测试数据已清理
正式 data/：只读核对未变（20 Video=19 活动+作品 #11 回收站；快照 #1/#2/#3；VideoFile 44；media 39 文件 583,837,819 字节；state.json 25,021 字节未动）
下一批：D2 本地验收与安全检查（不碰平台）；D3 一份 README；M6-38 本地可选待用户指定
风险/需要用户：未访问真实目标站；M6-11 真实站删除保护仍暂缓（该行为 D1 时点记录，D2 已于 2026-12-30 完成，见顶部状态）
```

### 2026-12-28 当前工作状态记录（M6-39）
- 核对：`main` = `origin/main` = `522a1cd`；工作区干净；8765/5173 无监听、无自动化浏览器；无活动抓取任务与定时任务。
- 数据只读复核：20 Video（19 活动 + #11 回收站）、快照 #1/#2/#3、44 VideoFile、media 39 文件 583,837,819 字节；无 `desktop.spec`、无 `dist/`、无 `outputs/`；`frontend/dist/index.html` 存在；README 仅 29 行。
- 新增 `docs/CURRENT_STATUS.md` 汇总状态、数据、构建产物、未完成项（D1/D2/D3 + M6-38 + 暂缓的 M6-11）与阻塞；本文件同步头部状态与过时数据说明。**未勾选新任务、未改代码、未访问目标站。**
- 分支：`docs/m6-39-record-current-status`，按 Git 规范提交、推送、`--no-ff` 合并到 `main` 后删除。

### 2026-12-28 用户确认精简交付范围
```text
批次：M6-37 精简交付范围（文档/治理）
结果：通过（范围已确认并入库）
分支：docs/m6-37-simplify-delivery-scope（待 --no-ff 合并 main、推送并删除）
改动：TASK_CHECKLIST.md 新增 §6.6 与 D1～D3；旧 M6-11～M6-31 逐项标注并入/省略/暂缓；保留全部历史勾选；新增本地可选 M6-38（180027 识别）；同步 HANDOFF / M6_EXECUTION_PLAN / VERIFICATION_LOG / AGENTS
新范围：
  D1 打包 Windows onedir 程序（spec、Playwright 导入、构建、干净目录启动、LOCALAPPDATA 写入、exe 内 Mock 入库与播放；不碰平台）
  D2 本地验收与安全检查（Mock 429/验证码/权限不足、凭据扫描、日志哨兵、未登录 401 复核、交付目录检查；不碰平台）
  D3 一份 README 与交付整理（README 合为一篇，含使用/配置/打包/备份/风控；不碰平台）
省略：M6-24 onefile；旧 M6-25～M6-31 六篇拆分文档；最终验收 14 项逐条复盘
暂缓：M6-11 真实站删除保护（用户已要求停止平台拉取；平台曾返回 code=180027 自动化读取提示）
不做：不重启后端、不访问目标站、不恢复作品 #11；不把 Mock/单元测试冒充真实验收
验证：仅文档改动，git diff 复核；提交/合并/推送记录可查
下一批：D1（或用户指定的 D2/D3；M6-38 本地识别修复待用户决定）
风险/需要用户：平台前次返回 180027；真实站相关验收暂停；平台是否允许继续由用户评估
```

### 2026-12-28 B10 / M6-10 二次抓取通过交接
```text
批次：B10 / M6-10
结果：通过
分支：`docs/m6-10-second-crawl-verify`（已按规范 `--no-ff` 合并到 `main` 并删除）
改动：无业务代码改动；work/b10_second_crawl.py、work/b10_verify_result.py、work/b10_file_links.py、work/b10_ranking_detail.py、work/b10_final_state.py 为 Git 忽略验收脚本；更新 TASK_CHECKLIST / VERIFICATION_LOG / HANDOFF
验证：.venv\Scripts\python.exe work\b10_second_crawl.py → 退出码 0；任务 #4 success，159.3 秒，top_n=10；快照 #3 previous_snapshot_id=2、new 10 / retained 0 / dropped 10 / moved_up 0 / moved_down 0 / video_downloaded 10 / cover_downloaded 10 / total_results 4800 / search_response_count 2；无风控；9 次拟人等待 5.5–11.3 秒
证据：Video 20 条、distinct platform_video_id 20、无重复、无 unknown_、无 deleted_at；快照 #3 20 条 RankingItem（10 new + 10 dropped 保留 previous_rank 1–10）；/api/ranking latest snapshot #3；当前 40 条文件 downloaded 且 44 条记录无缺失；media 39 文件 583,837,819 字节；pytest test_library.py 6 passed, 1 警告
说明：本次前 10 名全部换新，真实数据没有 retained/排名升降样本；该代码分支由 test_library 的 6 项测试覆盖，未将测试结果冒充真实结果
下一批：B11 / M6-11 删除保护验收（必须等用户明确要求后再开始）
风险/需要用户：目标站会话 2026-12-28 09:47:26 更新并 verified logged_in；每次真实抓取仍只能人工发起一次，遇 403/429/验证码/登录失效/改版立即停止且不自动重试
```

### 2026-12-28 Git 规范落地交接
```text
批次：M6-36 Git 分支与提交规范
结果：通过
改动：新增 docs/GIT_WORKFLOW.md；AGENTS.md、DEVELOPMENT_CONSTITUTION.md、docs/HANDOFF.md 同步引用；TASK_CHECKLIST.md 新增 M6-36
验证：规范分支 docs/m6-36-git-workflow-convention 的提交、--no-ff 合并与删除记录；工作区干净
下一批：B10 / M6-10（分支 docs/m6-10-second-crawl-verify）
风险/需要用户：无（用户已确认并完成重新登录）
```

### 2026-12-28 B10 / M6-10 首次尝试阻塞交接（历史记录，登录已恢复）
```text
批次：B10 / M6-10
结果：阻塞（未通过）
改动：无业务代码改动；验收驱动 work/b10_second_crawl.py、基线 work/b10_before.json、核对脚本 work/b10_verify_failure.py（均 Git 忽略）
验证：.venv\Scripts\python.exe work\b10_second_crawl.py → 退出码 1；唯一一次 POST /api/conditions/1/crawl → 任务 #3，6.1 秒后 failed，error_code=TARGET_LOGIN_REQUIRED，risk_detected=false
证据：快照仍为 #1/#2；Videos 仍 10；当前 video/cover 各 10 downloaded；无活动任务；data/media 20 文件 437,977,720 字节未变
下一批：不能进入 B11；需用户先在应用可见登录窗口重新登录目标站，再人工重试 M6-10 一次并对比快照 #2
风险/需要用户：当时目标站会话已失效；用户已于 2026-12-28 09:37 重新登录，状态 `logged_in`；禁止自动重试，重试需人工发起一次
```

### 2026-12-28 工作状态记录（未改代码、未执行新验证）
- 检出：记录开始时 `main` = `origin/main` = `fe502e3`（B09 完成时）；本轮提交后 `main` 与 `origin/main` 同步（以 `git log -1` 为准），工作区干净；无 stash、无本地标签。
- 服务：8765 无监听、无项目 python/node 进程（此前 2026-12-25 的后端 PID 20812 已不存在）；如需试用请重新执行 `scripts\start_backend.ps1`。
- 数据：`data/app.db`（270,336 字节，另有 wal/shm）仍有 1 个本地用户、1 个条件、2 个 success 任务/快照、10 个 Video、20 条当前 downloaded VideoFile；B09 已做只读验收（10/10 SHA-256 与大小一致、MP4 ftyp/moov/mdat、Chrome 可播放 10/10、封面可显示 10/10），本次未重跑。
- 代码门禁沿用 2026-12-25 结果：全量 pytest **83 passed, 1 warning**；前端 build 已通过（dist 25 文件、无 .map）；本次未重跑。
- 仍缺：B11～B31 与最终验收 14 项（见第 8、9 节）；M6-36 Git 规范已完成。M6-06 曾因游客页误判一度勾选，已由 `214f414` 修复（`target_login._verify_target` 拒绝游客页/`/login`/`180200 权限不足`），用户重新在应用可见登录窗口完成真实登录后于 `0c5a454` 正式通过。
- 本轮仅更新本文件的状态记录，不勾选任何新任务。

### 最新已通过批次交接（2026-12-25）
```text
批次：B09 / M6-09
结果：通过
改动：无业务代码改动；只读验收脚本 work/b09_*.py（Git 忽略）；更新 TASK_CHECKLIST / VERIFICATION_LOG / HANDOFF
验证：work/b09_file_check2.py → 10/10 视频 + 10/10 封面大小与流式 SHA-256 一致、MP4 box 含 ftyp/moov/mdat；work/b09_playback.py → 10/10 浏览器可播放、10/10 封面可显示；work/b09_api_detail.py → 10 条详情字段完整
证据：视频合计 437,647,831 字节、封面 329,889 字节；readyState=4、currentTime≈3s、画面非零；failed_items=[]（B08 无失败项）
下一批：B10 / M6-10 二次抓取验收（同条件「M6-08 食品饮料真实抓取验收」再抓一次 top_n=10，对比快照 #2）
风险/需要用户：真实抓取会再次访问目标站并写入正式 data/；每批只做一次，遇到 403/429、验证码、登录失效或页面改版立即停止，不自动重试
```

---

## 1. 当前任务进度

`TASK_CHECKLIST.md` 是唯一任务状态来源：

| 阶段 | 内容 | 完成 | 待办 |
|---|---|---:|---:|
| M0 | 规划冻结与开发前检查 | 10 | 0 |
| M1 | 后端基础、认证与条件管理 | 24 | 0 |
| M2 | 浏览器登录与抓取器 | 42 | 0 |
| M3 | 本地作品库、判重与快照差异 | 24 | 0 |
| M4 | 任务队列、日志、异常与定时调度 | 18 | 0 |
| M5 | Vue 管理端 | 47 | 0 |
| M6 | 集成测试、真实验收与 Windows 打包 | 15 | 21 |
| **阶段合计** | M0～M6 编号任务 | **180** | **21** |
| 最终验收清单 | 交付前最终验收（独立于阶段任务） | 0 | 14 |
| **总计** | 阶段任务 + 最终验收清单 | **180** | **35** |

### 已完成提交（早期基线）

```text
6d0c971 feat: add batch delivery workflow skill
0ed7379 feat: complete M6-34 dev startup scripts
4384dff feat: complete M6-33 project logo and status record
fdd99d0 feat: complete M6-32 brand and sidebar polish
66ff87e feat: complete M5 Vue operations dashboard
d6c94cd feat: complete M4 job queue logs and scheduler
f8daa1d feat: complete M3 local library dedup and snapshot diff
1aa8c37 feat: complete M2 browser login and crawler
f70ee4a feat: complete M1 backend foundation and condition management
637102b chore: complete pre-development preparation
d4488c7 chore: initialize project governance and backend skeleton
```

### M6-01～M6-09 提交（2026-12-25，已推送）

```text
fe502e3 docs: complete M6-09 media file verification
140c15d docs: complete M6-08 real single-condition crawl verification
d193a42 feat: persist search response count in snapshot summary
8816154 docs: complete M6-07 schema probe verification
0c5a454 docs: confirm M6-06 real login after verification fix
214f414 fix: reject guest target pages as logged-in sessions
227c8ae docs: complete M6-06 real target login verification
a13e0bc docs: sync M6 handoff pointers after B05
58e7928 docs: complete M6-05 local service smoke verification
d28d52f docs: complete M6-04 frontend build verification
adf4073 test: complete M6-03 Mock crawl integration coverage
743e99e test: complete M6-02 API smoke coverage
c331a92 test: expand API auth boundary and dashboard smoke coverage
3b75cb5 docs: complete M6-01 backend test verification
```

---

## 2. 恢复开发前必须读取

按以下顺序读取：

1. `AGENTS.md`
2. `DEVELOPMENT_CONSTITUTION.md`
3. `TASK_CHECKLIST.md` 的 **M6** 部分
4. `skills/cmm-feature-delivery/SKILL.md`
5. `skills/cmm-api-contract/SKILL.md`
6. `skills/cmm-ops-frontend/SKILL.md`
7. `skills/cmm-safety-review/SKILL.md`
8. `skills/cmm-test-release/SKILL.md`
9. `docs/VERIFICATION_LOG.md`
10. `docs/CURRENT_STATUS.md`（当前工作状态与未完成工作）
10. 本文件

---

## 3. 当前代码结构

### 后端

```text
backend/
├─ app/
│  ├─ config.py                 # 环境配置、数据目录校验、Chrome 探测
│  ├─ database.py               # SQLite WAL、外键、活动条件指纹唯一索引
│  ├─ models.py                 # 用户、会话、条件、任务、快照、视频、文件、历史、调度、日志
│  ├─ schemas.py                # Pydantic 请求模型
│  ├─ security.py               # PBKDF2 密码、opaque 会话 token
│  ├─ deps.py                   # Bearer/Cookie/媒体 token 认证
│  ├─ api_auth.py               # 注册/登录/退出/me
│  ├─ api_core.py               # 工作台、结构感知、目标站状态、设置、审计
│  ├─ api_manage.py             # 条件、任务、榜单、作品库、导出、媒体、定时任务
│  ├─ main.py                   # FastAPI 启动、SPA 静态服务、调度生命周期
│  └─ services/
│     ├─ crawler.py             # Playwright 抓取、筛选感知、媒体捕获/分段下载、风控停止
│     ├─ filters.py             # 条件规范化、指纹、默认结构、探测合并
│     ├─ target_login.py        # 目标站登录窗口/环境变量自动填充
│     ├─ jobs.py                # 单 Worker 队列、取消、重试、日志、错误码
│     ├─ scheduler.py           # 定时任务到期入队、占用处理、可注入时间
│     ├─ library.py             # 快照差异、视频/文件判重、归档、彻底删除
│     ├─ runtime.py             # 运行时选项、目标站状态、审计
│     └─ serializers.py         # API 序列化
├─ tests/                       # 71 个后端测试
├─ requirements.txt
└─ run_server.py
```

### 前端

```text
frontend/
├─ src/
│  ├─ api.js                    # fetch 封装、401、超时、下载、媒体 token
│  ├─ auth.js                   # 登录态
│  ├─ router.js                 # 路由与认证守卫
│  ├─ styles.css                # 设计系统与响应式样式
│  ├─ components/               # 布局、Toast、确认框、抽屉、分页、状态、视频卡
│  └─ views/
│     ├─ LoginView.vue
│     ├─ DashboardView.vue
│     ├─ ConditionsView.vue
│     ├─ RankingView.vue
│     ├─ JobsView.vue
│     ├─ LibraryView.vue
│     ├─ SchedulesView.vue
│     ├─ SettingsView.vue
│     └─ NotFoundView.vue
├─ public/brand-logo.png        # 品牌 Logo 资源（M6-33）
├─ package.json
├─ package-lock.json
└─ vite.config.js
```

---

## 4. 已验证的功能与证据

### 自动门禁

最近可复核验证（截至 2026-12-28）：

```text
后端：83 passed, 1 warning（2026-12-25 B06 登录校验修复后全量；M6-01 时为 71 passed）
前端：npm run build 成功（2026-12-25 M6-04，npm.cmd ci 37 packages 0 vulnerabilities + build 2.10s；dist 25 文件无 .map）
M6-05：隔离 CMM_DATA_DIR + 8891 端口，Playwright 浏览器冒烟 smoke_ok=true、errors=[]、bad_responses=[]
M6-06：真实目标站登录（修复游客页误判后由用户在应用可见登录窗口完成）；M6-07：真实结构探测 200，版本 2026.12.25-0841
M6-08：真实抓取 top_n=2 success 62.3s；top_n=10 success 203.3s（10 ranked，video/cover 各 10 成功，无风控）
M6-09：只读文件验收 10/10 可播放、10/10 封面可显示、SHA-256 与大小一致
M6-10：二次抓取 top_n=10 success 159.3s（快照 #3：new 10 / retained 0 / dropped 10，video/cover 各 10 成功，无风控；Video 20 条无重复）
```

构建结果：

- Vite 构建 1601 个模块（M6-33）。
- `frontend/dist` 无 `.map` 文件。
- 前端依赖安装 0 个漏洞。
- 图标依赖 `lucide-vue-next@0.468.0` 有弃用提示，但当前构建和运行正常。

### 真实目标站受控验证（M2）

- 环境变量登录：真实受控登录返回 `logged_in`。
- 真实 2 条抓取：2/2 视频、2/2 封面成功。
- 真实前 10 条抓取：10/10 抖音 ID、10/10 MP4、10/10 封面成功。
- 前 10 条耗时约 224.4 秒。
- 列表响应 2 次，未触发风控。
- 视频合计 321,111,731 字节，封面合计 257,188 字节。
- 临时媒体已清理；真实会话不进入 Git。
- 真实结构感知：5 种搜索方式、4 个热门筛选、29 个品类、4 个素材形式、3 种账号类型、7 个时间范围、7 个排序项、16 个弹层筛选项；11 个已支持、5 个待适配。

### 浏览器冒烟（M5）

使用临时 `CMM_DATA_DIR` + Mock 快照完成：

```text
smoke_ok=true
errors=[]
bad_responses=[]
```

覆盖流程：

- 注册 → 登录
- 创建筛选条件
- 生成 Mock 前十快照
- 工作台
- 榜单与作品详情
- 作品库删除
- 回收站恢复
- 任务中心
- 新建定时任务
- 保存系统设置

响应式检查：

- 1366×768
- 1440×900
- 1920×1080
- 8 条主路由均无横向溢出

截图位于被 Git 忽略的 `work/m5_*.png`。

---

## 5. 本机运行状态与敏感文件

以下均已被 `.gitignore` 忽略，**不要提交到 Git**：

- `.venv/`：项目 Python 虚拟环境，依赖已安装。
- `frontend/node_modules/`：前端依赖。
- `frontend/dist/`：已构建前端，M6 打包时作为静态资源。
- `.env`：从 `.env.example` 复制的空白模板；真实凭据未写入（`CMM_TARGET_PHONE`/`CMM_TARGET_PASSWORD` 为空）。
- `data/app.db`（含 `-wal`/`-shm`）：本机 SQLite 数据库，现有 B08/B10 真实数据（20 个作品、3 个快照）。
- `data/target_session/state.json`：本机目标站会话；属于敏感本地数据。用户已于 2026-12-28 09:37 重新登录，B10 任务 #4 结束时应用状态为 `logged_in`（09:47:26 再次更新）。
- `data/media/`：B08/B09/B10 真实媒体（39 个文件，583,837,819 字节）；`_incoming` 为空。
- `work/`：探测、冒烟脚本、验收脚本与截图，全部为中间文件。
- `.agents/skills`：项目内技能入口（指向 `skills/`）。

当前没有真实手机号、密码、Cookie、Token 被写入源代码、README、测试、验证记录或 Git 跟踪文件。

**2026-12-28 D1 检查**：后端 `127.0.0.1:8765` 已停止（无监听、无项目后端进程）；D1 的 exe 验证进程已退出；无自动化浏览器；`frontend/dist/index.html` 与 `dist/ChanmamaLiveManager/ChanmamaLiveManager.exe` 存在。需要试用时同一终端运行 `powershell -ExecutionPolicy Bypass -File scripts\start_backend.ps1`；后端托管 `frontend/dist`，不需要 Vite。此前 M6-34 的隔离冒烟端口 8876/5174、临时数据目录与测试进程树均已停止并清理；`data/`、`.env`、`work/` 均不进入 Git。

---

## 6. 已知警告与风险

1. **Starlette TestClient 警告**：当前测试使用 `httpx` 与 TestClient，出现 1 条弃用警告；不影响 83 项测试通过。
2. **图标包弃用警告**：`npm install` 提示 `lucide-vue-next@0.468.0` 已弃用，建议后续迁移到 `@lucide/vue`，但不阻塞当前构建。
3. **目标站页面可能改版**：抓取器依赖当前 DOM 选择器与 CDN 请求行为；页面变化后会触发 `PAGE_STRUCTURE_CHANGED`，需要重新结构感知和更新选择器。
4. **目标站会话可能过期**：`data/target_session/state.json` 仅用于本机恢复；2026-12-28 09:37 用户重新登录后有效，B10 任务 #4 结束时再次确认 `logged_in`；过期时在系统设置打开登录窗口，或用环境变量配置目标站凭据。
5. **D1 打包已验证，真实站验收仍未做**：PyInstaller onedir、Playwright 隐藏导入、无源码目录启动、`%LOCALAPPDATA%` 数据写入和 exe 内 Mock 入库/播放已于 2026-12-28 通过；`outputs/` 仍不存在；真实目标站访问与 M6-11 删除保护未做。
6. **沙箱内 TestClient 测试会挂起（2026-12-25）**：沙箱内运行 pytest 时，Windows asyncio 本地 socketpair 会在 TestClient 启动阶段阻塞；在获准的非沙箱环境重跑后 B01 全部通过。后续遇到相同堆栈应在非沙箱环境复验（当前会话为 danger-full-access，无需审批）。
7. **精简后剩余工作**：D1 已完成；D2（风控停止 Mock 验收、凭据扫描、日志脱敏、未登录权限复核、交付清理）与 D3（一份 README）待做；M6-38 本地可选；M6-11 真实站删除保护暂缓。最终验收 14 项不再逐条复盘。
8. **guest 登录误判修复已提交**：`214f414` 修复 `target_login._verify_target`；不要在未真实验证登录态时把状态标为 logged_in。
9. **真实数据仍在正式 data/**：B08/B10 共 20 个作品与媒体是后续 B11 的测试对象，不要删除或提交；交付前按 M6-15/M6-31 另行清理。

---

## 7. 恢复开发命令

```powershell
cd D:\Desktop\电商素材拉取项目

# 完整门禁（后端 pytest + 前端 build）
powershell -ExecutionPolicy Bypass -File scripts\run_checks.ps1

# 仅后端
.venv\Scripts\python.exe -m pytest backend\tests -q

# 仅前端
cd frontend
npm install
npm run build

# 启动本地服务（构建后打开 http://127.0.0.1:8765/）
cd D:\Desktop\电商素材拉取项目
powershell -ExecutionPolicy Bypass -File scripts\start_backend.ps1

# 另一个终端启动前端开发服务器（默认 5173）
powershell -ExecutionPolicy Bypass -File scripts\start_frontend.ps1
```

---

## 8. 精简后的下一步执行顺序（2026-12-28 用户确认）

> 详细验收条件以 `TASK_CHECKLIST.md` §6.6 为准（2026-12-30：D1、M6-38、M6-41、D2 均已完成）。旧 M6-11～M6-31 的任务编号和历史记录保留，不再逐项执行。**不访问目标站、不恢复平台拉取、不重启正式后端、不改正式 `data/`**。

1. **D1 打包 Windows onedir 程序**（已完成，2026-12-28）。
2. **M6-38 风控识别优化**（已完成，2026-12-30）：识别 `code=180027` 与自动化读取提示 → `RISK_CONTROL`、`risk_detected=True`、不自动重试。
3. **M6-41 风控后暂停关联定时任务**（已完成，2026-12-30）：同条件 `enabled=True` 的定时任务自动暂停（`enabled=False`、`next_run_at=None`），需人工确认后手动启用。
4. **D2 打包交付收尾**（已完成，2026-12-30）：重新打包 exe（含 M6-38/M6-41）、根目录最小 README、交付目录确认干净。

**已并入/省略**：原 D3 并入 D2；M6-24 可选 onefile、旧 M6-25～M6-31 六篇拆分文档、最终验收 14 项逐条复盘均不再做。
**暂缓、不阻塞交付**：M6-11 真实站删除保护（平台曾返回 `code=180027`；已停止平台拉取；作品 #11 在回收站保持不动）。

完成标准（压缩版）：**D1 证据 + M6-38/M6-41 本地验证通过 + D2 打包交付收尾通过；M6-11 如实标为暂缓；交付物为重新打包的 `dist\ChanmamaLiveManager\` 与根目录 `README.md`。**

---

## 9. 历史未完成清单说明

原 M6 未完成 21 项（M6-11～M6-31）已在 `TASK_CHECKLIST.md` 逐项标注为并入 D1～D3、省略或暂缓；历史勾选与真实站阻塞记录保持不变。详细历史在 `git log`、`docs/VERIFICATION_LOG.md` 与旧分支 `docs/m6-11-delete-protection-verify`。本次精简只调整执行范围，不把任何未验证任务勾成完成。
