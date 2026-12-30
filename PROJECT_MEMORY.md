# 明日川项目记忆

## 2026-12-30 老婆/老公小游戏发布准备

- 用户确认游戏正式名称为“测测谁是你的老婆/老公”，供群友直接游玩。
- 候选池限制为最多 20 名高活跃代表。当前包含导出中的高活跃 QQ 昵称，并加入用户指定的“赤石小王”站长自定义卡。该昵称未出现在导出记录中，分数使用中性 50，不伪造聊天统计。
- `/myo/partner` 提供简单 10 题和全面 20 题，题目围绕吃饭、熬夜、游戏、番剧、梗图和群聊照顾等日常场景。结果显示第一名、两位接近人选和六项指标雷达图。
- 公开卡片展示 QQ 昵称，不展示 QQ 号、聊天原句、个人消息数或活跃天数。

最后更新于 2026-12-30（北京时间）

## 2026-12-30 群友卡片雷达补全

- `/myo/partner` 的 20 张公开群友卡片现在各自展示六项指标雷达图、指标文字摘要和个性化点评。
- 结果页继续保留放大雷达图、第一名及两位接近人选。
- 新增前端验收断言，确保 20 张卡片、20 张卡片雷达、20 组摘要同时存在。
- 已发布到 GitHub 提交 `2025fdc`，服务器当前 release 为 `/srv/mingri-chuan/releases/2025fdc`。由于服务器 Nuxt 构建出现长时间客户端打包阻塞，本次使用本地已通过生产构建的 `.output` 上传，服务器完成 Django 迁移、preflight、原子切换和公网验收。

## 项目身份

- 名称：明日川 · Asitakawa
- 副标题：沿着晚霞，那是汇入我们的川流不息
- 类型：长期维护的二次元个人综合 Web 应用
- 现有站点：www.asitakawa.top 必须保持不变
- 新站子域名：myworld.asitakawa.top

## 当前阶段

明日川的本地版本和生产配置检查已完成。新工程位于 `mingri-chuan/`，已部署到 myworld.asitakawa.top，公开素材授权仍待核验。

已完成旧站只读审计、安全副本导入和新站基础工程。旧仓库原有修改仍保持不变。新站 Django API、Nuxt 页面、蓝色温馨首页、开场动画、核心模块页面和本地媒体访问已通过本轮检查。

## 本轮开发状态

