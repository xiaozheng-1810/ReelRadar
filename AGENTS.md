# AGENTS.md · 项目工作入口

项目根目录：`D:\Desktop\电商素材拉取项目`

## 强制入口

在本项目中进行任何代码、测试、脚本、文档或打包修改之前，必须：

1. 完整读取 `DEVELOPMENT_CONSTITUTION.md`（开发宪法）。
2. 查阅 `TASK_CHECKLIST.md`，找到对应任务编号与验收条件。
3. 根据任务领域读取 `skills/` 中至少一个匹配的 `SKILL.md`：
   - 通用实现：`skills/cmm-feature-delivery/SKILL.md`
   - 小批次开发/上下文交接：`skills/cmm-batch-delivery/SKILL.md`
   - 爬虫/筛选/登录/媒体：`skills/cmm-crawler-maintenance/SKILL.md`
   - 数据/判重/快照/回收站：`skills/cmm-data-integrity/SKILL.md`
   - API/认证/序列化：`skills/cmm-api-contract/SKILL.md`
   - Vue/UX：`skills/cmm-ops-frontend/SKILL.md`
   - 安全/风控/权限/打包审查：`skills/cmm-safety-review/SKILL.md`
   - 测试/构建/真实受控验收/发布：`skills/cmm-test-release/SKILL.md`
4. 按 `docs/GIT_WORKFLOW.md` 执行分支与提交规范：所有改动都走任务分支，分支名带任务号和英文短描述，提交使用中文主题 + 中文正文，验证通过后用 `--no-ff` 合并回 `main` 并删除分支。
5. 当前执行范围以 `TASK_CHECKLIST.md` §6.6 为准（2026-12-30）：D1 打包 onedir、M6-38 风控识别优化、M6-41 风控后暂停关联定时任务、D2 打包交付收尾**全部已完成**；当前交付物为重新打包的 `dist\ChanmamaLiveManager\` 与根目录 `README.md`；M6-11 真实站删除保护保持暂缓、不阻塞交付。不访问目标站、不恢复平台拉取、不重启正式后端。
6. 交接先读 `docs/HANDOVER.md`（交接总览，包含阅读顺序、交接验收与任务入口）；带日期的状态快照见 `docs/CURRENT_STATUS.md`，未完成项与改造待办见 `docs/KNOWN_ISSUES.md`，任务状态仍以 `TASK_CHECKLIST.md` §6.6 为准。

如果需求不在任务清单中，先在 `TASK_CHECKLIST.md` 增加任务编号和验收条件，再开始实现。

## 不可违反的项目红线

- 真实账号密码、Cookie、Token 不得进入源码、日志、截图、测试数据、README 或构建产物。
- 不破解目标站加密、签名、验证码或权限控制；使用已登录浏览器真实交互。
- 抓取必须单并发、随机等待、可取消；遇到 403/429/验证码/频繁提示/登录失效立即停止，禁止自动重试。
- 同一条件由规范化筛选 JSON 的 SHA-256 指纹保证；已有历史的条件下不得直接改筛选字段。
- 视频按 `platform + platform_video_id` 主判重，文件按 SHA-256 二次判重。
- 软删除作品再次被抓到时绝不自动恢复；彻底删除仅限回收站且需检查共享文件引用。
- 待适配筛选项必须在界面明示，后端必须拒绝，不得静默忽略。
- 数据文件写入配置的数据目录；删除文件前必须确认路径在数据目录内。
- 用户界面使用中文业务语言，错误提示说明“发生了什么、为什么停止、下一步怎么做”。
- 没有测试或可复核证据，不得勾选 `TASK_CHECKLIST.md` 中的完成项。

## 交付前

- 运行相关 pytest、前端构建和必要的安全/打包检查。
- 更新 `TASK_CHECKLIST.md` 的勾选状态及阻塞记录。
- 最终回复列出：任务编号、改动文件、验证结果、剩余风险或阻塞。
