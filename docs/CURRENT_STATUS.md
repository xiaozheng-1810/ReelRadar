# 当前工作状态

> 记录时间：2026-12-28（文档核对，未改业务代码、未访问目标站）
> 当前分支：`main`（记录分支 `docs/m6-39-record-current-status` 合并后删除）
> 当前 HEAD：以 `git log -1` 为准；最新功能合入为 `522a1cd 合并：M6-37 精简交付范围`

## 1. 一句话状态

项目核心功能（M0～M5、M6-01～M6-10、M6-32～M6-36、精简范围文档（M6-37 批次））已完成；**平台视频拉取已停止**，后端当前未运行。剩余执行范围为精简后的 **D1 打包 exe、D2 本地验收与安全检查、D3 一份 README**；M6-11 真实站删除保护暂缓，M6-38（`180027` 识别）为本地可选修复。

## 2. 本机运行状态

- 后端 `127.0.0.1:8765`：**已停止**，无监听、无项目 `backend/run_server.py` 进程。用户于 2026-12-28 10:46 要求停止平台视频拉取后终止；**未获明确授权不重启后端、不访问目标站**。
- 前端 `127.0.0.1:5173`：未运行（后端托管已有 `frontend/dist` 时无需 Vite）。
- 无活动 `CrawlJob`（queued/running）、无 `ScheduledTask`、无 Playwright/Chrome 自动化进程。
- 目标站会话文件 `data/target_session/state.json` 保留（25,021 字节，mtime 2026-12-28 10:08:25），应用状态最后为 `logged_in`；但此前真实抓取两次失败，接口曾返回 `code=180027` 自动化读取提示。**会话状态不等于平台当前允许正常查询**。

## 3. 数据现状（正式 `data/`，已被 Git 忽略，禁止提交/删除）

- 本地用户 1 个（ID 1，应用账号 `123456`，不是目标站账号）；条件 1 条「M6-08 食品饮料真实抓取验收」（filters `{category: 食品饮料}`，未删除）。
- 任务：#1/#2/#4 `success`，#3 `failed / TARGET_LOGIN_REQUIRED`，#5/#6 `failed / PAGE_STRUCTURE_CHANGED`（B11 删除保护两次尝试，均无新快照、无风控标记、未自动重试）。
- 快照：#1（top_n=2）、#2（top_n=10）、#3（top_n=10，job #4）；最新快照 #3 `ranked=10`、`dropped=10`、`suppressed_deleted_count=0`。
- Video：**20 条**（20 个不同 platform_video_id，无重复、无 `unknown_` 回退 ID），其中 **19 条活动、1 条已软删除**：
  - 作品 **#11「飞鹤成长奶粉」**，`deleted_at=2026-12-28T01:57:16.403864Z`，`delete_reason=M6-11 删除保护验收`，仍在回收站。**保留不动，不删除、不自动恢复。**
- VideoFile：**44 行**，当前 40 行（video 20 + cover 20）均 `downloaded`；RankingItem 32 行；MetricHistory 22 行。
- `data/media/`：**39 个文件、583,837,819 字节**；`_incoming` 为空；`data/` 整目录 44 个文件、584,231,480 字节（含 DB/WAL/session 等）。
- `runtime_options`：`top_n=10`、`min_delay_seconds=5`、`max_delay_seconds=12`、`download_video=true`、`download_cover=true`。

## 4. 构建产物状态

- `frontend/dist/index.html`：存在（已有可用于后端托管的构建）。
- `dist/`：**不存在**（无 onedir 产物）。
- `*.spec`：**无 `desktop.spec`**。
- `outputs/`：**不存在**。
- 根目录 `README.md`：存在（29 行，尚未扩写为 D3 的一份完整 README）。

## 5. 最近验证证据（历史结果，本次只读状态未重跑）

- 后端全量：83 passed, 1 warning（2026-12-25）；最近本次 `pytest backend/tests/test_library.py -q`：6 passed, 1 warning（2026-12-28，退出码 0）。
- 前端构建：`npm.cmd ci` + `npm.cmd run build` 成功（dist 25 文件、无 `.map`，2026-12-25）。
- 真实抓取：B08（top_n=2 success 62.3s；top_n=10 success 203.3s）与 B10（top_n=10 success 159.3s，快照 #3 new 10/dropped 10，video/cover 各 10 成功，无风控）。
- 文件验收：10/10 视频可播放、封面可显示、大小与 SHA-256 一致（2026-12-25，B08 产出）。
- 说明：以上为历史记录；本次未启动后端、未访问目标站、未重跑测试或构建。

