# 当前工作状态

> 记录时间：2026-12-30（M6-43 经用户授权单次真实尝试；任务 #7 因目标站登录失效阻塞；本地只读与隔离 Mock 复验通过）
> 当前分支：`docs/m6-43-three-video-live-smoke`（受阻分支，按规范未合并到 `main`、未推送；以 `git log -1` 为准）
> 当前 HEAD：`main` 基线为 `73b5303 合并：M6-42 最终状态同步`；M6-43 文档记录在任务分支上

## 1. 一句话状态

项目核心功能（M0～M5、M6-01～M6-10、M6-32～M6-36、精简范围文档（M6-37 批次））已完成；**D1 打包 Windows onedir 已通过**（`dist/ChanmamaLiveManager/ChanmamaLiveManager.exe`），**平台视频拉取已停止**，后端未运行。**M6-38 风控识别优化已完成（`code=180027`/自动化读取提示 → `RISK_CONTROL`、`risk_detected=True`、不自动重试）；M6-41 补齐风控后自动暂停同条件已启用的定时任务；M6-42 真实抓取本地保护闸门已完成（全局风控冷却默认 120 分钟、最小间隔 60 分钟、每日上限 2 次，被拒不请求平台）；D2 打包交付收尾已完成。** 当前范围内的 D1、M6-38、M6-41、D2、M6-42 均已通过；**M6-43 经用户授权仅发起一次真实尝试，任务 #7 因目标站登录失效阻塞：`TARGET_LOGIN_REQUIRED`、`risk_detected=false`、未生成快照、未下载新视频，已恢复 `top_n=10`；本地只读浏览器复验与隔离 Mock E2E 通过**；**M6-11 真实站删除保护保持暂缓、不阻塞交付**。

## 2. 本机运行状态

- 后端 `127.0.0.1:8765`：**已停止**，无监听、无项目 `backend/run_server.py` 进程。2026-12-30 按用户当次明确授权（M6-43）临时启动正式后端并临时禁用调度器，完成唯一一次真实尝试和本地只读复验后已停止本次启动的进程；**不自动重试真实抓取、不自动重启后端**。
- 前端 `127.0.0.1:5173`：未运行（后端托管已有 `frontend/dist` 时无需 Vite）。
- 无活动 `CrawlJob`（queued/running）、无 `ScheduledTask`、无 Playwright/Chrome 自动化进程；`runtime_options.top_n=10`、延迟 5–12 秒。全局抓取闸门当前为 `MIN_INTERVAL`（任务 #7 于 13:25:04 结束，60 分钟最小间隔窗口约至 14:25:04 +08）。
- 目标站会话文件 `data/target_session/state.json` 保留（**mtime 仍为 2026-12-28 10:08:25，本次未改写**）；应用状态已转为 `login_required`。M6-43 任务 #7 在打开目标筛选页时即报登录失效，未进入筛选/卡片处理；**需人工重新登录目标站，`logged_in` 也不代表平台当前允许查询**。

## 3. 数据现状（正式 `data/`，已被 Git 忽略，禁止提交/删除）

- 本地用户 1 个（ID 1，应用账号 `123456`，不是目标站账号）；条件 1 条「M6-08 食品饮料真实抓取验收」（filters `{category: 食品饮料}`，未删除）。
- 任务：#1/#2/#4 `success`，#3 `failed / TARGET_LOGIN_REQUIRED`，#5/#6 `failed / PAGE_STRUCTURE_CHANGED`；**#7（M6-43 唯一一次授权尝试）`failed / TARGET_LOGIN_REQUIRED`、`risk_detected=false`、下载 0、无快照、未自动重试**。
- 快照：#1（top_n=2）、#2（top_n=10）、#3（top_n=10，job #4）；最新快照 #3 `ranked=10`、`dropped=10`、`suppressed_deleted_count=0`。
- Video：**20 条**（20 个不同 platform_video_id，无重复、无 `unknown_` 回退 ID），其中 **19 条活动、1 条已软删除**：
  - 作品 **#11「飞鹤成长奶粉」**，`deleted_at=2026-12-28T01:57:16.403864Z`，`delete_reason=M6-11 删除保护验收`，仍在回收站。**保留不动，不删除、不自动恢复。**
