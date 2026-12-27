"""Run the local site or its checks with the project runtimes. Never deploy."""
from __future__ import annotations

import argparse
from contextlib import closing, ExitStack
from ipaddress import IPv4Address, IPv4Network
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener
from wsgiref.simple_server import make_server

ROOT = Path(__file__).resolve().parents[1]
SERVER, WEB = ROOT / "server", ROOT / "web"
PYTHON = ROOT / (".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python")
EMBEDDED = ROOT / ".local/node_modules/node-win-x64/bin/node.exe"


def prepare():
    if not PYTHON.is_file():
        raise SystemExit("Create mingri-chuan/.venv and install server/requirements.lock first.")
    if Path(sys.executable).absolute() != PYTHON.absolute():
        raise SystemExit(subprocess.call([PYTHON, *sys.argv]))
    node = str(EMBEDDED) if EMBEDDED.exists() else shutil.which("node")
    if not node:
        raise SystemExit("Install Node 24.15+ and web dependencies first.")
    version = subprocess.check_output([node, "--version"], text=True).strip()
    if not (version.startswith("v24.") and int(version.split(".")[1]) >= 15):
        raise SystemExit(f"Local runner expects Node 24.15+ (24.x). Found {version}.")
    if not (WEB / "node_modules/nuxt/bin/nuxt.mjs").is_file():
        raise SystemExit("Install dependencies with npm ci in mingri-chuan/web.")
    # Never pick up a DB or media directory belonging to another project.
    os.environ.update(
        DJANGO_SETTINGS_MODULE="config.settings", DATABASE_URL="", DJANGO_DEBUG="1",
        DJANGO_ALLOWED_HOSTS="127.0.0.1,localhost", NUXT_TELEMETRY_DISABLED="1",
        MINGRI_DB_PATH=str(ROOT / ".local/mingri.sqlite3"),
        MINGRI_MEDIA_ROOT=str(ROOT / ".local/media"), NUXT_TRUST_TLS="false",
        PATH=str(Path(node).parent) + os.pathsep + os.environ.get("PATH", ""),
        PYTHONUTF8="1",
    )
    os.environ.pop("DJANGO_SECRET_KEY", None)
    print(f"Local Mingri Chuan | Python {sys.version.split()[0]} | Node {version}", flush=True)
    return node


def run(*cmd, cwd=ROOT):
    subprocess.run(cmd, cwd=cwd, check=True)


def manage(*args):
    run(PYTHON, "manage.py", *args, cwd=SERVER)


def nuxt(node, action):
    run(node, "node_modules/nuxt/bin/nuxt.mjs", action, cwd=WEB)


def build(node):
    nuxt(node, "typecheck")
    nuxt(node, "build")


def free_port(port=0, address="127.0.0.1"):
    with closing(socket.socket()) as sock:
        sock.bind((address, port))
        return sock.getsockname()[1]


