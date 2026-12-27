# 明日川测试证据

## 后端

在仓库的 `server/` 目录执行。

- python manage.py check
- python manage.py test core
- 52 项通过
- `scripts/test_*.py` 7 项通过，包含局域网地址校验和运行中构建快照隔离
- scripts/validate_postgres.py --production 在隔离 PostgreSQL 17.12 上通过迁移、52 项后端测试、两遍导入、生产配置及 Django Secure Cookie 和私密 API 检查

## 前端

在仓库的 `web/` 目录执行。

- npm run typecheck
- npm run build
- scripts/acceptance.py 建立隔离内存数据库和临时站长账号
- Playwright 25 项通过，覆盖 375、768、1024、1440 宽度、无障碍、开场、声音、角色小纸条、旅行邮戳、妙妙屋独立页、站长 CRUD、版本校验的批量管理、明信片审核、追番进度和模拟 Bangumi 比较
- 妙妙屋的 4 项专项测试覆盖首页至入口、键盘进入五页、刷新、返回、前进、工具各自保留输入、错误提示、长选项、剪贴板受限、触控横屏、游戏重试与综合动态隔离。在仓库根目录使用最新构建运行 `.\.venv\Scripts\python.exe scripts\acceptance.py --grep myo`。
- 执行 `.\.venv\Scripts\python.exe scripts\river.py capture` 后查看 `.local/review/index.html#myo`，对照 1440 与 390 像素的访客视角截图。

## 保护

- scripts/verify_legacy.py
- 旧仓库基线 142/142 项 SHA-256 匹配
- 旧站工作树的已有修改和未跟踪文件没有被清理或覆盖
- 本地备份脚本已创建并在临时目录恢复校验 ZIP，包含 9 条内容、18 条追番、1 个附件和 12 个媒体文件，13 个文件均有 SHA-256
- 备份损坏、缺图引用、缺失角色抠图和重复恢复场景的 4 项离线测试通过

## 已知限制

- Ruff 仍会报告部分旧式和测试专用代码风格问题，未把格式化作为本轮范围。
- Bangumi 公开请求曾连接超时。已通过模拟验证联网读取、比较、授权写回和逐集进度流程，未执行真实账号写回。单条 JSON 本地比较可直接使用。
- 萌娘百科准确词条查询可用，搜索接口受服务端限制。图片许可仍需站长确认。
- 最后总检查使用项目内 Python 3.13 和 Node 24.24.0。系统 Python 3.10、Node 16 会因缺少 DRF 或 Nuxt 的 node:util.styleText 而失败，未作为新站验证环境。
- 站长工作台列表搜索使用 POST `/api/owner/<resource>/search/`，查询词位于请求体，不进入地址栏和分页链接。列表接口只返回标题、状态等索引字段，点击记录后再读取详情。