- VideoFile：**44 行**，当前 40 行（video 20 + cover 20）均 `downloaded`；RankingItem 32 行；MetricHistory 22 行。
- `data/media/`：**39 个文件、583,837,819 字节**，M6-43 未改动媒体；`_incoming` 为空；`data/app.db` 335,872 字节，后端停止后仍有 SQLite `app.db-wal`/`app.db-shm`（WAL 包含任务 #7、设置与审计记录，**不得手工删除**，下次启动 SQLite 会恢复/合并）；`state.json` 25,021 字节、mtime 2026-12-28 10:08:25 未动。
- `runtime_options`：`top_n=10`、`min_delay_seconds=5`、`max_delay_seconds=12`、`download_video=true`、`download_cover=true`。

## 4. 构建产物状态

- `frontend/dist/index.html`：存在（D1 构建时为最新生产构建，25 文件、无 `.map`）。
- `dist/ChanmamaLiveManager/ChanmamaLiveManager.exe`：**存在（2026-12-30 11:58 重新构建，含 M6-38/M6-41/M6-42）**，12,336,186 字节；onedir 266 个文件；`_internal/frontend_dist/index.html`、`_internal/playwright/driver/node.exe`、`_internal/playwright/driver/package/cli.js` 均存在；无 `data/`、`app.db`、`.env`、日志、会话或 MP4；已确认包含 M6-38/M6-41 风控逻辑与 M6-42 闸门配置/错误码。
- `desktop.spec`：存在（入口 `backend/run_server.py`，`frontend/dist`→`frontend_dist`，收集 Playwright/uvicorn 隐藏导入，onedir + console）。
- `scripts/build_desktop.ps1`：存在（UTF-8 BOM，支持 `-SkipFrontend`、`-CheckOnly`）。
- `outputs/`：**不存在**（按范围不要求新建；交付路径为 `dist\ChanmamaLiveManager\` 与根目录 `README.md`）。
- 根目录 `README.md`：已更新为最小可用说明（启动、使用流程、数据目录与备份、环境变量、打包/自检、风控红线、故障排查）。

## 5. 最近验证证据

### 2026-12-28 D1 打包 onedir（本次实际执行）
- 后端全量：`.venv\Scripts\python.exe -m pytest backend\tests -q` → **89 passed, 1 warning**（退出码 0）。
- 前端构建：`npm.cmd run build` → 退出码 0。
- 构建：`powershell -ExecutionPolicy Bypass -File scripts\build_desktop.ps1 -SkipFrontend` → 退出码 0；`dist\ChanmamaLiveManager\ChanmamaLiveManager.exe` 生成。
- 干净目录 `%TEMP%\cmm_d1_clean_check`：`--version` 退出码 0；`--self-check` 退出码 0（`frozen=true`、数据目录 `%LOCALAPPDATA%\ChanmamaLiveManager`、静态资源 `_internal\frontend_dist`、系统 Chrome 159.0.8154.113、Playwright 驱动与 Chrome 启动成功）。
- exe 内 Mock：启动后 `/api/health` ok=true、`mock_crawl=true`，自动打开 `http://127.0.0.1:8765/`；未登录 dashboard/settings/media 401；注册 200；目标站登录/结构探测 409；任务 #1 success、快照 #1、3 条 `mock-local-` 作品、6 条 downloaded 文件、`search_response_count=0`、无目标站会话；视频 135,651 字节（MP4 `ftyp`）、封面 27,417 字节（PNG）落盘 `%LOCALAPPDATA%\ChanmamaLiveManager\media`。
- 浏览器：系统 Chrome 打开 exe 前端，登录后工作台/榜单/作品库显示 Mock 数据；本地视频播放 `readyState=4`、`currentTime≈1.78s`、360×640、`error=null`；无 console error、无失败 API；仪表盘显示“本地 Mock 模式”。
- 清理：本次 `%LOCALAPPDATA%\ChanmamaLiveManager` 测试数据（仅 D1 Mock 数据、无目标站会话）、`%TEMP%\cmm_d1_*` 临时目录已清理；正式 `data/` 只读核对未变。证据：`work\d1_e2e_result.json`（已脱敏令牌）、`work\d1_e2e_library.png`，均为 Git 忽略。

