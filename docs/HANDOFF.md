# 项目交接与当前状态（上下文压缩用）

> 快照时间：2026-12-28（B11 / M6-11 删除保护阻塞升级：目标站返回 code=180027 平台访问警告；代码基线仍为 2026-12-25 B09 完成时；含 Git 工作规范 M6-36）
> 项目根目录：`D:\Desktop\电商素材拉取项目`
> 当前分支：**`docs/m6-11-delete-protection-verify`**（从 `main` 的 B10 合并提交 `3342403` 创建；B11 阻塞，尚未合并；当前 HEAD 以 `git log -1` 为准）。分支提交保留，未结束；工作区干净。
> 当前功能基线：`0ed7379 feat: complete M6-34 dev startup scripts`
> Git 规范：见 `docs/GIT_WORKFLOW.md`（2026-12-28 用户确认）。所有改动走分支（`feature/`、`fix/`、`docs/`、`test/`、`refactor/`、`chore/` + 任务号 + 英文短描述），提交用中文主题 + 中文正文，验证通过后 `--no-ff` 合并到 `main` 并删除分支。
> 当前本机运行状态：**用户于 2026-12-28 10:46 要求停止对平台视频的拉取；后端 8765 已停止**（此前 PID 1672 后台任务被终止，8765 无监听，`/api/health` 无法连接），**无活动抓取任务、无定时任务、无 Playwright/Chrome 自动化进程**。前端 5173 未运行。后端原本直接托管已构建的 `frontend/dist`，无需 Vite。**恢复拉起前需用户明确授权。** `frontend/dist/index.html` 存在；`dist/` 下尚无 PyInstaller 产物；无 `desktop.spec`；`outputs/` 不存在。
> 正式 `data/` 现有条件 1 条「M6-08 食品饮料真实抓取验收」，任务 #1/#2/#4 success、#3 failed（登录过期）、#5/#6 failed（`PAGE_STRUCTURE_CHANGED`，B11 删除保护两次尝试）；快照 #1/#2/#3 未变；Video 20 条（distinct platform_video_id 20、无重复、无 `unknown_` 回退 ID），其中 **1 条已软删除：作品 #11（`deleted_at=2026-12-28T01:57:16Z`、原因“M6-11 删除保护验收”），在回收站；活动库 19 条**；VideoFile 44 行、当前 video 20 + cover 20 均 downloaded（40 条当前）；`data/media/` 39 个磁盘文件 **583,837,819 字节**（未变）；`_incoming` 为空；`data/target_session/state.json` 2026-12-28T02:08:25Z 由应用重新校验保存为 `logged_in`，但实际目标页当前 `/v1/live/search` 返回 `code=180027` 平台访问警告，卡片 0。`runtime_options`：top_n=10、delay 5–12s、download_video=true、download_cover=true。上述均为本地被 Git 忽略数据（不得提交/不得删除）。
> **当前状态：B01～B10 完成；M6 已完成 15 项（M6-01～M6-10、M6-32～M6-36），待完成 21 项（M6-11～M6-31）；最终验收清单 14 项全部未勾选。总计 180/215 已勾选。B11 / M6-11 删除保护验收阻塞升级：已软删除作品 #11（仍在回收站）；首次任务 #5 与用户确认后重试任务 #6 均在打开目标页阶段以 `PAGE_STRUCTURE_CHANGED` 失败；只读诊断显示 `/v1/live/search` HTTP 200、`code=180027`“检测到当前操作包含批量或自动化读取产品数据的行为…”，页面卡片 0、暂无数据。按平台访问警告/风控类信号已暂停真实站访问且未再重试。**用户已于 2026-12-28 明确要求停止对平台视频的拉取：应用后端已停止、无定时任务，作品 #11 仍在回收站（未恢复/未删除）；需人工评估账号状态与平台规则，并在用户明确授权前不恢复服务、不发起真实站访问、不进入 B12。**

