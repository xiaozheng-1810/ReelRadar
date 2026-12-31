# 部署发布与回滚手册

> 适用版本：1.0.0 ｜ 适用对象：发布负责人、维护人 ｜ 最后核对：2026-12-31
> 本文只讲“怎么发布、怎么回滚、怎么备份恢复”。日常启动与故障处理见 [运维手册](OPERATIONS.md)。

## 1. 交付物与版本基线

| 项 | 内容 |
|---|---|
| 交付物 | `dist\ChanmamaLiveManager\`（PyInstaller onedir，整个目录分发，不能只拷 exe） |
| 启动程序 | `dist\ChanmamaLiveManager\ChanmamaLiveManager.exe` |
| 说明入口 | 根目录 [README.md](../README.md) |
| 当前基线 | `main` 分支 `c9eb8dc`（M6-44 图标完成）；打包时间 2026-12-30 14:56:09，exe 12,337,722 字节，274 个文件 |
| 运行数据 | 打包版 `%LOCALAPPDATA%\ChanmamaLiveManager\`；开发版项目 `data\`（两者独立） |
| 已知保留项 | M6-11 真实站删除保护验收暂缓，不阻塞交付 |

发布前请以 `git log -1`、实际构建时间和产物文件为准，不要照抄本文数字。

## 2. 发布前检查

### 2.1 代码与分支

```powershell
cd D:\Desktop\电商素材拉取项目
git status --short --branch          # 必须干净、位于任务分支
git log -1 --oneline                 # 确认 HEAD
```

- 所有改动走任务分支并按 [GIT_WORKFLOW.md](GIT_WORKFLOW.md) 提交；`main` 上不直接提交。
- 确认本次发布包含哪些任务编号，并检查 [TASK_CHECKLIST.md](../TASK_CHECKLIST.md) §6.6 勾选与 [VERIFICATION_LOG.md](VERIFICATION_LOG.md) 证据。

### 2.2 自动化门禁

```powershell
# 后端测试（全量，最多等待 300 秒）
.venv\Scripts\python.exe -m pytest backend\tests -q

# 前端依赖与构建（最多等待 300 秒；当前环境 npm 通过 npm.cmd 调用）
cd frontend
npm.cmd ci
npm.cmd run build
```

- 也可用 `powershell -ExecutionPolicy Bypass -File scripts\run_checks.ps1` 一次跑后端测试与前端构建（已有 `node_modules` 时不会重装）。
- 打包依赖检查：`powershell -ExecutionPolicy Bypass -File scripts\build_desktop.ps1 -CheckOnly`（检查 PyInstaller 与 Playwright 是否可用）。
- 最近一次基线（2026-12-30，M6-44）：后端 104 passed、1 warning；前端构建退出码 0。若本次只改文档，可沿用已有证据并注明未重跑业务测试。

### 2.3 数据与敏感信息检查

- 确认不会提交或打包 `.env`、`data/`、媒体、会话 `state.json`、日志、`work/`、数据库。
- 确认本次改动不包含真实账号、密码、Cookie、Token、截图中的会话信息。
- 如需发布真实站相关修复，先确认用户已明确授权访问目标站；默认发布流程**不访问目标站、不恢复平台拉取**。

## 3. 构建步骤

```powershell
cd D:\Desktop\电商素材拉取项目
# 完整构建：前端构建 + PyInstaller onedir；最多等待 600 秒
powershell -ExecutionPolicy Bypass -File scripts\build_desktop.ps1

# 前端未改动时复用 frontend\dist，只重新打包
powershell -ExecutionPolicy Bypass -File scripts\build_desktop.ps1 -SkipFrontend
```

- 脚本位置：`scripts\build_desktop.ps1`；配置：根目录 `desktop.spec`；入口：`backend\run_server.py`。
- 产物：`dist\ChanmamaLiveManager\ChanmamaLiveManager.exe` 与 `_internal\`。改动会重建 `build\` 与 `dist\`，不要手工修改产物内文件。
- 打包配置把 `frontend\dist` 复制为包内 `frontend_dist`，EXE 图标来自 `frontend\public\app-icon.ico`；确认 `frontend\dist\index.html` 在打包前已更新。

## 4. 发布验收

### 4.1 程序自检（不启动服务）

```powershell
dist\ChanmamaLiveManager\ChanmamaLiveManager.exe --version
dist\ChanmamaLiveManager\ChanmamaLiveManager.exe --self-check
```

- `--version` 应输出版本号并返回 0。
- `--self-check` 输出 JSON：`frozen=true`、`frontend_built=true`、`playwright_driver_ok=true`、`chrome_launch_ok=true`，退出码 0。失败时看 `browser_guidance` / `error`，不访问目标站。

### 4.2 干净目录与隔离数据验收

- 把整个 `dist\ChanmamaLiveManager\` 复制到**无源码**的临时目录，不要只复制 exe。
- **重要安全边界**：打包版启动时默认使用 `%LOCALAPPDATA%\ChanmamaLiveManager` 真实数据；做验收或 Mock 演示必须先把 `CMM_DATA_DIR` 指向独立临时目录，避免污染现有用户数据。
- 设置隔离数据目录后启动程序，确认：页面能打开、首次建库、可注册登录（本地应用账号）、页面标题为“归领素材雷达”；`/api/health` 返回 `ok=true`、`frontend_built=true`，并核对 `data_dir` 指向隔离目录。
- 如需验证抓取流程，使用 Mock 模式：设置 `CMM_MOCK_CRAWL=1`，并把 `mock_video.mp4`、`mock_cover.png` 放入 `CMM_MOCK_MEDIA_DIR`（默认数据目录下 `mock_media`）。Mock 不访问目标站、不启动调度；确认作品入库、视频可播放、软删除/回收站/恢复流程正常。
- 验收完成后停止进程，删除临时目录，不影响正式数据。

### 4.3 交付目录干净性检查

```powershell
# 示例：目录中不应出现敏感文件或运行数据（按需调整路径）
Get-ChildItem dist\ChanmamaLiveManager -Recurse -Force -File |
  Where-Object { $_.Name -match '^\.env$|^app\.db$|\.db-wal$|\.db-shm$|^state\.json$|\.mp4$|\.log$' }