### 2026-12-30 M6-43 真实抓取 3 条与本地功能复验（阻塞）
- 预检：正式后端健康 `ok=true`、`mock_crawl=false`、`data_dir` 指向项目 `data\`；目标站会话 `logged_in/has_state=true`；`runtime.top_n=10`、延迟 5–12 秒；闸门 `allowed=true`；无活动任务、无定时任务；`.env` 中目标站账号/密码为空（仅检查是否存在非空值，不输出内容）。
- 真实尝试（仅一次）：将运行时 `top_n=3` 后向条件 #1 提交一次 `POST /api/conditions/1/crawl`，HTTP 200、任务 #7 入队；任务在「打开目标筛选页」阶段失败：`TARGET_LOGIN_REQUIRED`、`risk_detected=false`、`downloaded_items=0`、无快照，中文提示“目标站点登录已失效，请到「系统设置」重新登录蝉妈妈”。未重试；目标站会话文件未改变；未拉到 3 条真实视频。事后已恢复 `top_n=10`，应用目标站状态转为 `login_required`。
- 正式环境只读浏览器复验（1440×900，未点击重试/删除）：任务 #7 详情显示“目标站登录失效”与下一步指引；设置页显示“真实抓取已暂停”和 `top_n=10`；榜单显示条件 #1 快照 #3；作品库 19 条、回收站 1 条（作品 #11 保留）；已有正式视频可本地播放（`readyState=4`、`currentTime≈1.83s`）；无 console/page/API 错误。证据：`work\m643_formal_browser.json`、`work\m643_shots\`（均已忽略，不提交）。
- 隔离 Mock E2E（`work\m643_mock_e2e.py`，独立端口 8776 + 临时数据目录，自动停服清理）：**38 项检查全部通过**，含注册/登录、Mock 目标站保护 409、创建条件、top_n=3 手动抓取任务成功、3 条视频 + 3 张封面下载与 `ftyp`/PNG 校验、第二次手动抓取生成新快照（Mock 每次生成新随机 ID）、定时任务立即可执行、软删除/回收站/恢复、定时任务创建/启用、CSV 导出、浏览器登录与视频播放（`readyState=4`、360×640、`currentTime≈1.80s`）、无 console/API 错误；数据库最终 9 条视频、3 个快照、9 个 MP4 + 9 张封面。临时目录和 8776 进程已清理。
- 后端全量：`.venv\Scripts\python.exe -m pytest backend\tests -q` → **104 passed, 1 warning**（退出码 0）；`backend\tests\test_library.py -q` → 6 passed（覆盖真实 ID 判重、软删除不自动恢复、哈希复用与路径保护）。未改业务代码、未重新打包。

### 历史结果（未重跑）
- 后端全量历史：83 passed, 1 warning（2026-12-25）；`test_library.py` 6 passed（2026-12-28）。
- 前端构建历史：`npm.cmd ci` + `npm.cmd run build` 成功（2026-12-25）。
- 真实抓取：B08（top_n=2 success 62.3s；top_n=10 success 203.3s）与 B10（top_n=10 success 159.3s，快照 #3 new 10/dropped 10，video/cover 各 10 成功，无风控）。
- 文件验收：10/10 视频可播放、封面可显示、大小与 SHA-256 一致（2026-12-25，B08 产出）。

## 6. 未完成的工作（按精简后的当前执行范围）

> 完成状态唯一来源为 `TASK_CHECKLIST.md`（§6.6）；2026-12-30：**D1、M6-38、M6-41、M6-42、D2 均已完成**；**M6-43 真实抓取 3 条阻塞、保持未勾选**（分支未合并，不影响已交付范围）；D3 并入 D2（不再单列执行）；M6-11 暂缓、不阻塞交付。旧 M6-11～M6-31 保留编号与历史记录，不再逐项执行。**当前交付物：`dist\ChanmamaLiveManager\` 与根目录 `README.md`。**

| 编号 | 工作 | 状态 | 完成门槛（简述） |
|---|---|---|---|
| **D1** | 打包 Windows onedir 程序 | **已完成（2026-12-28）** | 已交付 `desktop.spec`、`scripts/build_desktop.ps1`、`dist/ChanmamaLiveManager/ChanmamaLiveManager.exe`；干净目录启动、自动打开 8765、注册登录、数据写 `%LOCALAPPDATA%\ChanmamaLiveManager`、Mock 入库与本地播放均已验证并勾选 |
| **D2** | 打包交付收尾（原 D2+D3 合并） | **已完成（2026-12-30）** | 复用全量后端测试证据；交付 exe 已重新打包（含 M6-38/M6-41/M6-42）；根目录 README 已完成；`dist\ChanmamaLiveManager\` 干净且路径明确 |
| **D3** | 一份 README 与交付整理 | **已并入 D2，不再单列执行** | 保留编号作追溯 |
| **M6-38** | 平台 `180027` 风控识别修复 | **已完成（2026-12-30）** | 已识别 `/v1/live/search` 的 `code=180027` 及自动化读取提示，按 `RiskControl` 停止、`risk_detected=True`、中文提示、不自动重试；补 Mock 回归测试，全量后端测试 92 passed（未访问目标站） |
| **M6-41** | 风控后暂停关联定时任务 | **已完成（2026-12-30）** | `RiskControl` 分支暂停同条件下 `enabled=True` 的定时任务（`next_run_at=None`），其他条件不受影响；再 tick 不会自动入队；全量后端测试 93 passed |
| **M6-42** | 真实抓取本地保护闸门 | **已完成（2026-12-30）** | 全局风控冷却默认 120 分钟、两次真实抓取最小间隔默认 60 分钟、每日真实抓取上限默认 2 次（本地自然日）；立即抓取/重试/定时立即执行 429 + 中文提示，调度到期暂缓、执行前兜底；Mock 不受限；新增 10 项测试，全量后端 104 passed |
| **M6-43** | 真实抓取 3 条 + 本地功能复验 | **阻塞/未完成**，保持未勾选 | 用户授权后唯一一次尝试任务 #7：`TARGET_LOGIN_REQUIRED`、无新快照、无新视频；本地只读浏览器与隔离 Mock E2E 通过；需人工重新登录目标站、过本地间隔后再由用户明确发起 |
| **M6-11** | 删除保护真实站验收 | **暂缓/阻塞**，不阻塞交付、保持未勾选 | 需真实抓取验证作品 #11 再现时软删除状态保留；**不得用 Mock/单元测试冒充通过**；恢复真实站访问需用户明确授权 |

**可省略（已确认不做）**：M6-24 可选 onefile；旧 M6-25～M6-31 六篇拆分文档；最终验收 14 项逐条复盘。

## 7. 已知阻塞与风险

- 目标平台此前对抓取会话的 `/v1/live/search` 返回 HTTP 200、`code=180027`，提示“检测到当前操作包含批量或自动化读取产品数据的行为……属于数据抓取行为……”。旧版本未识别该信号；**M6-38 已修复为按 `RISK_CONTROL` 立即停止、写 `risk_detected=True`、不自动重试，M6-41 已补齐暂停同条件定时任务**。该修复仅通过本地自动化验证；M6-43 尝试时平台尚未进入列表接口，先遇登录失效。**恢复真实站访问仍需用户明确授权并先人工登录**。
- **M6-43 阻塞**：目标站保存会话失效（`TARGET_LOGIN_REQUIRED`），未拉到本次请求的 3 条真实视频；`.env` 无目标站账号密码。未用 Mock 冒充真实结果；任务 #7 失败记录与既有个人数据保留。下次重试前须用户在「系统设置」重新登录目标站、等待本地 `MIN_INTERVAL` 60 分钟窗口结束，并由用户明确授权。
- 本地历史产物与真实 `data/`（含 20 条作品、作品 #11 回收站状态、媒体 583,837,819 字节）不得提交或删除；D2 收尾时只检查交付目录，不能把正式数据带入。
- M6-11 历史尝试分支 `docs/m6-11-delete-protection-verify`（及远端同名分支）保留，未合并到 `main`。

## 8. 下一步

1. M6-42 已完成并通过本地验证；本次未重新打包、未改业务代码，现有交付 exe 仍为 12,336,186 字节（2026-12-30 11:58:18）。
2. **M6-43 仍阻塞**：请用户在「系统设置」重新登录目标站；本地最小间隔窗口约至 2026-12-30 14:25:04 +08。满足后由用户明确发起，不自动重试；本次真实新视频为 0 条，不能宣称已拉到 3 条。
3. M6-11 保持暂缓、不阻塞交付；恢复真实站访问需用户明确授权；本次未执行 M6-11 真实站删除保护验收。
4. 未经授权不重启正式后端、不恢复平台拉取、不自动重试。

## 9. 恢复上下文先读

`AGENTS.md` → `DEVELOPMENT_CONSTITUTION.md` → `TASK_CHECKLIST.md` §6.6 → 本文件 → `docs/HANDOFF.md` → `docs/GIT_WORKFLOW.md` → 对应技能（`skills/cmm-batch-delivery`、`cmm-test-release` 等）。
