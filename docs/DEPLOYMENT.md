# 生产准备

明日川的生产配置需要独立的 PostgreSQL 数据库、Nuxt Node 服务和 Django API。`www.asitakawa.top` 不属于这个工程的部署目标，正式子域名使用 myworld.asitakawa.top。

## 环境变量

配置项见 [后端环境模板](../server/.env.example) 和 [前端环境模板](../web/.env.example)。用服务管理器分别装载两组环境变量。检查脚本需要同时读取两组配置。

后端必须设置 `DJANGO_DEBUG=false`、长度至少 50 个字符的随机 `DJANGO_SECRET_KEY`、PostgreSQL `DATABASE_URL`、正式域名的 `DJANGO_ALLOWED_HOSTS` 和 HTTPS `DJANGO_CSRF_TRUSTED_ORIGINS`。反向代理终止 TLS 时设置 `DJANGO_TRUST_PROXY=1`。媒体目录需要单独备份，不能放进公开静态目录。Bangumi 凭证填写 `MINGRI_BANGUMI_ACCESS_TOKEN`，`MINGRI_BANGUMI_WRITE_ENABLED` 默认保持 `0`。

前端运行时设置 `NITRO_HOST=127.0.0.1` 和 `NUXT_API_BASE=http://127.0.0.1:8000/api`，由反向代理把 Nuxt 暴露到 HTTPS。设置 `NUXT_TRUST_TLS=true`，让同源桥接传递安全协议标记。

## 发布前检查

在服务器上完成依赖安装、Nuxt 构建和数据库迁移后，从仓库根目录运行 `python scripts/preflight.py`。它检查应用构建、环境变量、安全配置以及 PostgreSQL 的迁移状态。脚本会连接配置的数据库读取迁移状态。

## 同机服务

使用独立服务账号启动两个进程。以下绑定与环境模板对应，进程由发布环境的服务管理器保持运行。

| 进程 | 工作目录 | 启动命令 |
|---|---|---|
| Django WSGI | `server` | `gunicorn --bind 127.0.0.1:8000 --workers 1 --threads 4 config.wsgi:application` |
| Nuxt Nitro | `web` | `node .output/server/index.mjs` |

上例适用于使用 Gunicorn 的 Linux 主机。安装 Gunicorn 后，把两个服务的环境变量分别载入对应进程。HTTPS 反向代理只把独立子域名转发到 Nuxt 的回环端口。Django 的静态管理页和受保护媒体目录无需添加公网映射。Django 的 HSTS 策略限于本站主机，是否扩大到子域名由实际部署决定。

## 数据与服务顺序

1. 为 PostgreSQL 创建专用账号和数据库，另行准备持久化媒体目录。
2. 执行 `python server/manage.py migrate --noinput`。如果从本地带入已有内容，先将本地备份恢复到隔离位置，用 `python -X utf8 server/manage.py dumpdata core --output core.json` 直接导出。用 UTF-8 严格解码并抽查包含已知中文标题的记录，再在空的目标业务库运行 `loaddata core.json`。上传备份对应的媒体，并核对记录数量与生产站中文正文。SQLite 备份用于恢复源环境，PostgreSQL 使用 JSON 转移业务数据。
3. 在 `web/` 运行 `npm ci`、`npm run typecheck` 和 `npm run build`，然后运行部署前检查。
4. 在目标库用 `python server/manage.py create_owner` 创建站长账号。用临时 HTTPS 域名先验收登录、退出、私密媒体、留言审核和站点首页。
5. 上线后将 PostgreSQL 的 `pg_dump` 与媒体目录成对备份，定期恢复至独立数据库检查内容和媒体关联。

## 图片与状态

站长工作台的「网站总览」可以查看磁盘剩余容量、媒体占用及数据库连通性。角色图库默认可以保存网络图片地址，上传和复制的图片放在 `MINGRI_MEDIA_ROOT` 下并压缩为 WebP。页面配图位于 `web/public/art/world/`，上传 Nuxt 构建时一并保留该目录。

如需处理复杂背景，在应用虚拟环境中安装 `onnxruntime==1.23.2`，通过 `MINGRI_FOREGROUND_MODEL` 指向已放到服务器上的 U²-Net P ONNX 文件。权重需要从受信任的发布渠道按其许可单独准备。已有透明图和简单背景可以用基础处理流程。

发布前需要配置目标主机和 HTTPS 证书，并核验上线素材的授权。

## 当前服务器

`myworld.asitakawa.top` 已部署在 OpenCloudOS 9.6。服务目录为 `/srv/mingri-chuan`，Django 监听回环 `127.0.0.1:8000`，Nuxt 监听回环 `127.0.0.1:3210`，PostgreSQL 只监听回环和独立 Unix socket。Nginx 只新增 `myworld.asitakawa.top` 站点配置，现有 `www.asitakawa.top` 配置未改动。

生产服务由 `mingri-postgres.service`、`mingri-api.service`、`mingri-web.service` 管理。每日 03:40 由 `mingri-backup.timer` 备份 PostgreSQL 和媒体目录，服务器保留 14 天备份。证书由服务器现有 Certbot 定时续期机制管理。

Bangumi 数据目录使用服务器本地的 bangumi-data JSON 快照，官方 API 不可达时仍可完成作品名搜索和封面匹配。真实 Bangumi 账号授权仍未配置，写回保持关闭。