- 前端：Nuxt 4.7.1、Vue 3、TypeScript。首页总览后进入 8 个模块，新增综合动态、明信片墙、友链与导航、站长入口和安全阅读页。手机与 PC 使用同一套页面。
- 视觉：首页使用暖色黄昏河景和旧站蓝色，原创形象已接入站点图标、开场和角色馆。生活手记、追番、个人博客、角色馆和妙妙屋各有布局与配图。图像选用记录见 [开发日志](docs/DEVELOPMENT_LOG.md)。
- 后端：Django 5.2.20、DRF 3.17.2。公开查询、草稿/私密/定时过滤、站长会话、内容/追番/角色/足迹/友链/明信片管理路由已建立。私密媒体经过权限路由，不直接暴露存储路径。站长工作台支持这些模块的编辑表单和附件上传。
- 内容：正式本地库为 `mingri-chuan/.local/mingri.sqlite3`。重复导入不新增记录。旧站《2026年7月追番表》保持公开，其余测试内容按草稿保留。
- 后端 52 项测试、脚本边界 7 项测试、前端类型检查及生产构建、25 项隔离 Edge 测试通过。站长工作台支持 POST 搜索、筛选、分页和带版本校验的批量管理。PostgreSQL 17.12 独立实例通过迁移、两次重复导入及生产配置验证。旧文件 142/142 匹配。
- 追番管理支持单条 JSON 本地对比，预览后每项需选择。站长资料预览支持 Bangumi 编号精确查询和作品名候选搜索，联网比较和逐集进度同步入口已接入，写回默认关闭。文章支持未保存 Markdown 预览和版本冲突保护。追番页支持季度统计、分组数量、进度撤销和旧标签页冲突保护。未向 Bangumi 写入，官方接口在服务器侧不可达，使用本地 bangumi-data 快照和封面回退。萌娘百科可按准确词条名预览，角色馆搜索覆盖公开资料。足迹地图已支持四级网址导航、旅行文章关联、分页、邮戳和隐藏分支权限。公开友链支持跨页搜索，私人导航使用 POST 查询。角色卡增加问候后的小纸条互动。正式站长账户已创建为 `admin`，密码不记录在项目文件或日志中。公开素材授权仍待核验，独立子域名已确定为 myworld.asitakawa.top，服务器部署已完成。
- 最近备份 `.local/backups/mingri-20261227T101821979309Z.zip` 已通过临时恢复检查，保留站长账号，含 9 条内容、18 条追番、1 个附件和 12 个媒体文件。
- 18:05 本机与 WLAN 预览更新至最新构建。电脑入口为 `http://127.0.0.1:3210/`，WLAN 地址为 `http://192.168.5.12:3210/`。两处均从本机验证返回 200。
- 07:18 已按截止要求停止 Django、Nuxt 和 PostgreSQL 临时实例。3210、8000 及测试端口均无监听。
- 12:08–12:26 继续开发时改进 `scripts/river.py lan`，Nuxt 分别监听回环和当前私有 WLAN 地址，Django 仍只监听回环。站长工作台列表支持 POST 搜索、分页、状态筛选，并在切换筛选时保留未保存正文和待上传图片。手机访问二维码与诊断说明已补充。全量检查后旧仓库保护基线仍为 142/142。
- 12:26–13:02 继续开发追番页，加入晚霞小电视插图、季度/分组统计、进度撤销和并发冲突保护。按用户指定创建唯一站长账号 `admin`，密码不写入项目记忆。重启局域网服务后本机与 WLAN 地址均返回 200。
- 13:04–13:07 补充运行器边界测试，确认局域网只接受本机私有 IPv4、拒绝错误绑定，并在构建时使用独立前端快照。账号登录与退出、访客权限和最终局域网地址再次验证。

## 已确认方向

### 产品与视觉

- 网站先有总览介绍，再提供功能总入口。
- 整体温馨、可爱、青春、治愈，沿用旧博客蓝色主题。
- 户外黄昏氛围可以保留，车站、铁轨、列车等意象已移除。
- 不用或少用 Emoji 作为网站标识。
- 模块允许使用不同画风，但操作习惯和整体气质要统一。
- Logo 使用用户提供并确认的二次元原创形象。Q版头像用于站点图标，全身透明图用于站点形象和角色馆。
- 首页开场动画每次打开播放，可由键盘、鼠标或触屏跳过。初始静音，用户首次交互后启用声音。
- 音乐系统使用环境音与可切换播放器，具体曲目由站长提供或后续推荐。

### 功能

- 博客与生活手记独立存在，同时汇入综合动态。
- 追番模块包含季度追番表和个人番剧库。
- 追番资料计划自动获取，Bangumi 双向同步，冲突由站长选择保留版本。可行性和授权仍待验证。
- 足迹地图是多级手绘旅行档案。
- 角色收藏馆支持互动。萌娘百科作为优先资料来源，角色资料导入后由站长编辑。
- 工具箱与游乐场合并为妙妙屋。入口按工具和游戏分组，每个功能都有独立页面和返回链接，内容不进入综合动态。详见 R-031、D-016。
- 已否决的独立模块包括游戏档案、插画收藏、音乐收藏、日历和时光胶囊。全站不采用深色科幻、车站、铁轨、列车和求职简历导向。曾出现的图片分配示例表由助手提出，未获用户确认，独立的游戏空间和隐藏彩蛋不属于本次改版。
- 留言板采用明信片留言墙，站长审核，回复公开显示在明信片背面。
- 友情链接与私人导航合并为一个换乘类模块，私人导航默认私密。
- 设有独立私密空间。普通内容默认公开，内容可切换为私密、草稿或定时发布。
- 只有站长账号可以登录和管理，不开放访客注册。
- PC 与手机都是同一套 Web 应用，功能和权限保持一致，布局响应式调整。

