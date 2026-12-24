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
