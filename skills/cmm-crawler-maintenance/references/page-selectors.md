# 目标页结构与选择器参考

> 此文件是当前已探测到的页面结构记录，不是永久不变的真理。页面改版后必须先更新本文件，再更新抓取器和结构感知。

## 登录与会话

- 登录页路径：`https://cy.chanmama.com/login`
- 手机号：`input[placeholder="请输入11位手机号"]`
- 密码：`input[placeholder="请输入密码"]`
- 协议复选框：`input.el-checkbox__original` 的第二个
- 登录按钮：`button`，可见文本 `登录`
- 成功后可能跳转 `/workbench/`，需要再打开目标页。
- 会话保存：Playwright `context.storage_state(path=...)`；文件位于数据目录 `target_session/state.json`。

## 筛选区域

- 主筛选容器：`.search-menu`
- 搜索输入框：`.search-box input[placeholder*="关键词"]`
- 搜索方式：`.search-box .type-item`
- 热门筛选：`.search-box .hot-box .condition-item` / `.check-group-common`
- 品类组：`.search-menu .category-box` 中 `label.origin-tit` 含 `品类筛选`
- 素材形式组：class 含 `category-box`，label 含 `素材形式`
- 抖音号类型组：label 含 `抖音号类型`
- 跑量条件组：label 含 `跑量条件`
- 时间范围：`.date-select .el-radio-button__inner`
- 排序：`.material-sort .item .text`；子排序在 `.sort-popper-search .text-item`
- 更多筛选：`.more-filter-trigger`
- 筛选弹层：`.el-popover.common-search-select1-popover`、`.el-popover.common-search-multiple-select1-popover`、`.multi-select-popover1`
- 弹层选项：`.select-content .list .item` / `.select-content .select-item`
- 弹层确认：弹层内文本 `确定` 的按钮/节点

## 已确认筛选值

- 搜索方式：按综合搜、按达人搜、按标题搜、按直播搜、按口播文案搜
- 热门：新发素材、潜力素材、团队追踪账号、品牌自营号；受众画像为待适配
- 品类：全部、综合、服饰内衣、鞋靴箱包、食品饮料、美妆护肤、运动户外、日用百货、家居家纺、母婴用品、医药保健、3C数码、厨卫家电、家具建材、珠宝饰品、玩具乐器、图书教育、礼品文创、生鲜蔬果、鲜花绿植、宠物用品、汽配摩托、钟表配饰、本地生活、二手商品、奢侈品、原料包装、其他
- 素材形式：全部、商品展示、单人出镜、多人演绎、AI创作
- 账号类型：品牌自营号、商家自营号、达人号
- 时间：近1小时、近6小时、今天、昨天、近7天、近30天、近90天
- 排序：投放时间、投放天数、跑量分、预估播放量、完播率、点赞数、其他
- 弹层筛选：5秒完播率、完播率、跑量分、跑量趋势、点赞数、脚本内容、设备、素材比例、素材时长、直播平均场观、直播客单价
- 待适配：受众画像、广告属性、素材属性、发现城市二级联动、直播筛选

## 结果卡片

- 卡片容器：`.card-item`
- 封面：`.cover-video .img-lazy` 的 `data-src` 或背景图；回退 `.mask` 背景图
- 标题：`.card-item-material .title` / `.title`
- 账号：`.author-box a.name`
- 作者链接：`.author-box a[href]`
- 头像：`.author-box .img-box` / `.img-lazy`
- 粉丝数：`.author-box .ml16`
- 跑量分：`.score-value`
- 投放天数与周期：`.mt16 .avenir-roman` 的可见文本
- 互动数据：`.mt8 .interaction-box .avenir-roman` 的可见文本
- 总数：`.el-pagination__total` 的“共 N 条”
- 页面一次可能渲染 48 张卡片；本项目只取当前排序最前面的 N 张（默认 10）。

## 点击卡片后的媒体捕获

1. 点击 `.card-item` 内的 `.cover-video`。
2. 捕获播放器请求：`open.douyin.com/player/video?vid=<aweme_id>`，或详情/检查请求中的 `aweme_id`。
3. 捕获媒体请求：URL 含 `mime_type=video_mp4`、`.mp4` 或 `douyinvod.com`，资源类型为 media/xhr/fetch。
4. 保存请求的 `all_headers()` 供浏览器上下文重放；不要把请求头整体写入日志。
5. 媒体响应成功可为 200 或 206；检查 `content-type`、`content-range`；若文件分段，按 `Content-Range` 继续拉取。
6. MP4 需校验大小大于最小阈值，并检查文件头偏移 4 处包含 `ftyp`。