### 技术

- 前端方向：Nuxt、Vue 3、TypeScript
- 后端方向：Django、Django REST Framework
- 数据库方向：PostgreSQL
- Redis、Celery、GSAP、PixiJS 按实际需求引入
- 后端采用模块化单体，不采用微服务
- 具体版本、部署目录和子域名仍待核实

## 旧仓库基线

- 路径：D:\Pycharm_project\self_blog
- 分支：master
- HEAD：66152dd，提交信息为“重构前端页面，优化图片压缩”
- 旧项目仍是 Django 6.0.4、SQLite、Bootstrap 5.3.8
- 旧项目的主要内容模型集中在 resume/models.py
- 简历、首页、博客、评论等内容与 resume 模块耦合
- db.sqlite3 位于仓库根目录并被 .gitignore 忽略
- media/ 也被 .gitignore 忽略，需单独清点和备份

## 已发现的未提交现场

以下内容必须保留，不能清理或覆盖。

### 已跟踪修改

- self_blog/settings.py
- self_blog/urls.py
- self_blog/views.py
- templates/base.html
- templates/home.html
- templates/resume/sidebar.html

### 未跟踪内容

- issues.json
- quiz/
- resume/migrations/0018_homebadge_alter_aboutpageinfo_id_and_more.py
- static/css/ark-ui.css
- static/css/home-max.css
- temp_test.py
- templates/mystery/
- templates/mystery_box.html
- templates/quiz/
- templates/ui_preview.html

这些文件的来源和用途需要在后续审计中确认，不得默认纳入明日川新方案。

## 已发现的旧资源

- static/images/back_1.jpg
- static/images/back_2.png
- static/images/Oguri_heardpic.jpg
- static/images/CUIT_tag
- static/images/Doctor_dance.gif
- media/ 下存在头像、博客封面、教育图片、展览图片和妙妙屋/quiz 相关素材

图片授权、来源和可公开使用范围尚未确认。

## 旧站主题色证据

旧站主要蓝色变量位于 static/css/style.css。

- b1：#a1c4fd
- b2：#c2e9fb
- b3：#dbeafe
- b4：#f0f4ff
- b-dark：#2563eb
- b-deep：#1e40af
- ink：#0f172a
- ink-soft：#475569
- ink-muted：#94a3b8
- surface：#ffffff
- bg：#f1f5f9

这些颜色是新站设计系统的参考证据，不代表新站必须逐值复刻。

## 旧站风险记录

- self_blog/settings.py 中存在硬编码 SECRET_KEY。
- DEBUG 默认从环境变量读取，缺少环境变量时为 True。
- 旧项目当前使用 SQLite 和本地 media/。
- requirements.txt 没有显式列出 django-ckeditor、django-nested-admin 等已被项目使用或环境中可见的依赖，需要在工程初始化前核实。
- manage.py check 可以通过，但 django-ckeditor 报 CKEditor 4.22.1 已停止维护且存在未修复安全问题的警告。新站需要重新选择编辑器。

## 旧数据库只读基线

当前 SQLite 只读统计已记录，迁移后用于数量核对。

- auth_user 1
- resume_profile 1
- homepageprofile 1
- blogpost 3
- blogcategory 4
- comment 2
- exhibitiondiary 6
- education 1
- internship 2
- project 5
- skill 9
- hobby 4
- tag 5
- aboutsection 2
- homebadge 2
- sociallink 3
- quiz_quiz 1
- question 19
- option 76
- result 6
- optionweight 98
- mysterymodule 2
- django_admin_log 186

这些数量不代表已批准的迁移内容。简历、求职和旧实验模块需要单独审查。

## 证据路径

