# 项目交接与当前状态（上下文压缩用）

> 快照时间：2026-12-25
> 项目根目录：`D:\Desktop\电商素材拉取项目`
> 当前分支：`main`
> 当前功能基线：`0ed7379 feat: complete M6-34 dev startup scripts`
> 当前工作区：M6-34 已提交并推送，工作区干净；后续开发以最新 HEAD 为准。
> **当前状态：M6 仍处于集成测试与打包前阶段；M6-32、M6-33、M6-34 已完成，其余 M6 任务未完成。**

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
| M6 | 集成测试、真实验收与 Windows 打包（含最终验收） | 3 | 44 |
| **合计** |  | **168** | **44** |

### 已完成提交

```text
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

> 本次提交主题：M6-34 前后端开发启动脚本。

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

最近可复核验证（截至 2026-12-25）：

```text
后端：71 passed, 1 warning（2026-12-24 M6-32 历史记录；M6-34 未改后端业务逻辑）
前端：npm run build 成功（2026-12-25 M6-33，1601 modules）
M6-34：PowerShell -CheckOnly 与隔离端口实际启动冒烟通过（见 docs/VERIFICATION_LOG.md）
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
- `.env`：从 `.env.example` 复制的空白模板；真实凭据未写入。
- `data/app.db`：本机开发 SQLite 数据库。
- `data/target_session/state.json`：本机目标站会话；可能过期，属于敏感本地数据。
- `data/media/`：本机媒体目录；真实受控测试临时文件已清理。
- `work/`：探测、冒烟脚本和截图，全部为中间文件。
- `.agents/skills`：项目内技能入口（指向 `skills/`）。

当前没有真实手机号、密码、Cookie、Token 被写入源代码、README、测试、验证记录或 Git 跟踪文件。

2026-12-25 检查时，本机 `127.0.0.1:8765` 仍由后端进程监听（PID 26096）；该进程和 `data/` 均为本机运行态，不进入 Git。M6-34 的隔离冒烟使用端口 8876/5174、临时数据目录和独立进程树，结束后已停止并清理；现有服务与工具运行时 Node 进程未受影响。

---

## 6. 已知警告与风险

1. **Starlette TestClient 警告**：当前测试使用 `httpx` 与 TestClient，出现 1 条弃用警告；不影响 71 项测试通过。
2. **图标包弃用警告**：`npm install` 提示 `lucide-vue-next@0.468.0` 已弃用，建议后续迁移到 `@lucide/vue`，但不阻塞当前构建。
3. **目标站页面可能改版**：抓取器依赖当前 DOM 选择器与 CDN 请求行为；页面变化后会触发 `PAGE_STRUCTURE_CHANGED`，需要重新结构感知和更新选择器。
4. **目标站会话可能过期**：`data/target_session/state.json` 仅用于本机恢复；过期时在系统设置打开登录窗口，或用环境变量配置目标站凭据。
5. **M6 打包尚未验证**：PyInstaller、Playwright 隐藏依赖、Windows 干净目录启动尚未执行。
6. **后端 pytest 重跑挂起（2026-12-25）**：执行 `.venv\Scripts\python.exe -m pytest backend\tests -q` 后进程长时间无输出并已终止；本次 M6-33 未改动后端，M6-01 仍需重新验证。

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

M6-34 启动脚本已完成；其余 M6 待办仍以 `TASK_CHECKLIST.md` 为准。恢复后先读取 M6，再按以下顺序执行：

1. **M6-01～M6-05 自动化测试与 Mock 集成**
   - 复核 pytest 全量、TestClient、Mock Crawler 成功/失败/取消路径。
   - 复核干净安装后的前端构建。
2. **M6-06～M6-12 真实受控验收**
   - 复核登录、结构感知、单条件前 10 条、文件保存、二次抓取差异、删除保护、风控停止。
   - 如会话过期，先人工完成登录；不要打印或写入凭据。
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

完成标准：**M6 剩余 45 项全部勾选，`TASK_CHECKLIST.md` 达到 212/212，exe 在干净目录可启动，凭据扫描为 0 命中。**