### 2026-12-28 用户要求停止平台视频拉取
- 用户指示：“停止对平台视频的拉取”。执行：核对无 queued/running 抓取任务、无 ScheduledTask、无 Playwright/Chrome 自动化进程；终止后端 8765 后台任务（原 PID 1672），确认 8765 不再监听、`/api/health` 无法连接、无项目 `backend\run_server.py` 进程。
- 未删除、未恢复任何作品/文件/快照；`data/` 仍为 20 Video（其中作品 #11 已软删除在回收站）、快照 #1/#2/#3、44 条 VideoFile、media 39 文件 583,837,819 字节。目标站会话文件保留未动。
- 恢复限制：无用户明确授权前，不重新启动后端、不发起任何真实目标站访问或视频拉取；B11 仍阻塞未勾选；B12 未开始。

### 2026-12-28 B11 / M6-11 删除保护阻塞交接（升级：目标站 180027 平台访问警告）
```text
批次：B11 / M6-11
结果：阻塞（未通过，暂停真实站访问）
分支：docs/m6-11-delete-protection-verify（未合并，保留）
改动：无业务代码改动；work/b11_delete_protection.py、work/b11_retry_crawl.py、work/b11_diag_target_page.py、work/b11_verify_failure.py、work/b11_final_after_retry.py 等验收/诊断脚本（Git 忽略）；TASK_CHECKLIST / VERIFICATION_LOG / HANDOFF 记录阻塞
验证：首次 work/b11_delete_protection.py → 退出码 1；用户确认后 work/b11_retry_crawl.py → 退出码 1。软删除作品 #11（快照 #3 第 1 名）成功，回收站 1 / 活动库 19；任务 #5（36.2s）与 #6（32.3s）均 failed、PAGE_STRUCTURE_CHANGED、ranked 0、summary {}；均未自动重试
诊断：work/b11_diag_target_page.py 只读打开目标页（无筛选点击、无写数据）→ HTTP 200、URL 未跳登录、标题正常、card_item_count=0、页面“暂无数据”；/v1/live/search → {"status":200,"code":180027,"msg":"检测到当前操作包含批量或自动化读取产品数据的行为…"}；当前抓取器未把 180027 识别为风控，PAGE_STRUCTURE_CHANGED 只是等待 .card-item 超时
证据：作品 #11 deleted_at=2026-12-28T01:57:16.403864Z、delete_reason=M6-11 删除保护验收，仍在回收站；快照仍为 #1/#2/#3、最新快照 #3 suppressed_deleted_count=0；Video 20（1 deleted）、VideoFile 44、RankingItem 32、MetricHistory 22 均未变；data/media 39 文件 583,837,819 字节未变；无 active job；test_library.py 6 passed, 1 warning
说明：两次抓取都未生成新快照，未获得真实 suppressed 证据；平台返回的是自动化读取警告，不能再来回重试；本次未改业务代码，180027 识别缺口应单独立项评估修复
下一批：不能进入 B12；先由用户人工评估账号状态/平台规则，确认允许继续后再决定是否解除阻塞；作品 #11 留在回收站（预期测试状态）
风险/需要用户：目标平台已提示检测到批量或自动化读取行为（code=180027，HTTP 200）；立即暂停真实站访问，禁止自动重试；不要删除或自动恢复作品 #11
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
下一批：B11 / M6-11 删除保护验收（阻塞升级：目标站 `code=180027` 访问警告、页面暂无数据；已暂停真实站访问；须人工评估后再决定；不得进入 B12）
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

**2026-12-28 检查**：后端 `127.0.0.1:8765` 正在监听（PID 1672）；前端 `127.0.0.1:5173` 未运行，无 Vite 进程。需要试用时同一终端运行 `powershell -ExecutionPolicy Bypass -File scripts\start_backend.ps1`；后端托管 `frontend/dist`，不需要 Vite。此前 M6-34 的隔离冒烟端口 8876/5174、临时数据目录与测试进程树均已停止并清理；`data/`、`.env`、`work/` 均不进入 Git。

---

## 6. 已知警告与风险

1. **Starlette TestClient 警告**：当前测试使用 `httpx` 与 TestClient，出现 1 条弃用警告；不影响 83 项测试通过。
2. **图标包弃用警告**：`npm install` 提示 `lucide-vue-next@0.468.0` 已弃用，建议后续迁移到 `@lucide/vue`，但不阻塞当前构建。
3. **目标站页面可能改版**：抓取器依赖当前 DOM 选择器与 CDN 请求行为；页面变化后会触发 `PAGE_STRUCTURE_CHANGED`，需要重新结构感知和更新选择器。
4. **目标站会话可能过期**：`data/target_session/state.json` 仅用于本机恢复；2026-12-28 09:37 用户重新登录后有效，B10 任务 #4 结束时再次确认 `logged_in`；过期时在系统设置打开登录窗口，或用环境变量配置目标站凭据。
5. **M6 打包尚未验证**：PyInstaller、Playwright 隐藏依赖、Windows 干净目录启动尚未执行；目前无 `desktop.spec`、`dist/`、`outputs/`。
6. **沙箱内 TestClient 测试会挂起（2026-12-25）**：沙箱内运行 pytest 时，Windows asyncio 本地 socketpair 会在 TestClient 启动阶段阻塞；在获准的非沙箱环境重跑后 B01 全部通过。后续遇到相同堆栈应在非沙箱环境复验（当前会话为 danger-full-access，无需审批）。
7. **B11 阻塞（目标站 180027 访问警告），B12～B31 未做**：删除保护真实抓取两次失败（#5/#6 `PAGE_STRUCTURE_CHANGED`），只读诊断见 `/v1/live/search` 返回 HTTP 200、`code=180027` 平台自动化读取警告、页面暂无数据/卡片 0；已暂停真实站访问；作品 #11 留在回收站。现有抓取器未把 180027 识别为风控的缺口需单独评估，不在本次顺手改代码。
8. **guest 登录误判修复已提交**：`214f414` 修复 `target_login._verify_target`；不要在未真实验证登录态时把状态标为 logged_in。
9. **真实数据仍在正式 data/**：B08/B10 共 20 个作品与媒体是后续 B11 的测试对象，其中作品 #11 当前在回收站（2026-12-28 B11 验收软删除，预期保留），不要删除或提交，也不要自动恢复；交付前按 M6-15/M6-31 另行清理。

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

## 8. M6 下一步执行顺序

M6-01～M6-10 与 M6-32～M6-36 已完成（B01～B10、M6-36）；其余 M6 待办（M6-11～M6-31）仍以 `TASK_CHECKLIST.md` 为准。恢复后先读取 M6，再按以下顺序执行：

0. **B10 / M6-10 二次抓取验收（已完成）** — 2026-12-28 重试任务 #4 success，快照 #3 与快照 #2 对比无重复建 Video；新增 10、保留 0、移出 10、排名升降 0。
   - **B11 / M6-11 删除保护（阻塞升级，不得进入 B12）** — 已软删除作品 #11；任务 #5（首次）与 #6（用户确认后重试）均失败于 `PAGE_STRUCTURE_CHANGED`；只读诊断发现 `/v1/live/search` 返回 `code=180027` 平台自动化读取警告，页面暂无数据/卡片 0。已暂停真实站访问；需人工评估账号状态与平台规则后再决定后续，不能盲目重试。
   - **B12 / M6-12 风控停止（须等 B11 阻塞解除/通过后）** — 仅用测试环境模拟 429/验证码/权限不足（不访问真实站），任务立即停止、错误码/中文提示正确、无后续请求。
   - **B13～B17 / M6-13～M6-17** — 凭据扫描、日志脱敏复核、交付数据清理（`outputs` 目前不存在）、权限复核、README 数据备份说明。
   - **B18～B24 / M6-18～M6-24** — `desktop.spec`、Playwright 依赖、onedir 构建、干净目录首次启动、打包写入 `%LOCALAPPDATA%\ChanmamaLiveManager`、打包抓取/播放、可选 onefile。
   - **B25～B31 / M6-25～M6-31** — README 总览、安装开发说明、使用说明、配置说明、打包说明、风控合规说明、发布检查。
   - **最终验收 14 项** — 按 `docs/M6_EXECUTION_PLAN.md` 第 8 节 G01～G04 复盘。

1. **M6-02～M6-05 自动化测试与 Mock 集成（已完成，可跳过）**
   - API 冒烟、TestClient 权限边界、Mock Crawler 成功/失败/取消路径、干净安装后的前端构建、隔离本地服务冒烟均已通过并勾选。
2. **M6-06～M6-12 真实受控验收（M6-06～M6-10 已完成；剩余 M6-11～M6-12）**
   - 已完成：真实登录、结构感知、top_n=2→10 真实抓取、文件验收、同条件二次抓取验收。
   - 待做：删除保护（B11，阻塞升级：目标站 `code=180027` 访问警告，作品 #11 在回收站，暂停真实站访问）、风控停止（B12，须等 B11 通过后）。
   - 如会话过期，先由用户在应用可见登录窗口重新登录；不要打印或写入凭据。
3. **M6-13～M6-17 安全与数据清理**
   - 扫描源码、构建产物、日志、测试数据。
   - 清理测试账号、会话、媒体和临时日志。
   - 复核未登录权限边界与日志脱敏。
4. **M6-18～M6-24 PyInstaller**
   - 编写 `desktop.spec`，入口为 `backend/run_server.py`。
   - 将 `frontend/dist` 以 `frontend_dist` 资源打包。
   - 收集 Playwright 隐藏导入，优先使用系统 Chrome/Edge。
   - 构建 onedir，在无源码干净目录验证首次启动、数据目录、注册、抓取、播放。
5. **M6-25～M6-31 文档与交付**
   - 扩写 README、安装/使用/配置/打包/风控/合规说明。
   - 清理交付目录，记录测试报告与最终交付路径。

完成标准：**M6-01～M6-31 全部勾选，最终验收清单 14 项全部勾选，`TASK_CHECKLIST.md` 总计 215/215，exe 在干净目录可启动，凭据扫描为 0 命中。**

---

## 9. M6 未完成任务清单（上下文压缩快照）

> 当前 M6 编号任务共 36 项：已完成 15 项（M6-01～M6-10、M6-32～M6-36），未完成 21 项（M6-11～M6-31）；最终验收清单另 14 项未完成。以下清单与 `TASK_CHECKLIST.md` 一致，不能提前勾选。

### 9.1 自动化测试与本地冒烟

- [x] **M6-01 后端单元测试**：认证、条件指纹、判重、哈希复用、快照差异、删除保护、调度、设置校验全部通过。
- [x] **M6-02 API 冒烟测试**：使用 FastAPI TestClient 覆盖完整 CRUD 和权限边界（`backend/tests/test_api_smoke.py`，全量 77 passed）。
- [x] **M6-03 Mock 抓取集成测试**：通过注入 Mock Crawler 完成成功、风控失败、页面改版失败、取消四场景（`backend/tests/test_mock_crawl_integration.py`，全量 81 passed）。
- [x] **M6-04 前端构建测试**：干净安装后 `npm ci && npm run build` 成功（npm.cmd；dist 25 文件、无 .map）。
- [x] **M6-05 本地服务冒烟**：隔离数据目录与 8891 端口启动，注册→登录→创建条件→工作台正常（`smoke_ok=true`、`errors=[]`、`bad_responses=[]`）。

### 9.2 真实页面受控验收

- [x] **M6-06 登录验收**：完成一次真实目标站登录并保存本机会话（2026-12-25：修复游客页误判后用户在应用可见登录窗口完成登录；只读复核 48 卡片、搜索 code=0）。
- [x] **M6-07 结构感知验收**：刷新结构并核对已支持/待适配字段清单（2026-12-25：真实探测 HTTP 200，版本 `2026.12.25-0841`，11/16 已支持、5 项待适配且 UI 明示）。
- [x] **M6-08 单条件抓取验收**：创建一个有结果的真实条件，抓取前 10 条（2026-12-25：先 top_n=2 再 top_n=10，均 success；10 条 ranked、视频/封面各成功 10、无风控）。
- [x] **M6-09 文件验收**：确认 10 条中成功下载的 MP4 可播放、封面可显示、大小与哈希入库；失败项有中文原因（2026-12-25：10/10 大小与 SHA-256 一致、MP4 可播放、封面可显示；B08 无失败项）。
- [x] **M6-10 二次抓取验收**：同条件再抓一次，确认不重复建视频记录，并正确产生新增/保留/移出/排名变化（2026-12-28：任务 #4 success 159.3s；快照 #3 new 10 / retained 0 / dropped 10 / 排名升降 0；Video 20 条无重复、video/cover 各 10 成功、无风控）。
- [ ] **M6-11 删除保护验收**：删除一条作品后再次抓取，确认回收站状态不自动恢复。（2026-12-28 软删除作品 #11 后，首次任务 #5 与用户确认后的重试任务 #6 均失败于 `PAGE_STRUCTURE_CHANGED`；只读诊断见目标站 `/v1/live/search` 返回 HTTP 200、`code=180027` 自动化读取警告，页面暂无数据/卡片 0；作品 #11 仍在回收站、无新快照、未再重试；阻塞升级，已暂停真实站访问。）
- [ ] **M6-12 风控停止验收**：在测试环境模拟 429/验证码/权限不足，确认任务立即停止且不继续请求。

### 9.3 安全与数据清理

- [ ] **M6-13 凭据扫描**：扫描源码、构建产物、日志、数据样例，确认没有真实手机号、密码、Cookie、Token。
- [ ] **M6-14 日志脱敏复核**：任务日志、错误日志、审计日志中不出现敏感字段值。
- [ ] **M6-15 交付数据清理**：`outputs` 中不包含测试账号、测试会话、真实抓取媒体或个人数据。
- [ ] **M6-16 权限复核**：未登录不能读取 API、媒体、导出和设置；公开只保留健康检查和静态前端。
- [ ] **M6-17 数据备份说明**：README 说明备份 `app.db` 和 `media/` 的方法与恢复注意事项。

### 9.4 Windows 打包

- [ ] **M6-18 编写 `desktop.spec`**：入口 `backend/run_server.py`，打包后端依赖并把 `frontend/dist` 放入 `frontend_dist`。
- [ ] **M6-19 Playwright 依赖处理**：收集 `playwright` 隐藏导入；运行时使用系统 Chrome/Edge，缺少浏览器时给出明确指引。
- [ ] **M6-20 onedir 构建**：生成 `dist/ChanmamaLiveManager/ChanmamaLiveManager.exe`。
- [ ] **M6-21 首次启动测试**：把构建目录复制到无源码路径，双击 exe，自动打开 `http://127.0.0.1:8765/` 并完成注册。
- [ ] **M6-22 打包写入测试**：确认数据库和媒体写入 `%LOCALAPPDATA%\ChanmamaLiveManager`，不尝试写入临时解压目录。
- [ ] **M6-23 打包抓取测试**：在 exe 版本完成一次 Mock/受控真实抓取和本地视频播放。
- [ ] **M6-24 可选 onefile 脚本**：提供 `--onefile` 构建脚本并标明启动慢、易误报的权衡，不阻塞 onedir 交付。