- 旧项目说明：README.md
- 旧开发说明：DEVELOPER_GUIDE.md
- 技术依赖：requirements.txt、package.json
- 路由：self_blog/urls.py、self_blog/views.py、resume/urls.py
- 模型：resume/models.py
- 样式：static/css/、templates/
- 数据库：db.sqlite3
- 媒体资源：media/

## 待决事项

- 目标服务器连接方式与 HTTPS 证书
- Bangumi 真实用户授权与目标主机读写验证
- 萌娘百科批量搜索能力和图片许可
- 音乐曲目与版权
- 原创形象设计
- 第一版是否迁移旧博客和旧追番数据的全部内容

## 2026-12-27 妙妙屋独立页面更新

- 用户确认妙妙屋采用“点进入”的总入口形式，每个功能对应自己的独立页面。
- `/myo` 现在只负责分组展示五个入口，工具为 `/myo/text`、`/myo/json`、`/myo/draw`，游戏为 `/myo/pairs`、`/myo/lights`。
- 新增 `MyoPage`、`MyoTool` 和 `useMyoTool`，三款工具共享双栏编辑/结果布局。输入和结果只保存在当前 Nuxt 标签页状态，刷新后清空，不上传 API。
- 河边小屋插画位于 `web/public/art/myo-house.svg`。每个功能页都有“返回妙妙屋”入口。新增功能时在 `web/app/pages/myo/` 添加页面，在 `web/app/utils/myo.ts` 登记标题、图标、色调和说明，在 `myo/index.vue` 的对应分组添加入口。
- 专项与全站 Playwright 回归通过。全站 21 项 Edge 测试通过，覆盖 375、768、1024、1440 宽度、无障碍、触控、横屏、浏览器返回和剪贴板不可用场景。生产构建和 Nuxt 类型检查通过，旧文件保护 142/142。
- 13:34 已使用 `scripts/river.py lan --host 192.168.5.12` 重启局域网预览。本机通过 `http://127.0.0.1:3210/myo` 和 `http://192.168.5.12:3210/myo` 验证了入口和五个功能。跨设备 Wi-Fi 互访仍需实机确认。

## 已完成的规划项

- V0.3 首页总览、总入口、蓝色温馨视觉和短开场已完成。
- V0.4 本地工程、权限、媒体、状态模型和 PostgreSQL 验证已完成。
- V0.5 博客、手记、综合动态、明信片、站长工作台和隐私空间已完成。
- V0.6 追番季度表、番剧库、只读资料预览和本地冲突比较已完成。Bangumi 授权和远端写回仍待真实凭证与接口稳定性验证。
- V0.7 首页动画、声音播放器、响应式和无障碍检查已完成。
- V1.1 角色馆、萌娘百科导入预览、明信片审核、友链与私人导航已完成。
- V1.2 足迹地图、旅行档案、纪念邮戳、妙妙屋独立功能页和角色互动已完成。

## 下一步

1. 获得目标部署主机访问方式后，按 `docs/DEPLOYMENT.md` 做正式 HTTPS 验收。
2. 取得 Bangumi 授权后，在目标主机实际验证联网双向同步。
3. 核验公开素材授权，按实际授权状态完善素材说明。
4. 在用户 Wi-Fi 环境验证手机实际访问。

## 2026-12-27 下午继续开发

- 工作台增加带版本校验的批量管理，覆盖文章、追番、角色、足迹、友链和明信片。
- 首页增加轻量水面反光，声音播放器在首次站内交互后才启动河岸晚风，暂停状态会被记住。
- 角色馆增加站长可编辑的小纸条，问候后可以打开并进入明信片墙。
- Bangumi 增加服务器凭证下的联网比较和逐集进度同步。写回需要环境开关、逐项选择、二次确认和重新读取核对。
- 增加生产配置模板、部署文档和 `scripts/preflight.py`。独立 PostgreSQL 验收加入生产代理、TLS、Secure Cookie 和私密接口检查。
- 52 项 Django 测试、25 项隔离 Edge 测试、7 项脚本测试、Nuxt 类型检查、生产构建和旧仓库 142/142 保护校验通过。