```

- 预期无输出（Playwright 依赖自带的图标资源除外）；确认目录内没有 `data/`、数据库、会话、媒体、日志、测试账号。
- 发布记录写明：任务编号、分支/提交、构建时间、测试结果、验收项、遗留风险。证据写入 [VERIFICATION_LOG.md](VERIFICATION_LOG.md)。

## 5. 发布与分发

- 分发整个 `dist\ChanmamaLiveManager\` 目录，可压缩为 zip；接收方需要 Windows 10/11、系统 Chrome 或 Edge。
- 打包版**不读取项目 `.env`**，所有配置通过启动环境变量提供；需要覆盖数据目录、端口、浏览器路径时，在启动前设置 `CMM_DATA_DIR`、`CMM_PORT`、`CMM_CHROME_PATH` 等。
- 接收方首次使用：解压 → 双击 exe → 注册本地应用账号 → 系统设置登录目标站。数据自动写入 `%LOCALAPPDATA%\ChanmamaLiveManager`。
- 升级时不要删除用户数据目录；详见第 6 节与 [运维手册](OPERATIONS.md)。

## 6. 备份、恢复与回滚

### 6.1 备份（升级或回滚前必须做）

SQLite 使用 WAL 模式，**只复制 `app.db` 可能丢失最新数据**。当前项目**没有在线备份接口**，备份必须停服后整体复制数据目录（能否增加在线备份见 [已知问题与改造待办](KNOWN_ISSUES.md)）。

```powershell
# 1. 先关闭应用（打包版关闭其控制台窗口；开发版在运行窗口按 Ctrl+C）
# 2. 确认 8765 已无监听
Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue

# 3. 完整复制整个数据目录（含 app.db、可能存在的 app.db-wal/app.db-shm、media、target_session）
$backup = "C:\CMM_backups\$(Get-Date -Format yyyyMMdd_HHmmss)"
New-Item -ItemType Directory -Force $backup | Out-Null
Copy-Item "$env:LOCALAPPDATA\ChanmamaLiveManager" "$backup\data" -Recurse
```

- 开发版把源路径换成项目 `data\`；`CMM_DATA_DIR` 被覆盖时以实际配置为准。
- 不要只复制 `app.db` 或只复制 `media\`；几者必须作为一套一起备份、一起恢复。
- 不要手工删除 `app.db-wal` / `app.db-shm`（其中可能包含尚未合并的最新数据）。
- 备份含目标站会话 `target_session\state.json` 与本地账号会话数据，属于敏感文件，不得放入 Git、聊天或公开网盘；按组织的数据保护要求保存和销毁。
- 备份目录建议按日期与版本命名（如 `20261231_v1.0.0`），便于回滚时选择。

### 6.2 恢复与回滚步骤

1. 关闭应用，确认没有排队/运行中的抓取任务，确认 8765 无监听。
2. 把当前数据目录整体改名留档（不要直接覆盖或删除，例如 `ChanmamaLiveManager.bak-20261231`）。
3. 把备份目录复制回原数据目录位置，保持 `app.db`（及备份中存在的 `-wal`/`-shm`）、`media\`、`target_session\` 一起恢复；不要只恢复数据库或只恢复媒体。
4. 启动新版（或旧版）exe；检查 `/api/health`、登录、工作台统计、作品库视频播放、榜单快照、回收站、定时任务是否符合预期。
5. 如新版有缺陷需要回滚到旧构建：停服 → 用旧 `dist\ChanmamaLiveManager\` 目录替换程序目录（旧版程序保留备份）→ 用升级前数据备份恢复数据目录 → 启动旧版验证。

### 6.3 数据与版本兼容限制

- 当前 `backend/app/database.py` 的 `init_db()` 只执行 `create_all()` 与一个幂等索引创建，**没有正式数据库迁移框架**；新增列不会自动加到已有 SQLite 表。回滚数据库或跨版本升级前必须先备份，并确认目标程序对现有数据结构兼容。
- 若旧版程序无法读取新库（例如结构变更后），应使用升级前备份恢复整库，而不是只替换 exe。
- 更详细的数据结构说明见 [技术架构与代码导读](ARCHITECTURE.md)。

## 7. 发布回滚判定与记录

出现以下任一情况立即停止发布并按第 6.2 节回滚：

- 启动失败、`--self-check` 失败、页面打不开或静态资源缺失。
- 交付目录出现 `.env`、数据库、会话、媒体、日志或真实凭据。
- 登录、条件抓取、作品播放、回收站等关键路径验证失败。
- 数据目录被写错位置，或出现未经授权的目标站访问/自动重试。

回滚后记录：时间、触发原因、回滚到的程序版本与数据备份路径、验证结果、后续修复任务编号；并同步更新 [TASK_CHECKLIST.md](../TASK_CHECKLIST.md) 与 [VERIFICATION_LOG.md](VERIFICATION_LOG.md)。未验证的发布项不得勾选完成。
