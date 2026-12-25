# 项目技能索引

本目录是 `D:\Desktop\电商素材拉取项目` 的项目级技能库，是开发宪法的操作化补充。技能正文使用 `skill-creator` 规范编写，并在 `AGENTS.md` 中列为开发入口。

| 技能 | 使用场景 | 入口 |
|---|---|---|
| `cmm-feature-delivery` | 任何功能开发、缺陷修复、重构和配置变更的端到端交付 | `cmm-feature-delivery/SKILL.md` |
| `cmm-batch-delivery` | 上下文压缩后恢复开发、M6 小批次推进、最小必要读取与短交接 | `cmm-batch-delivery/SKILL.md` |
| `cmm-crawler-maintenance` | 目标页结构、筛选交互、登录会话、卡片解析、媒体捕获与风控 | `cmm-crawler-maintenance/SKILL.md` |
| `cmm-data-integrity` | 条件指纹、快照差异、视频/文件判重、指标历史、回收站和文件一致性 | `cmm-data-integrity/SKILL.md` |
| `cmm-api-contract` | FastAPI 路由、认证、序列化、错误码和前后端接口契约 | `cmm-api-contract/SKILL.md` |
| `cmm-ops-frontend` | 面向电商运营的 Vue 页面、视觉组件、状态和响应式交互 | `cmm-ops-frontend/SKILL.md` |
| `cmm-safety-review` | 凭据、会话、风控、权限、删除、日志和打包安全审查 | `cmm-safety-review/SKILL.md` |
| `cmm-test-release` | 自动化测试、Mock 验收、真实受控抓取、前端构建和 exe 打包 | `cmm-test-release/SKILL.md` |

## 使用顺序

1. 读取 `DEVELOPMENT_CONSTITUTION.md`。
2. 在 `TASK_CHECKLIST.md` 找到任务编号。
3. 读取一个通用技能 `cmm-feature-delivery` 和至少一个领域技能。
4. 涉及敏感面时增加 `cmm-safety-review`；发布前增加 `cmm-test-release`。
5. 完成实现与证据验证后更新任务清单。

## 新增或修改技能

- 使用 `skill-creator` 的流程和 `scripts/quick_validate.py` 校验。
- 技能名称使用小写字母、数字、短横线；目录名与 `name` 一致。
- `SKILL.md` 只写能改变开发决策的非显然约束；长表格和选择器放到 `references/`。
- 新增或修改技能后同步更新本索引和 `AGENTS.md` 的匹配列表。
- 不在技能目录内写 README、安装说明或占位示例；索引统一放在本文件。