### 仍待用户或外部条件

- 原创二次元形象已接入站点，后续仍可继续细化设定和动作。
- Bangumi 真实服务器连接、账号授权和写回仍未在目标环境验证，当前只完成模拟与可控流程测试。
- 新站证书、代理软件和公开素材授权仍待处理，子域名已确定为 myworld.asitakawa.top。
- 真实手机跨设备访问需要在用户 Wi-Fi 环境实测。



## 2026-12-27 GitHub 提交准备

- 新站独立仓库目标为 https://github.com/Asitakawa/mingri-chuan.git。本地工程在本目录初始化为 main 分支后提交。
- 角色图库支持多张逐张上传、压缩 WebP、萌娘百科图片预览加入、HTTPS 网络图片地址、可选受支持来源副本、透明抠图、封面/首页看板选择和删除。图库媒体 URL 保留末尾斜杠，公开媒体仍由权限路由提供。
- 本次提交前验证包括 Django 52 项测试、7 项脚本测试、Nuxt 类型检查及生产构建。Node 24.24.0 和项目 Python 3.13 是验证环境。
- myworld.asitakawa.top 的服务器部署已完成，SSH 部署密钥没有写入项目。

## 2026-12-27 服务器部署

- 已使用交接包中的部署密钥登录 `root@175.178.242.37`，密钥文件没有写入仓库。
- `myworld.asitakawa.top` 已上线。OpenCloudOS 9.6 上运行独立 PostgreSQL、Django Gunicorn 和 Nuxt Node 服务。Nginx 只新增明日川子域名配置，`www.asitakawa.top` 仍返回 200。
- 已导入 9 条内容、18 条追番、1 个附件、原有站长账号和媒体文件。访客私密权限、站长状态面板、公开正文图片和 1440/390 像素浏览器验收通过。
- 已安装 U²-Net P 模型并通过服务器推理检查。每日数据库与媒体备份已启用，初始备份已验证。
- 服务器官方 Bangumi API 连接失败，已加入 bangumi-data CDN 回退和 MyAnimeList 封面匹配。萌娘百科服务器查询正常。Bangumi 真实账号授权和写回仍关闭。

## 本轮验收

- `scripts/river.py check` 通过 7 项脚本测试、51 项 Django 测试、Nuxt 类型检查与生产构建，以及 25 项隔离浏览器测试。旧站保护清单 142/142 匹配。
- `scripts/validate_postgres.py --production` 通过 PostgreSQL 17.12 迁移、51 项测试、生产安全检查和两遍只读导入。测试实例已停止。
- 实测 CLANNAD 匹配 Bangumi 51，并取得匹配作品的 MyAnimeList 封面地址。萌娘百科「小栗帽」返回 22 项候选图片。Bangumi 真实账号写回和部署目标网络待验收。
- 站长工作台可查看磁盘、媒体与数据库摘要。备份校验包含角色图片及透明图，并可验证旧格式的备份。
- GitHub 版首页采用占位图和暖色渐变，授权待确认的预览插画保存在本地。复杂背景抠图使用可选模型，正式域名为 `myworld.asitakawa.top`，服务器已上线。


## 2026-12-28 首页看板娘定位修复

- 用户反馈首页看板娘位置与河景构图不匹配。现已改为以透明图可见内容的比例和右侧河岸前景波浪作为定位基准，避免整张透明画布居中造成的漂浮感。
- 通过 1440、1024、768、390、320 像素检查。看板图没有越出视口，没有遮挡左侧介绍，底部与河岸前景保持一致。
- 本次修改文件为 `web/app/assets/css/home.css`。Nuxt 类型检查、生产构建和隔离 Edge 的响应式、开场、角色互动检查通过。

## 2026-12-28 自动抠图优化

