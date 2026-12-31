# 交接总览与任务清单

> 项目：归领素材雷达（电商素材拉取项目 / ChanmamaLiveManager）
> 交接基线：`main` 分支 `c9eb8dc`（M6-44 应用图标完成，2026-12-30）；本文最后核对 2026-12-31
> 文档入口建议：**先读本文**，按第 2 节顺序阅读其余文档。

## 1. 一句话交接说明

这是一个**面向电商部门的 Windows 本地直播引流素材管理工具**：按筛选条件抓取蝉妈妈「直播引流素材」当前排序前 10 条（默认）视频，保存 MP4、封面、账号/投放指标、来源链接与榜单快照；同一条件再次抓取时与上次成功快照比较新增/保留/移出；提供中文 Vue 运营后台（工作台、筛选条件、当前榜单、抓取任务、作品库、回收站、定时任务、系统设置）和打包版 exe。

当前状态要点：
- 核心功能（M0～M5、M6-01～M6-10、M6-32～M6-36）与 D1/D2、M6-38、M6-41、M6-42、M6-43、M6-44 已完成并有验证记录（见 [VERIFICATION_LOG.md](VERIFICATION_LOG.md)、[TASK_CHECKLIST.md](../TASK_CHECKLIST.md) §6.6）。
- **平台真实抓取当前暂停，不自动重试**；最近一次真实抓取为 2026-12-30 在**打包版**执行（3 条视频、3 张封面、快照 #1，`risk_detected=false`）。M6-11 真实站删除保护验收暂缓、不阻塞交付，保持未勾选。
- 交付物为 `dist\ChanmamaLiveManager\`（onedir，整个目录分发）与根目录 [README.md](../README.md)；当前 exe 为 2026-12-30 14:56:09 构建（12,337,722 字节、274 文件，含 M6-44 图标）。
- 后端测试 2026-12-31 重跑：104 passed, 1 warning，退出码 0（测试用临时数据，未访问目标站、未启动正式后端、未改动运行数据）。
- 本批为纯文档交接整理（M6-45），未改业务代码、数据库、媒体或构建产物。

## 2. 接手阅读顺序（建议按序）

1. **本文**：范围、入口、现状、任务清单与验收。
2. [部署发布与回滚手册](DEPLOYMENT_ROLLBACK.md)：怎么构建、验收、分发、备份、恢复、回滚。
3. [运维手册](OPERATIONS.md)：日常启动、配置、巡检、故障与红线。
4. [后台与业务使用手册](USER_MANUAL.md)：运营人员怎么用页面、各状态含义、限制。
5. [技术架构与代码导读](ARCHITECTURE.md)：代码结构、数据模型、API、关键数据流与测试对应。
6. [已知问题与改造待办](KNOWN_ISSUES.md)：未完成事项、风险与建议改造顺序。

参考（按需）：
- [README.md](../README.md)：最小启动/使用/备份/打包说明。
- [DEVELOPMENT_CONSTITUTION.md](../DEVELOPMENT_CONSTITUTION.md)：项目最高约束（强读）。
- [AGENTS.md](../AGENTS.md)：工作入口与红线。
- [TASK_CHECKLIST.md](../TASK_CHECKLIST.md) §6.6：唯一任务状态与验收记录。
- [docs/DEVELOPMENT_SETUP.md](DEVELOPMENT_SETUP.md)：开发环境安装与启动。
- [docs/GIT_WORKFLOW.md](GIT_WORKFLOW.md)：分支与提交规范。
- [skills/`cmm-*`](../skills/)：按领域在开发前读取（功能交付/爬虫/数据/API/前端/安全/测试发布）。
- [docs/CURRENT_STATUS.md](CURRENT_STATUS.md)、[docs/HANDOFF.md](HANDOFF.md)、[docs/VERIFICATION_LOG.md](VERIFICATION_LOG.md)、[docs/M6_EXECUTION_PLAN.md](M6_EXECUTION_PLAN.md)：带日期的状态与历史证据，以 Git/实际构建为准，不把过期数字当现状。

说明：`docs/HANDOFF.md` 原有 40KB 是按批次堆叠的上下文日志，`docs/CURRENT_STATUS.md` 是 2026-12-30 的状态快照；两者保留为历史记录（顶部加了指路提示），**持续更新的交接入口以本文与上述 6 份文档为准**。

## 3. 交接范围与交付物

### 3.1 本次交接包含

- 全部源代码、测试、脚本、打包配置、项目技能与文档（Git 仓库，`main` 基线 `c9eb8dc`）。
- 打包版程序目录 `dist\ChanmamaLiveManager\`（Git 忽略的构建产物，需按 [部署发布与回滚手册](DEPLOYMENT_ROLLBACK.md) 可重新构建；**整个目录一起交付**）。
- 根目录 `README.md` 与 `docs/` 下交接文档（本批新增 6 份）。
- Git 历史、任务清单与验证记录（证据链）。

### 3.2 不在代码仓库/文档中交付的内容

- **运行数据不属于交接文档**：打包版数据 `%LOCALAPPDATA%\ChanmamaLiveManager\`（当前用户界面使用的数据：3 条真实视频、3 张封面、快照 #1、目标站会话）与开发版项目 `data\`（20 条作品：19 活跃 + 1 回收站；快照 #1/#2/#3；VideoFile 44 行、其中 40 行当前文件；`media\` 39 个文件；作品 #11 回收站保留；详见 [CURRENT_STATUS.md](CURRENT_STATUS.md) 的记录）。
- `.env`、目标站会话 `target_session\state.json`、本地应用账号/会话、媒体文件、数据库 `app.db`（含 WAL/SHM）、`work/` 临时证据与日志、PyInstaller 中间目录 `build\` 均被 Git 忽略，**不得提交、不得放进交付文档**。
- 如需要把业务数据交给接手方，应按 [部署发布与回滚手册](DEPLOYMENT_ROLLBACK.md) 第 6 节停服整体备份/恢复，通过受控渠道传输，并注意其中含目标站会话和本地账号会话等敏感信息。
- 真实账号密码、Cookie、Token、目标站手机号等**不得写入任何文档/仓库/交付包**；运维环境凭据由接手方按当地流程单独配置。

### 3.3 外部依赖与责任边界

| 依赖 | 说明 | 责任/注意 |
|---|---|---|
| 目标站（蝉妈妈）账号与登录会话 | 真实抓取需要已登录会话；会话保存于各自数据目录的 `target_session\state.json` | 账号与平台合规由使用方负责；平台可能风控/改版，遇 403/429/验证码/登录失效/180027 立即停止，不自动重试 |
| Windows 10/11 + 系统 Chrome 或 Edge | 打包版需要本机浏览器（用于登录与抓取）；可通过 `CMM_CHROME_PATH` 指定 | 验收/排障先运行 `--self-check` |
| Python 3.11+ / Node.js 20+ | 仅本地开发、测试与重新打包需要；打包版运行不需要开发环境 | 当前开发机 Python 3.14.6、Node 24.15.0（npm 需用 `npm.cmd`） |
| Git 远端 `origin` | 代码托管（仓库已配置远端）；本批文档按规范走任务分支并合并推送 | 不强制推送、不重写历史 |
| 外部云服务 | 无：应用只访问本机 `127.0.0.1:8765` 与目标站；前端不依赖外部 CDN | 离线可用 |
| `work/` 证据与历史本机数据 | 大量浏览器截图/结果 JSON/备份在 Git 忽略目录 | 不属于源码交付；是否转交由双方另定，注意敏感信息 |

## 4. 当前基线核对（2026-12-31）

| 核对项 | 结果 | 证据 |
|---|---|---|
| `main` / `origin/main` | `c9eb8dc51bc85d3f500099a3f45ea2f867e9ddaa` | `git rev-parse HEAD`、`git rev-parse origin/main` |
| 工作分支 | `docs/m6-45-handover-docs`（本文档任务） | `git branch --show-current` |
| 后端测试 | **104 passed, 1 warning**，退出码 0 | `.venv\Scripts\python.exe -m pytest backend\tests -q`（约 9.76s；warning 为依赖链 httpx 弃用提示） |
| 前端产物 | `frontend\dist\index.html` 存在（M6-44 重建，含新图标）；本批未重建 | 目录检查 |
| 打包产物 | `dist\ChanmamaLiveManager\ChanmamaLiveManager.exe` 12,337,722 字节，含 `_internal`；M6-44 记录 274 文件、2026-12-30 14:56:09 | 目录与历史证据，本批未重打包 |
| 服务状态 | 本次文档任务未启动后端/exe，未访问目标站，未修改 `data\` 与 `%LOCALAPPDATA%\ChanmamaLiveManager` | 本批操作记录 |
| 依赖工具 | Python 3.14.6（`.venv`）；Node 24.15.0（`npm --version` 受执行策略限制，需 `npm.cmd`）；`frontend\package-lock.json` 已跟踪 | 版本命令与 `git ls-files` |

> 交接时请实时复核上述数字：`git log -1`、测试结果、构建产物时间与文件数可能因后续任务变化。

## 5. 任务清单与完成状态

**唯一状态来源是 [TASK_CHECKLIST.md](../TASK_CHECKLIST.md) §6.6**。当前范围内已完成（勾选）任务与验收摘要：

| 编号 | 工作 | 状态 | 验收摘要/证据位置 |
|---|---|---|---|
| D1 | 打包 Windows onedir 程序 | 已完成（2026-12-28） | `desktop.spec`、`scripts/build_desktop.ps1`；干净目录 `--version`/`--self-check`；Mock 入库与本地播放；见 [TASK_CHECKLIST.md](../TASK_CHECKLIST.md) §6.6 |
| D2 | 打包交付收尾（原 D2+D3 合并） | 已完成（2026-12-30） | 重新打包 exe 含 M6-38/M6-41/M6-42；README；交付目录干净；见 §6.6 与 [VERIFICATION_LOG.md](VERIFICATION_LOG.md) |
| M6-38 | 平台 `code=180027`/自动化读取风控识别 | 已完成（2026-12-30） | `crawler.py`/`target_login.py` 识别并按 `RISK_CONTROL` 停止、不重试；`test_crawler.py`/`test_target_login.py` 回归 |
| M6-41 | 风控后暂停关联定时任务 | 已完成（2026-12-30） | `jobs.py::_pause_risk_schedules` 暂停同条件 `enabled` 定时任务（`next_run_at=None`），其他条件不受影响；`test_jobs.py` 回归 |
| M6-42 | 真实抓取本地保护闸门 | 已完成（2026-12-30） | `crawl_gate.py`：风控冷却 120 分钟、最小间隔 60 分钟、每日上限 2 次（均可配 0 关闭）；被拒 429 且不发平台请求；`test_crawl_gate*.py` |
| M6-43 | 真实抓取 3 条 + 本地功能复验 | 已完成（2026-12-30） | 用户授权后打包版仅一次成功：任务 #1 success、3 视频 + 3 封面、快照 #1 ranked=3、`risk_detected=false`；项目 `data/` 首次尝试为登录失效（任务 #7），保留为历史；见 §6.6、VERIFICATION_LOG |
| M6-44 | 应用图标设计与接入 | 已完成（2026-12-30） | 原创 SVG + 多尺寸 PNG + 7 帧 ICO；favicon/侧栏/登录页/exe 图标；前端构建、104 passed、隔离浏览器与重打包后 exe 检查通过；见 §6.6 |
| M6-45 | 项目交接文档（6 份） | 已完成（2026-12-31） | 本文与 [DEPLOYMENT_ROLLBACK.md](DEPLOYMENT_ROLLBACK.md)、[OPERATIONS.md](OPERATIONS.md)、[USER_MANUAL.md](USER_MANUAL.md)、[ARCHITECTURE.md](ARCHITECTURE.md)、[KNOWN_ISSUES.md](KNOWN_ISSUES.md)；验证见 [VERIFICATION_LOG.md](VERIFICATION_LOG.md) |

保留/暂缓项：
- **M6-11 真实站删除保护验收**：暂缓、保持未勾选、不阻塞交付；不得用 Mock/单元测试冒充通过；需用户明确授权并满足真实站条件后按受控流程验证。
- D3 已并入 D2，保留编号作追溯；旧 M6-11～M6-31 部分编号保留历史，不再逐项执行；M6-24 onefile、旧六篇拆分文档、最终验收 14 项逐条复盘已确认省略。
- 本地真实抓取当前暂停；不自动重试、不自动启动/停止用户应用、不访问目标站。再次真实抓取需用户明确发起并受本地闸门约束。

## 6. 接手操作清单（按顺序做一遍）

- [ ] 从 Git 拉取/确认代码与文档基线；读本文件与其余 5 份交接文档。
- [ ] 确认交付版：`dist\ChanmamaLiveManager\ChanmamaLiveManager.exe --version` 与 `--self-check` 成功；核对 `data_dir` 输出是预期位置（默认 `%LOCALAPPDATA%\ChanmamaLiveManager`）。
- [ ] 确认要操作的是哪套数据目录（打包版 vs 项目 `data\`），并在交接记录中写明；不要把两套混用/互相复制。
- [ ] **先备份**：停止应用后整体复制数据目录到安全位置（含 WAL/SHM、media、target_session），并验证备份可读。参见 [部署发布与回滚手册](DEPLOYMENT_ROLLBACK.md) 第 6 节。
- [ ] 启动应用（验收/Mock 演示时设置独立 `CMM_DATA_DIR` 与 `CMM_MOCK_CRAWL=1`，不要污染正式数据），检查 `/api/health`、登录本地应用账号。
- [ ] 在“系统设置”确认目标站登录状态；需要真实抓取时，由负责人明确授权后再人工登录与发起，遵循风控红线。
- [ ] 走一遍日常业务：工作台 → 筛选条件（查看待适配提示）→ 当前榜单 → 作品播放/详情 → 回收站恢复/彻底删除确认；仅在无人使用的测试数据上做删除/彻底删除演练。
- [ ] 确认谁负责：目标站账号与平台合规、数据备份与恢复演练、发布构建/回滚、日常巡检、安全与凭据管理；记录在本交接记录中。
- [ ] 复核 [TASK_CHECKLIST.md](../TASK_CHECKLIST.md) §6.6 与 [KNOWN_ISSUES.md](KNOWN_ISSUES.md)，选择下一批任务时先建分支与任务编号。
- [ ] 读 [DEVELOPMENT_CONSTITUTION.md](../DEVELOPMENT_CONSTITUTION.md)、[GIT_WORKFLOW.md](GIT_WORKFLOW.md) 与对应 `skills/cmm-*` 后再改代码；改完运行测试/构建并按规范提交。

## 7. 交接验收与签字

建议交接双方共同确认以下各项并在下方记录（完成后可复制本表到交接记录/工单）：

| 验收项 | 通过标准 | 结果/证据 | 确认人/日期 |
|---|---|---|---|
| 文档可在仓库中打开、链接与路径正确 | 6 份文档 + 索引链接可读，无真实凭据/敏感数据 |  |  |
| 代码基线一致 | `git status` 干净（或在任务分支）；`git log -1` 与交接记录一致 |  |  |
| 可复现测试 | 后端 pytest 通过（基线 104 passed, 1 warning）；前端可构建 |  |  |
| 可启动与自检 | `--version`/`--self-check` 通过；页面可打开、可登录本地账号 |  |  |
| 数据备份与恢复可用 | 已知数据目录位置；完成过备份并验证可恢复（或明确演练计划） |  |  |
| 业务功能可用 | 能查看已有作品/榜单；Mock 独立数据目录下完成一次抓取/播放/回收站演练（可选） |  |  |
| 风控与安全边界知晓 | 接手人确认单并发、随机等待、不破解、不自动重试、凭据不入库/文档、交付包干净 |  |  |
| 未完成项明确 | M6-11 暂缓、真实抓取暂停及本地保护限制已交接；后续任务有负责人 |  |  |

**交接人**：____________　**接手人**：____________　**日期**：____________

## 8. 下一步建议与已知风险摘要

- 先按第 6 节核对环境与备份，再阅读 [KNOWN_ISSUES.md](KNOWN_ISSUES.md) 的 P0 项（数据库迁移机制、在线备份能力），由负责人决定是否立项整改。
- 保持当前红线：不自动重试真实抓取、不恢复平台拉取、不重启正式后端/不自动操作用户应用，除非用户明确授权。
- 本次文档任务未改动业务代码、未访问目标站、未修改两套本机数据；若文档与实际界面/脚本有出入，以实际代码与受控验证为准，并同步修正文档与任务记录。
