"""Exercise the built site in Edge against an in-memory Django database.

Usage: python scripts/acceptance.py [Playwright filters, e.g. --grep owner].
Never uses real owner credentials or writes to local development tables.
"""
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep
from urllib.request import urlopen
from wsgiref.simple_server import WSGIRequestHandler, make_server

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"


def vacant_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class Quiet(WSGIRequestHandler):
    def log_message(self, fmt, *args):
        pass


def check_ready(process, url):
    deadline = monotonic() + 20
    while monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("Nitro exited during startup")
        try:
            with urlopen(url + "/api/site", timeout=2) as response:
                if response.status == 200:
                    return
        except OSError:
            sleep(.15)
    raise TimeoutError("Local Nuxt did not become ready")


def main():
    sys.path.insert(0, str(ROOT / "server"))
    embedded = ROOT / ".local/node_modules/node-win-x64/bin/node.exe"
    node = str(embedded) if embedded.is_file() else shutil.which("node")
    if not node or not (WEB / ".output/server/index.mjs").is_file():
        raise SystemExit("Build the web application first with Node 24.")
    client_port = vacant_port()
    base = f"http://127.0.0.1:{client_port}"
    os.environ.update(
        DJANGO_SETTINGS_MODULE="config.settings", DJANGO_DEBUG="1", DATABASE_URL="",
        DJANGO_SECRET_KEY=secrets.token_urlsafe(55), DJANGO_CSRF_TRUSTED_ORIGINS=base,
        DJANGO_ALLOWED_HOSTS="127.0.0.1,localhost",
    )
    import django
    from django.conf import settings

    settings.DATABASES = {"default": {
        "ENGINE": "django.db.backends.sqlite3", "NAME": "file:river-e2e?mode=memory&cache=shared",
    }}
    django.setup()
    from django.contrib.auth import get_user_model
    from django.core.management import call_command
    from django.core.wsgi import get_wsgi_application
    from django.db import connection
    from core.models import AnimeEntry, ContentItem

    with TemporaryDirectory(prefix="river-browser-") as media:
        settings.MEDIA_ROOT = Path(media)
        assert connection.settings_dict["NAME"].startswith("file:river-e2e?")
        call_command("migrate", verbosity=0)
        password = secrets.token_urlsafe(28)
        get_user_model().objects.create_superuser(username="river-e2e", password=password)
        ContentItem.objects.create(title="一封测试来信", kind="blog", slug="hello", body="**你好**，明日川")
        ContentItem.objects.create(title="未发布的草稿", kind="journal", visibility="draft", slug="draft")
        AnimeEntry.objects.create(title="蓝色河畔", section="续作", season="2026-07", total_episodes=12)
        AnimeEntry.objects.create(title="晚霞之歌", section="原创", season="2026-07")
        with make_server("127.0.0.1", 0, get_wsgi_application(), handler_class=Quiet) as backend:
            thread = Thread(target=backend.serve_forever, daemon=True)
            thread.start()
            env = os.environ.copy()
            env.update(
                NITRO_PORT=str(client_port), NITRO_HOST="127.0.0.1",
                NUXT_API_BASE=f"http://127.0.0.1:{backend.server_port}/api",
                NUXT_TRUST_TLS="false", NUXT_TELEMETRY_DISABLED="1",
            )
            frontend = subprocess.Popen([node, ".output/server/index.mjs"], cwd=WEB, env=env)
            try:
                check_ready(frontend, base)
                env.update(RIVER_TEST_URL=base, RIVER_TEST_PASSWORD=password)
                run = subprocess.run(
                    [node, "node_modules/@playwright/test/cli.js", "test", *sys.argv[1:]],
                    cwd=WEB, env=env, check=False
                )
                return run.returncode
            finally:
                frontend.terminate()
                try:
                    frontend.wait(timeout=7)
                except subprocess.TimeoutExpired:
                    frontend.kill()
                    frontend.wait()
                backend.shutdown()
                thread.join(timeout=3)
                connection.close()


if __name__ == "__main__":
    raise SystemExit(main())