- 纯色底优先使用原分辨率边缘连通分析，保留内部浅色服装和贴边的腿。复杂底沿用 U²-Net P，按原比例进入模型并沿图像边缘细化遮罩。继续支持上传透明 PNG 或 WebP。
- 角色图库可生成或重做抠图，先查看对照预览再选择保存。当其他会话已修改透明图时，旧预览返回 409。
- 小栗帽白底样张相对手工去底参考的下缘保留率由 48.9% 提升到 99.6%。复杂背景仍可能把部分景物当成人物。对照图见 `.local/guide-review/algorithm-comparison.jpg`。


## 2026-12-28 自动抠图优化上线

- 自动抠图优化提交为 `ae45596`，生产当前 release 为 `/srv/mingri-chuan/releases/ae45596`。
- 纯色背景边缘保留、复杂背景模型细化和预览确认流程已在线。生产服务与旧站域名验收通过，旧 release 保留回退。


## 2026-12-29 原创形象接入

- 用户提供了两套 Q 版头像和两套全身角色草图。采用第二套银白发、蓝色蝴蝶结的版本作为明日川原创站点形象。
- 192/512 图标用于站点页头、页脚、错误页、浏览器图标和 Apple Touch Icon。透明全身图用于开场动画、角色馆内置“明日川”角色和无看板角色时的首页默认形象。河畔场景图用于首页备用和角色馆视觉头图，黄昏图作为角色馆备用素材。
- 现有小栗帽看板角色保留，原创形象不覆盖角色馆中已选择的外部角色。
- 新素材经过 WebP 压缩后放在 `web/public/art/mascot/`，PNG 图标保留 192 与 512 两个尺寸。

## 2026-12-29 原创形象部署验收

- 新站提交 `f16e08d` 已推送到 GitHub `main`，包含原创形象代码、7 个站点素材、网站图标配置和需求记录。
- 服务器当前 release 为 `/srv/mingri-chuan/releases/f16e08d`，由原 `ae45596` 复制后仅替换 Nuxt `.output`。`ae45596` 仍保留作回退。
- 生产服务 `mingri-postgres`、`mingri-api`、`mingri-web`、`mingri-backup.timer` 均为 active。Nginx 配置检查通过。
- `myworld.asitakawa.top` 首页、站长入口、原创 PNG/WebP 素材和角色馆返回 200，首页 HTML 已包含新 favicon 与开场头像。`www.asitakawa.top` 仍返回 200，未修改其配置。
- 服务器 staging 临时包已删除，本机临时部署密钥和构建压缩包在本轮结束时清理。


## 2026-12-29 QQ 群聊小游戏解析器

- 用户确认制作“哪个群友是你老婆/老公”小游戏，并要求先写程序解析聊天数据。
- 新增 `scripts/parse_qq_chat.py` 和 `docs/QQ_CHAT_IMPORT.md`。工具只在本机运行，不登录 QQ、不调用外部服务、不尝试解密 QQ 数据库。
- QQ `.bak` 支持 ZIP 结构报告、CRC 校验和可选隔离提取。用户提供的 `1584989397的1个聊天记录.bak` 已只读验证为 1.7 GiB、27 个条目、4 个 QQ 专用数据库和 23 个附件，消息数为 0，因为数据库格式不可由标准 SQLite 直接读取。
- QQ 恢复后导出的 TXT、HTML、CSV、JSON、JSONL 支持生成 `messages.jsonl` 和 `summary.json`。默认脱敏手机号、QQ 号和 URL，可按昵称匿名化。代表性分数目前只使用消息数和活跃天数，人物蒸馏、题库和妙妙屋页面尚未接入。

## 2026-12-29 第三方 QQNT 导出器审查

