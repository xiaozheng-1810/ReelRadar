# 电商素材拉取项目

面向电商部门的本地直播引流素材管理工具：

- 按筛选条件抓取蝉妈妈「直播引流素材」当前排序前 10 条视频；
- 保存 MP4、封面、账号与投放指标、来源链接和榜单快照；
- 同条件再次抓取时与本地最近一次快照比较更新；
- 提供 Vue 中文运营后台、任务中心、回收站、定时任务和本地 Windows exe。

## 当前阶段

M0～M5 已完成，前后端核心功能、Vue 管理端和本地数据链路已落地；当前处于 M6 集成测试、真实受控验收与 Windows 打包阶段，剩余任务以 `TASK_CHECKLIST.md` 为准。

## 项目入口

- `DEVELOPMENT_CONSTITUTION.md`：开发宪法
- `AGENTS.md`：代理与协作入口
- `TASK_CHECKLIST.md`：任务清单与验收条件
- `skills/README.md`：项目技能索引
- `docs/DEVELOPMENT_SETUP.md`：开发环境安装与启动
- `docs/TASK_BOARD_RULES.md`：任务看板与证据规则
- `docs/VERIFICATION_LOG.md`：验证记录

## 快速开始

```powershell
cd D:\Desktop\电商素材拉取项目
powershell -ExecutionPolicy Bypass -File scripts\setup_dev.ps1

# 终端 1：启动后端
powershell -ExecutionPolicy Bypass -File scripts\start_backend.ps1

# 终端 2：启动前端
powershell -ExecutionPolicy Bypass -File scripts\start_frontend.ps1
```

两个启动脚本都支持从任意目录执行和 `-CheckOnly` 自检；后端支持 `-NoBrowser`，前端支持 `-Port <端口>` 覆盖 Vite 默认端口。

详细说明见 `docs/DEVELOPMENT_SETUP.md`。

## 安全提示

真实目标站账号密码只允许写入本机 `.env` 或通过登录窗口输入；`.env`、`data/`、浏览器会话、媒体文件和构建产物均不得提交到版本库。