### 9.5 文档与交付

- [ ] **M6-25 README 总览**：功能、截图/结构、技术栈、目录结构。
- [ ] **M6-26 安装与开发说明**：Python/Node 版本、创建 venv、安装依赖、启动前后端、开发代理。
- [ ] **M6-27 使用说明**：注册、登录目标站、刷新结构感知、创建条件、抓取、查看榜单、回收站、定时任务。
- [ ] **M6-28 配置说明**：列出全部环境变量和数据目录，不出现真实凭据。
- [ ] **M6-29 打包说明**：PyInstaller 构建步骤、Chrome 要求和故障排查。
- [ ] **M6-30 风控与合规说明**：限速、停止条件、禁止并发、人工接管和账号责任。
- [ ] **M6-31 发布检查**：删除临时文件、确认可执行文件可启动、测试报告和最终交付路径明确。
- [x] **M6-36 Git 分支与提交规范**：新增 `docs/GIT_WORKFLOW.md`，同步 `AGENTS.md`、开发宪法与交接入口；所有改动走任务分支，提交中文主题 + 中文正文，`--no-ff` 合并后删除分支（2026-12-28 用户确认）。

### 9.6 恢复顺序与已知阻塞

1. B01～B10 已完成；**B11 / M6-11 删除保护阻塞升级**（作品 #11 已软删除仍在回收站；任务 #5/#6 失败于 `PAGE_STRUCTURE_CHANGED`，只读诊断发现平台 `code=180027` 自动化读取警告，页面暂无数据/卡片 0；已暂停真实站访问、未再重试）。
2. 先由用户人工评估账号状态与平台规则，确认允许继续后再决定是否解除 B11 阻塞；B11 通过前不得进入 B12。
3. 完成 M6-13～M6-17 安全、权限、脱敏和交付数据清理。
4. 按 M6-18～M6-24 编写 `desktop.spec`、构建 onedir，并在无源码目录验证 exe。
5. 最后完成 M6-25～M6-31 文档、配置、打包、风控说明和发布检查。