- 只读审查 GitHub `Yosooiiii/qq-chat-exporter` 的 tag `v1.0.0`，当前提交为 `9880e29e99d73ed50d63e9c379dd26a69b0096d2`。仓库只有两次提交，没有测试套件或发布包校验清单。
- 工具面向 Windows QQNT 的 `Tencent Files/<QQ号>/nt_qq/nt_db`，需要 QQ 运行并读取 `QQ.exe` 进程内存中的数据库密钥，再解密到工具目录 `cache/`。它不直接解析用户的 QQ `.bak` 容器。
- 运行时源码静态检查未发现外发网络请求、`WriteProcessMemory`、远程线程、命令执行、动态 `eval/exec` 或修改原始 QQ 数据库的代码。网页服务只绑定 `127.0.0.1`，但没有鉴权和 Origin 检查，其他本机程序或恶意网页可能发起本地请求。
- 风险记录：明文数据库缓存会长期留在磁盘，`cryptography>=3.4` 未锁定版本，绿色包构建从多个镜像下载 Python 且不校验签名或哈希。结论为“功能可行、可控试用，暂不视为高安全工具”，不接入服务器。

## 2026-12-30 线上发布老婆/老公小游戏（北京时间）

- 发布提交：`0c67139`，已推送至 GitHub `main`。
- 服务器 release：`/srv/mingri-chuan/releases/0c67139`，`/srv/mingri-chuan/current` 已原子切换，旧版 `f16e08d` 保留回退。
- 发布步骤：服务器 Nuxt `npm ci`、`npm run build`、Django `migrate --noinput` 和 `scripts/preflight.py` 均通过。
- 服务状态：`mingri-postgres.service`、`mingri-api.service`、`mingri-web.service`、`mingri-backup.timer` 均为 active，`nginx -t` 通过。
- 公网验收：`https://myworld.asitakawa.top/`、`/myo`、`/myo/partner`、`/data/qq-partner-game.json` 和 favicon 均返回 200。页面标题、指定群友昵称与 20 张卡片数据可读取。
- 旧站验收：`https://www.asitakawa.top/` 返回 200，未修改现有旧站配置。
- 遗留：服务器 release 保留了构建依赖目录，后续可在确认稳定后清理；聊天数据仍只发布昵称和粗粒度娱乐标签。


## 2026-12-30 群友画像差异化重做（北京时间）

- 用户反馈旧版超过九成结果集中到“本牌佬，只取冥神，不取对象”，定位为正向指标累加和通用点评造成的偏置。
- 重新审视指定群导出的 167,976 条消息，增加群聊风格签名和卡片级点评。示例包括林子鹓的“极度抽象”、妹妹拼好饭的“瑟图搬运”、本牌佬的“冥神优先”、MVP 的“强度复盘”和自律ing 的“长文整活”。
- 评分改为每题先匹配候选卡主风格，再参考指标距离。六项雷达图继续保留，结果页新增个性化标题和点评。
- 随机模拟 1,000 组答案，简单测试最高单卡约 21%，全面测试最高单卡约 22%，不再出现单卡 90% 以上的集中结果。该模拟用于回归验证，不写入网站数据。
- 全站检查通过 22 项脚本、54 项 Django、27 项隔离 Edge、Nuxt 类型检查和生产构建。旧仓库保护清单 142/142。

## 2026-12-30 差异化版本线上发布（北京时间）

- GitHub 代码提交：`04662ac`，已推送到 `main`。
- 服务器 release：`/srv/mingri-chuan/releases/04662ac`，`/srv/mingri-chuan/current` 已从 `0c67139` 原子切换，旧版本保留回退。
- 服务器完成 Node 24 `npm ci`、Nuxt 生产构建、生产 PostgreSQL 迁移检查、Django deploy check 和 preflight。
- 线上 `/myo/partner` 返回 200，页面能读到“极度抽象”“瑟图搬运”“冥神优先”等个性化点评，JSON 为 version 2、20 张公开昵称卡片。
- `mingri-postgres.service`、`mingri-api.service`、`mingri-web.service`、`mingri-backup.timer` 均 active，`nginx -t` 通过。
- `www.asitakawa.top` 返回 200，旧站配置未改动。服务器 staging 临时包已清理。
- 本轮浏览器自动化在本机已通过，服务器端额外使用 curl 和 JSON 解析完成公网验收。服务器 release 保留构建依赖目录，便于回退和紧急重建。