def lan_address(host=None):
    """Find the active private IPv4 without sending a packet."""
    try:
        if host is None:
            with closing(socket.socket(socket.AF_INET, socket.SOCK_DGRAM)) as sock:
                sock.connect(("192.0.2.1", 80))
                host = sock.getsockname()[0]
        address = IPv4Address(host)
        if not any(address in IPv4Network(network) for network in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")):
            raise ValueError
        free_port(0, str(address))
    except (OSError, ValueError):
        raise SystemExit("未找到本机局域网地址。请用 --host 指定电脑 Wi-Fi 的私有 IPv4。") from None
    return str(address)


def ready(frontend, base):
    direct = build_opener(ProxyHandler({}))
    deadline = monotonic() + 25
    while monotonic() < deadline:
        if frontend.poll() is not None:
            raise RuntimeError("Frontend exited before it was ready.")
        try:
            with direct.open(base + "/api/site", timeout=2) as response:
                if not json.load(response)["site"]["name"]:
                    raise RuntimeError("Site settings unavailable.")
            with direct.open(base + "/", timeout=5) as response:
                if 'id="routes-title"' not in response.read().decode("utf-8"):
                    raise RuntimeError("Could not find the main navigation.")
            return
        except URLError:
            sleep(.2)
    raise TimeoutError("Local preview did not start within 25 seconds.")


def stop_frontend(frontend):
    if frontend.poll() is None:
        frontend.terminate()
        try:
            frontend.wait(timeout=5)
        except subprocess.TimeoutExpired:
            frontend.kill()
            frontend.wait()


def frontend_output(stack, lan):
    """A running LAN preview must keep its hashed assets during subsequent builds."""
    output = WEB / ".output"
    if not lan:
        return output
    snapshot = stack.enter_context(TemporaryDirectory(dir=ROOT / ".local", prefix="preview-"))
    return shutil.copytree(output, Path(snapshot) / "site")


def preview(node, smoke=False, capture=False, lan_host=None):
    """Expose the same site on loopback and, optionally, one specific LAN interface."""
    # The WSGI app lives in this process so there is no orphan Django reloader.
    hosts = ["127.0.0.1"]
    if lan_host:
        hosts.append(lan_host)
    try:
        port = free_port(0 if smoke else 3210)
        if lan_host:
            free_port(port, lan_host)
    except OSError as exc:
        raise SystemExit(f"无法监听预览端口，请检查 3210 是否已在使用。{exc}") from None
    origins = [f"http://{host}:{port}" for host in hosts]
    os.environ["DJANGO_CSRF_TRUSTED_ORIGINS"] = ",".join([*origins, f"http://localhost:{port}"])
    sys.path.insert(0, str(SERVER))
    from django.core.wsgi import get_wsgi_application

    with ExitStack() as stack:
        output = frontend_output(stack, bool(lan_host))
        server = stack.enter_context(make_server("127.0.0.1", 0, get_wsgi_application()))
        server_port = server.server_port
        thread = Thread(target=server.serve_forever, daemon=True)
        frontends = []
        thread.start()
        try:
            for host in hosts:
                env = dict(os.environ, NITRO_HOST=host, NITRO_PORT=str(port),
                           NUXT_API_BASE=f"http://127.0.0.1:{server_port}/api")
                env.pop("NITRO_UNIX_SOCKET", None)
                frontend = subprocess.Popen([node, output / "server/index.mjs"], cwd=WEB, env=env)
                stack.callback(stop_frontend, frontend)
                frontends.append(frontend)
            for frontend, base in zip(frontends, origins):
                ready(frontend, base)
            print(f"本机访问 {origins[0]}/ | Ctrl+C 停止预览", flush=True)
            if lan_host:
                print(f"同一局域网访问 {origins[1]}/", flush=True)
            if capture:
                run(node, "scripts/capture.mjs", origins[0], cwd=WEB)
            elif not smoke:
                while all(frontend.poll() is None for frontend in frontends):
                    sleep(.25)
                for frontend in frontends:
                    if frontend.returncode:
                        raise SystemExit(frontend.returncode)
        except KeyboardInterrupt:
            print("Stopping preview...", flush=True)
        finally:
            server.shutdown()
            thread.join(timeout=3)
    for host, checked in [(host, port) for host in hosts] + [("127.0.0.1", server_port)]:
        with closing(socket.socket()) as sock:
            sock.settimeout(.5)
            if sock.connect_ex((host, checked)) == 0:
                raise RuntimeError(f"{host}:{checked} is still listening.")
    print("Preview stopped. All preview ports are closed.")


def main():
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["preview", "lan", "smoke", "capture", "check", "build", "owner", "legacy", "postgres"])
    parser.add_argument("--host", help="lan 模式的本机私有 IPv4，默认按系统路由选择")
    args = parser.parse_args()
    if args.host is not None and args.action != "lan":
        parser.error("--host 仅适用于 lan 模式。")
    node = prepare()
    if args.action == "legacy":
        run(PYTHON, "scripts/verify_legacy.py")
    elif args.action == "postgres":
        run(PYTHON, "scripts/validate_postgres.py")
    elif args.action == "check":
        run(PYTHON, "-m", "unittest", "discover", "-s", "scripts", "-p", "test_*.py")
        manage("check")
        manage("makemigrations", "--check", "--dry-run")
        manage("test", "core", "--noinput")
        build(node)
        run(PYTHON, "scripts/acceptance.py")
        if (ROOT / ".local/legacy-baseline.json").is_file():
            run(PYTHON, "scripts/verify_legacy.py")
    elif args.action == "build":
        build(node)
    elif args.action == "owner":
        manage("migrate", "--noinput")
        manage("create_owner")
    else:
        if args.action == "preview":
            free_port(3210)
            manage("migrate", "--noinput")
            build(node)
        elif not (WEB / ".output/server/index.mjs").is_file():
            raise SystemExit("Run build before smoke.")
        if args.action == "lan":
            preview(node, lan_host=lan_address(args.host))
        else:
            preview(node, smoke=args.action != "preview", capture=args.action == "capture")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        raise SystemExit(exc.returncode) from None
    except KeyboardInterrupt:
        raise SystemExit(130) from None