## 6. 尚未完成的工作（按精简后的当前执行范围）

> 完成状态唯一来源为 `TASK_CHECKLIST.md`（§6.6）。旧 M6-11～M6-31 保留编号与历史记录，不再逐项执行；以下是全部未完成项。

| 编号 | 工作 | 状态 | 完成门槛（简述） |
|---|---|---|---|
| **D1** | 打包 Windows onedir 程序 | 未开始 | `desktop.spec`（入口 `backend/run_server.py`、`frontend/dist`→`frontend_dist`）、Playwright 隐藏导入、构建 `dist/ChanmamaLiveManager/ChanmamaLiveManager.exe`；复制到无源码目录启动、打开 8765、注册登录、数据写 `%LOCALAPPDATA%\ChanmamaLiveManager`；exe 内用 Mock 完成一次任务入库和本地媒体播放（不访问真实站） |
| **D2** | 本地验收与安全检查 | 未开始 | 本地 Mock 429/验证码/权限不足确认立即停止且无后续请求；凭据扫描（只输出类型/路径）；日志哨兵值零命中；未登录 401 边界；交付目录无测试账号/会话/真实媒体 |
| **D3** | 一份 README 与交付整理 | 未开始（现有 README 仅 29 行） | 项目根目录一份 README：功能/结构/技术栈、安装开发、使用流程、环境变量/数据目录、打包/故障排查、`app.db`+`media/` 备份、风控合规；交付路径与临时文件确认 |
| **M6-38** | 平台 `180027` 风控识别修复（本地可选，建议优先） | 未开始，待用户指定 | 抓取器收到 `/v1/live/search` 的 `code=180027` 或“批量/自动化读取产品数据”提示时立即按风控停止、标记并给出中文提示、不自动重试；补 Mock 回归测试；不访问平台 |
| **M6-11** | 删除保护真实站验收 | **暂缓/阻塞**，保持未勾选 | 需一次真实抓取验证软删除作品 #11 再现时 `deleted_at` 保留、`suppressed=True`、`suppressed_deleted_count` 正确；当前已停止平台拉取，**不得用 Mock/单元测试冒充通过**；恢复需用户明确授权 |

**可省略（已确认不做）**：M6-24 可选 onefile；旧 M6-25～M6-31 六篇拆分文档；最终验收 14 项逐条复盘。

## 7. 已知阻塞与风险

- 目标平台此前对抓取会话的 `/v1/live/search` 返回 HTTP 200、`code=180027`，提示“检测到当前操作包含批量或自动化读取产品数据的行为……属于数据抓取行为……”。该信号未被现有抓取器识别为风控，任务显示 `PAGE_STRUCTURE_CHANGED`（等待 `.card-item` 超时）；页面卡片 0、显示“暂无数据”。用户已要求停止平台视频拉取，**恢复真实站访问需用户明确授权并先处理该识别问题**。
- 本地历史产物与真实 `data/`（含 20 条作品、作品 #11 回收站状态、媒体 583,837,819 字节）不得提交或删除；交付前按 D2/D3 检查交付目录，不能把正式数据带入。
- M6-11 历史尝试分支 `docs/m6-11-delete-protection-verify`（及远端同名分支）保留，未合并到 `main`。

## 8. 下一步（按顺序建议）

1. 若用户指定优先：先做 **M6-38**（纯本地修 `180027` 识别并补 Mock 测试）。
2. 然后做 **D1 打包 onedir** → **D2 本地验收与安全检查** → **D3 一份 README 与交付整理**。
3. 三项均不需要目标站；在用户明确授权前不重启后端、不恢复平台拉取、不触碰 M6-11 真实站验收。

## 9. 恢复上下文先读

`AGENTS.md` → `DEVELOPMENT_CONSTITUTION.md` → `TASK_CHECKLIST.md` §6.6 → 本文件 → `docs/HANDOFF.md` → `docs/GIT_WORKFLOW.md` → 对应技能（`skills/cmm-batch-delivery`、`cmm-test-release` 等）。
