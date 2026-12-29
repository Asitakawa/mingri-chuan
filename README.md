# 明日川 · Asitakawa

个人综合 Web 应用，包含博客、生活手记、追番档案、足迹地图、角色馆、妙妙屋、明信片墙和友链。本仓库即为新站工程。

## 本地运行

本地使用 Python 3.13 和 Node 24.15 或更新的 24.x 版本。正式域名为 `myworld.asitakawa.top`。

在 Windows 上，从仓库根目录安装依赖。

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r server/requirements.lock
npm --prefix web ci
```

首次运行会迁移本地数据库并构建前端。

    .\.venv\Scripts\python.exe scripts\river.py preview

电脑打开 [本机预览](http://127.0.0.1:3210/)。同一局域网内使用下面的命令，手机打开终端打印的地址。

    .\.venv\Scripts\python.exe scripts\river.py build
    .\.venv\Scripts\python.exe scripts\river.py lan

如需明确选择 Wi-Fi 网卡，可给 lan 加上 --host 并填入电脑的 WLAN IPv4。停服用 Ctrl+C。Django 监听回环地址，Nuxt 监听回环和选定的局域网地址。手机访问失败时，核对设备是否处于同一网段，以及网络是否启用了客户端隔离。

首次设置站长时运行下面的命令。

    .\.venv\Scripts\python.exe scripts\river.py owner

之后可以使用 Django 的 changepassword 更换密码，终端会安全读取密码。

## 验证

    .\.venv\Scripts\python.exe scripts\river.py check
    .\.venv\Scripts\python.exe scripts\river.py postgres
    .\.venv\Scripts\python.exe scripts\backup_local.py

Edge 验收使用隔离数据库和临时站长账号。备份保存在 .local/backups/，包含本地 SQLite、媒体和校验清单。备份生成后会执行临时恢复检查，也可以对已有 ZIP 使用 backup_local.py --verify。

部署前检查和环境变量模板见 [生产准备](docs/DEPLOYMENT.md)。外部接口状态见 [Bangumi 同步设计](docs/SYNC_DESIGN.md) 和 [角色资料导入](docs/CHARACTER_IMPORT.md)。

QQ 群聊小游戏的数据准备见 [QQ 聊天记录导入](docs/QQ_CHAT_IMPORT.md)。解析器只在本机运行，不登录 QQ，也不尝试解密 QQ 的 `.bak` 数据库。QQ 恢复后导出的 TXT、HTML、CSV、JSON 和 JSONL 可以生成标准化 `messages.jsonl` 与 `summary.json`。
