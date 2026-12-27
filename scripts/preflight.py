"""Verify the same-host production configuration without writing database records."""
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]


def required(name):
    value = os.getenv(name, "").strip()
    if not value:
        raise SystemExit(f"缺少生产环境变量 {name}")
    return value


def parse_url(value, name):
    try:
        url = urlsplit(value)
        _ = url.port
        return url
    except ValueError:
        raise SystemExit(f"{name} 格式无效。") from None


def main():
    if os.getenv("DJANGO_DEBUG", "").strip().lower() not in {"0", "false", "no"}:
        raise SystemExit("请明确设置 DJANGO_DEBUG=false 后再检查。")

    secret = required("DJANGO_SECRET_KEY")
    if len(secret) < 50 or len(set(secret)) < 5 or secret.startswith(("replace-", "django-insecure-")):
        raise SystemExit("DJANGO_SECRET_KEY 需要至少 50 个字符的随机值。")

    database = parse_url(required("DATABASE_URL"), "DATABASE_URL")
    if database.scheme not in {"postgres", "postgresql"} or not database.hostname or not database.path.strip("/"):
        raise SystemExit("DATABASE_URL 必须是带数据库名的 PostgreSQL 地址。")

    host = required("NITRO_HOST")
    api = parse_url(required("NUXT_API_BASE"), "NUXT_API_BASE")
    if host not in {"127.0.0.1", "::1"}:
        raise SystemExit("NITRO_HOST 应为回环地址，由 HTTPS 代理提供外部访问。")
    if (api.scheme != "http" or api.hostname not in {"127.0.0.1", "::1"}
            or api.path.rstrip("/") != "/api" or api.query or api.fragment or api.username is not None):
        raise SystemExit("同机运行时，NUXT_API_BASE 应指向回环地址的 /api。")
    if os.getenv("NUXT_TRUST_TLS", "").lower() != "true" or os.getenv("DJANGO_TRUST_PROXY") != "1":
        raise SystemExit("请设置 NUXT_TRUST_TLS=true 和 DJANGO_TRUST_PROXY=1。")

    hosts = set(required("DJANGO_ALLOWED_HOSTS").lower().replace(" ", "").split(",")) - {""}
    api_host = "[::1]" if api.hostname == "::1" else api.hostname
    if api_host not in hosts or any(h.startswith(".") or h == "*" for h in hosts):
        raise SystemExit("DJANGO_ALLOWED_HOSTS 应列出具体的域名和后端回环地址。")
    for item in required("DJANGO_CSRF_TRUSTED_ORIGINS").split(","):
        origin = parse_url(item.strip(), "DJANGO_CSRF_TRUSTED_ORIGINS")
        if (origin.scheme != "https" or origin.hostname not in hosts or origin.hostname in {"127.0.0.1", "localhost", "::1"}
                or origin.path or origin.query or origin.fragment or origin.username is not None):
            raise SystemExit("DJANGO_CSRF_TRUSTED_ORIGINS 应只填写已允许的站点 HTTPS 来源。")

    media = Path(required("MINGRI_MEDIA_ROOT"))
    if not media.is_absolute() or not media.is_dir() or not os.access(media, os.W_OK):
        raise SystemExit("MINGRI_MEDIA_ROOT 应指向已经创建的可写媒体绝对路径。")
    if not (ROOT / "web/.output/server/index.mjs").is_file():
        raise SystemExit("缺少 Nuxt 生产构建。")

    env = dict(os.environ, PYTHONUTF8="1", DJANGO_SETTINGS_MODULE="config.settings")
    for args in (("check", "--deploy", "--fail-level", "WARNING"),
                 ("migrate", "--check"), ("makemigrations", "--check", "--dry-run")):
        subprocess.run([sys.executable, "manage.py", *args], cwd=ROOT / "server", env=env, check=True)
    print("生产配置、数据库迁移和构建文件检查通过。")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        main()
    except subprocess.CalledProcessError as exc:
        raise SystemExit(exc.returncode) from None
