# Git 分支与提交规范

> 生效日期：2026-12-28
> 适用范围：本仓库全部代码、测试、文档、配置与打包改动。
> 依据：2026-12-28 用户确认的团队规范。

## 1. 原则

1. **所有改动都走分支**：不在 `main` 上直接提交，文档修正也不例外。
2. 每个分支只对应一个任务或一个明确批次，不混入无关重构、格式化和清理。
3. 分支验证通过后才能合并；合并后删除分支，不长期堆积废弃分支。
4. 未通过验证的改动保留在分支或本地，不勾选 `TASK_CHECKLIST.md`，不进入下一批。
5. 提交信息遵循本规范第 4 节；正文必须写清改动原因、验证命令与结果。

## 2. 分支类型

| 类型 | 用途 | 示例 |
|---|---|---|
| `feature/` | 新功能、功能增强 | `feature/m6-18-desktop-spec` |
| `fix/` | 缺陷修复 | `fix/m6-06-guest-login-check` |
| `docs/` | 文档、验收记录、交接与清单更新 | `docs/m6-10-second-crawl-verify` |
| `test/` | 仅新增或修订测试 | `test/m6-12-risk-control-simulation` |
| `refactor/` | 不改变行为的代码重构 | `refactor/m6-20-bundle-layout` |
| `chore/` | 构建脚本、依赖、治理与维护 | `chore/m6-19-playwright-hidden-imports` |

## 3. 分支命名

格式：`<type>/<任务号>-<英文短描述>`。

- `<type>`：上表六种之一。
- `<任务号>`：小写任务编号，如 `m6-10`。
- `<英文短描述>`：小写英文、数字和连字符；用 2–5 个词概括本分支目标，不使用空格、下划线或中文。
- 示例：`docs/m6-10-second-crawl-verify`、`fix/m6-06-guest-login-check`、`feature/m6-18-desktop-spec`。

创建命令示例：

```powershell
git switch -c docs/m6-10-second-crawl-verify
```

## 4. 提交信息

采用 **中文主题 + 中文正文**：首行为简洁中文主题，必要时使用 `类型(范围): 中文主题`；空行后写中文正文，说明改了什么、为什么改、如何验证。

推荐格式：

```text
docs(m6-10): 记录二次抓取验收结果

- 条件 #1 执行一次 top_n=10 二次抓取，任务 #4 成功
- 对比快照 #2/#3：新增 0、保留 10、移出 0
- 验证命令：.venv\Scripts\python.exe work\b10_second_crawl.py（退出码 0）
- 任务：M6-10
```

- 主题不超过 50 个汉字，不以句号结尾。
- 一次提交只做一个逻辑改动；不要把无关文件、真实 `data/`、日志或敏感信息带入提交。
- 正文禁止出现真实手机号、密码、Cookie、Token、完整请求头或敏感响应体。
- 允许的首行类型：`feat`、`fix`、`docs`、`test`、`refactor`、`chore`。历史提交保持原样，不重写历史。

## 5. 分支流程

1. 从最新 `main` 创建分支：
   - `git switch main`
   - `git pull --ff-only`（仅在需要时）
   - `git switch -c <type>/<任务号>-<描述>`
2. 在分支上开发、运行验证、更新任务清单与交接。
3. 在分支上提交，推送远端同名分支：
   - `git push -u origin <branch>`
4. 验证通过后合并回 `main`，保留分支合并轨迹：
   - `git switch main`
   - `git merge --no-ff <branch> -m "合并：<任务号> <中文说明>"`
   - `git push origin main`
   - `git branch -d <branch>`
   - `git push origin --delete <branch>`
5. 验证失败或阻塞：不合并、不勾选任务，保留分支并在 `TASK_CHECKLIST.md` 阻塞区记录；不得在 `main` 上继续下一批。

## 6. 推送与保护

- 不强制推送（`--force` / `--force-with-lease` 默认禁用），不重写已推送历史。
- 推送前必须 `git status --short --branch` 确认工作区干净、当前分支正确。
- 不提交 `.env`、`data/`、`target_session/`、真实媒体、日志、`work/` 等被 `.gitignore` 忽略的内容。
- 推送失败时先检查网络、远端状态和本地差异，不得用强制推送解决。

## 7. 与任务验收的关系

- 每个 M6 批次对应一个分支和至少一次中文提交；文档记录分支名、提交哈希、验证命令与退出码。
- `TASK_CHECKLIST.md` 是任务状态的唯一来源；分支存在或 PR 存在不等于任务通过。
- 本规范自 2026-12-28 起执行；历史提交不回改。
