"""Build or run the local Nexus-Lore studio on Windows, macOS and Linux."""

from __future__ import annotations

import argparse
import asyncio
import os
import shutil
import socket
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
API, UI = ROOT / "backend", ROOT / "frontend"
HOST = "127.0.0.1"
HOME = f"http://{HOST}:3000"
SITE = UI / ".output/server/index.mjs"


def interpreter() -> Path:
    if os.name == "nt":
        windows = API / ".venv-win/Scripts/python.exe"
        existing = API / ".venv/Scripts/python.exe"
        return existing if existing.exists() and not windows.exists() else windows
    return API / ".venv/bin/python"


def setup(python: Path) -> None:
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if not npm:
        raise SystemExit("请先安装包含 npm 的 Node.js 22.12 或更高版本。")
    if not python.is_file():
        venv.create(python.parents[1], with_pip=True)
    if subprocess.run([python, "-c", "import pip"], stderr=subprocess.DEVNULL).returncode:
        subprocess.run([python, "-m", "ensurepip", "--upgrade"], check=True)
    subprocess.run([python, "-m", "pip", "install", "-r", "requirements.txt"], cwd=API, check=True)
    env = {**os.environ, "NUXT_TELEMETRY_DISABLED": "1", "NUXT_API_PROXY": f"http://{HOST}:8000/api/**"}
    subprocess.run([npm, "ci", "--no-audit", "--no-fund"], cwd=UI, env=env, check=True)
    subprocess.run([npm, "run", "build"], cwd=UI, env=env, check=True)


def available_ports():
    for port in (8000, 3000):
        with socket.socket() as sock:
            try:
                sock.bind((HOST, port))
            except OSError as error:
                raise SystemExit(f"本地端口 {port} 不可用，请检查是否已经启动工作台。") from error


async def serve(node: str, check: bool) -> int:
    import httpx
    import uvicorn

    if check:
        os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
    os.chdir(API)
    sys.path.insert(0, str(API))
    available_ports()
    server = uvicorn.Server(uvicorn.Config("app.main:app", host=HOST, port=8000, access_log=False))
    task = asyncio.create_task(server.serve())
    ui = None
    try:
        while not server.started and not task.done():
            await asyncio.sleep(0.1)
        if not server.started:
            return 1
        env = {**os.environ, "NITRO_HOST": HOST, "NITRO_PORT": "3000"}
        ui = await asyncio.create_subprocess_exec(node, str(SITE), cwd=UI, env=env)
        async with httpx.AsyncClient(trust_env=False, timeout=5) as client:
            for _ in range(100):
                if ui.returncode is not None or task.done():
                    return 1
                try:
                    page = await client.get(HOME)
                    page.raise_for_status()
                    world_list = await client.get(HOME + "/api/dashboard/overview")
                    world_list.raise_for_status()
                    if "世界库" not in page.text or not world_list.json().get("world_summaries"):
                        raise RuntimeError("工作区未能读取世界库，请重新执行 python run.py --setup。")
                    break
                except httpx.ConnectError:
                    await asyncio.sleep(0.1)
            else:
                raise RuntimeError("本地前端未就绪。")
        if check:
            print("启动自检通过。临时数据库、工作区首页及 API 代理均可访问。", flush=True)
            return 0
        print(f"\nNexus-Lore 已就绪，打开 {HOME} 。按 Ctrl+C 可关闭前后端。\n", flush=True)
        while not task.done() and ui.returncode is None:
            await asyncio.sleep(0.25)
        return 0 if server.should_exit else 1
    finally:
        if ui and ui.returncode is None:
            ui.terminate()
            await ui.wait()
        server.should_exit = True
        await task


def main() -> int:
    parser = argparse.ArgumentParser(description="启动本地 Nexus-Lore 工作台")
    parser.add_argument("--setup", action="store_true", help="安装项目依赖、构建生产前端，然后启动")
    parser.add_argument("--check", action="store_true", help="使用内存数据库做启动检查并退出")
    args = parser.parse_args()
    if sys.version_info < (3, 11):  # noqa: UP036 - bootstrap runs outside the project venv.
        raise SystemExit("请使用 Python 3.11 或更高版本。")
    node = shutil.which("node")
    if not node or tuple(map(int, subprocess.check_output([node, "-p", "process.versions.node"]).split(b".")[:2])) < (
        22,
        12,
    ):
        raise SystemExit("请使用 Node.js 22.12 或更高版本。")
    python = interpreter()
    if args.setup:
        setup(python)
    if not python.is_file() or not SITE.is_file():
        raise SystemExit("尚未准备好运行环境，请先在项目根目录执行 python run.py --setup。")
    if Path(sys.prefix) != python.parents[1]:
        # Run the API inside its venv. Ctrl+C reaches both processes on the same terminal.
        with subprocess.Popen([python, __file__, *(["--check"] if args.check else [])]) as child:
            try:
                return child.wait()
            except KeyboardInterrupt:
                return child.wait()
    return asyncio.run(serve(node, args.check))


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        pass
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc)) from exc
