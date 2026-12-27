"""Validate PostgreSQL with fresh loopback-only binaries. Keep stopped clusters under ignored .local/."""
import argparse
from pathlib import Path
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import psycopg

PROJECT = Path(__file__).resolve().parents[1]
LOCAL = PROJECT / ".local"
BIN = Path(os.environ.get("POSTGRES_BIN", LOCAL / "node_modules/@embedded-postgres/windows-x64/native/bin"))
EXT = ".exe" if os.name == "nt" else ""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--production", action="store_true", help="also check the production configuration against this cluster")
    args = parser.parse_args()
    init = BIN / ("initdb" + EXT)
    control = BIN / ("pg_ctl" + EXT)
    if not init.is_file() or not control.is_file():
        raise SystemExit("Point POSTGRES_BIN at a directory containing initdb and pg_ctl.")
    LOCAL.mkdir(exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="pg-acceptance-", dir=LOCAL))
    data = root / "instance"
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    password = secrets.token_urlsafe(30)
    user = "river_local_validation"
    url = f"postgresql://{user}:{password}@127.0.0.1:{port}/"
    env = os.environ.copy()
    env.update(DJANGO_SETTINGS_MODULE="config.settings", DJANGO_DEBUG="1", DJANGO_SECRET_KEY=secrets.token_urlsafe(60),
               DATABASE_URL=url+"river_validation", MINGRI_MEDIA_ROOT=str(root/"media"), PYTHONUTF8="1")
    print(f"Isolated cluster {root.name} on 127.0.0.1:{port}",flush=True)
    with tempfile.NamedTemporaryFile(mode="w",encoding="ascii",dir=root,delete_on_close=False) as pwfile:
        pwfile.write(password+"\n")
        pwfile.close()
        subprocess.run([init,"-D",data,"-A","scram-sha-256",f"--pwfile={pwfile.name}",
                        "-U",user,"--no-locale","-E","UTF8"],check=True,stdout=subprocess.DEVNULL)
    try:
        subprocess.run([control,"-D",data,"-l",root/"validation.log","-o",
                        f"-p {port} -h 127.0.0.1","-w","start"],check=True)
        with psycopg.connect(url+"postgres",autocommit=True,connect_timeout=4) as conn:
            print(conn.execute("SELECT version()").fetchone()[0])
            conn.execute("CREATE DATABASE river_validation")
        def manage(*args):
            subprocess.run([sys.executable,"manage.py",*args],cwd=PROJECT/"server",env=env,check=True,timeout=110)
        manage("migrate","--noinput","--verbosity=0")
        manage("check")
        manage("test","core","--noinput")
        if args.production:
            check_production(env, root)
        if (PROJECT.parent/"db.sqlite3").is_file():
            manage("import_legacy","--dry-run")
            manage("import_legacy")
            with psycopg.connect(env["DATABASE_URL"]) as conn:
                before = counts(conn)
            manage("import_legacy")
            with psycopg.connect(env["DATABASE_URL"]) as conn:
                after = counts(conn)
            if not before[0] or before != after:
                raise RuntimeError("Invalid import or inconsistent row counts")
            print("Two-pass import counts (articles, anime, attachments):",after)
        print("PostgreSQL migrations and tests passed.")
    finally:
        if (data/"postmaster.pid").exists():
            subprocess.run([control,"-D",data,"-m","fast","-w","stop"],check=True)
        with socket.socket() as sock:
            sock.settimeout(.5)
            if sock.connect_ex(("127.0.0.1",port)) == 0:
                raise RuntimeError("Test database port is still open.")
        print("PostgreSQL process stopped. Port is closed.")


def counts(conn):
    return conn.execute("""SELECT (SELECT count(*) FROM core_contentitem),
        (SELECT count(*) FROM core_animeentry),(SELECT count(*) FROM core_attachment)""").fetchone()


def check_production(env, root):
    media = root / "production-media"
    media.mkdir()
    verification = dict(
        env, DJANGO_DEBUG="false", DJANGO_ALLOWED_HOSTS="127.0.0.1,mingri.example.test",
        DJANGO_CSRF_TRUSTED_ORIGINS="https://mingri.example.test", DJANGO_TRUST_PROXY="1",
        MINGRI_MEDIA_ROOT=str(media), NITRO_HOST="127.0.0.1",
        NUXT_API_BASE="http://127.0.0.1:8000/api", NUXT_TRUST_TLS="true",
    )
    subprocess.run([sys.executable, PROJECT/"scripts/preflight.py"], env=verification, check=True, timeout=45)
    smoke = '''
from django.test import Client
client = Client()
redirect = client.get("/api/session/", HTTP_HOST="127.0.0.1")
assert redirect.status_code == 301
response = client.get("/api/session/", HTTP_HOST="127.0.0.1", HTTP_X_FORWARDED_PROTO="https")
assert response.status_code == 200 and response.json()["owner"] is False
assert response.cookies["mingri_csrf"]["secure"]
assert "max-age=86400" in response["Strict-Transport-Security"]
assert client.get("/api/owner/content/", HTTP_HOST="127.0.0.1",
                  HTTP_X_FORWARDED_PROTO="https").status_code == 403
print("Production Django proxy, TLS, Secure cookie and private endpoint checks passed.")
'''
    subprocess.run([sys.executable, "manage.py", "shell", "-c", smoke],
                   cwd=PROJECT/"server", env=verification, check=True, timeout=30)


if __name__ == "__main__":
    main()
