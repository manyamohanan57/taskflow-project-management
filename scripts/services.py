"""Start and stop this workspace's services as a supervised process tree."""

import json
import os
from pathlib import Path
import secrets
import signal
import socket
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
RUN = ROOT / ".taskflow-run"
STATE = RUN / "services.pid"


def send_command(token, port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=2) as connection:
            connection.sendall(token.encode())
            return connection.recv(100) == b"stopping"
    except OSError:
        return False


def stop():
    if not STATE.exists():
        print("TaskFlow is already stopped.")
        return
    state = json.loads(STATE.read_text())
    if not send_command(state["token"], state["port"]):
        print(
            "Supervisor is unavailable. No unrelated process was signaled. Check the runtime logs.",
            file=sys.stderr,
        )
        return 1
    deadline = time.monotonic() + 25
    while STATE.exists() and time.monotonic() < deadline:
        time.sleep(0.2)
    if STATE.exists():
        print("TaskFlow is still stopping. Check the runtime logs.", file=sys.stderr)
        return 1
    print("TaskFlow stopped.")


def launch(command, cwd, log_name):
    options = (
        {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
        if os.name == "nt"
        else {"start_new_session": True}
    )
    with (RUN / log_name).open("w", encoding="utf-8") as log:
        return subprocess.Popen(
            command,
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            **options,
        )


def terminate(process):
    if process.poll() is not None:
        return
    if os.name == "nt":
        try:
            process.send_signal(signal.CTRL_BREAK_EVENT)
            process.wait(timeout=8)
        except (OSError, subprocess.TimeoutExpired):
            subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                capture_output=True,
                check=False,
            )
    else:
        try:
            os.killpg(process.pid, signal.SIGTERM)
            process.wait(timeout=8)
        except ProcessLookupError:
            pass
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()


def supervise(token):
    from dotenv import load_dotenv

    load_dotenv(ROOT / "Backend" / ".env")
    children = []
    with socket.socket() as control:
        control.bind(("127.0.0.1", 0))
        control.listen(2)
        control.settimeout(0.5)
        state = {"pid": os.getpid(), "port": control.getsockname()[1], "token": token}
        STATE.write_text(json.dumps(state))
        stopping = False

        def request_stop(_signal, _frame):
            nonlocal stopping
            stopping = True

        signal.signal(signal.SIGTERM, request_stop)
        signal.signal(signal.SIGINT, request_stop)
        try:
            children.append(
                launch(
                    [
                        sys.executable,
                        "-m",
                        "uvicorn",
                        "app.main:app",
                        "--host",
                        "127.0.0.1",
                        "--port",
                        "8000",
                    ],
                    ROOT / "Backend",
                    "backend.log",
                )
            )
            children.append(
                launch(
                    [
                        "node",
                        "node_modules/next/dist/bin/next",
                        "dev",
                        "--hostname",
                        "127.0.0.1",
                        "--port",
                        "3000",
                    ],
                    ROOT / "Frontend",
                    "frontend.log",
                )
            )
            while not stopping and all(child.poll() is None for child in children):
                try:
                    connection, _ = control.accept()
                except TimeoutError:
                    continue
                with connection:
                    connection.settimeout(2)
                    if secrets.compare_digest(connection.recv(256), token.encode()):
                        connection.sendall(b"stopping")
                        stopping = True
        finally:
            for child in reversed(children):
                terminate(child)
            STATE.unlink(missing_ok=True)


def healthy(url):
    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            return response.status == 200
    except OSError:
        return False


def start():
    if STATE.exists():
        print(
            "TaskFlow has existing runtime state. Run ./stop.sh or inspect .taskflow-run first.",
            file=sys.stderr,
        )
        return 1
    for port in (8000, 3000):
        with socket.socket() as check:
            try:
                check.bind(("127.0.0.1", port))
            except OSError:
                print(f"Port {port} is already in use.", file=sys.stderr)
                return 1
    RUN.mkdir(exist_ok=True)
    token = secrets.token_hex(32)
    options = (
        {
            "creationflags": subprocess.CREATE_NEW_PROCESS_GROUP
            | subprocess.DETACHED_PROCESS
        }
        if os.name == "nt"
        else {"start_new_session": True}
    )
    with (RUN / "supervisor.log").open("w", encoding="utf-8") as log:
        supervisor = subprocess.Popen(
            [sys.executable, str(Path(__file__).resolve()), "supervise", token],
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            **options,
        )
    print("Starting TaskFlow…", flush=True)
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline and supervisor.poll() is None:
        if healthy("http://127.0.0.1:8000/health") and healthy(
            "http://127.0.0.1:3000/login"
        ):
            print(
                "TaskFlow: http://127.0.0.1:3000 | API docs: http://127.0.0.1:8000/docs"
            )
            return 0
        time.sleep(1)
    if STATE.exists():
        stop()
    print(
        "Startup failed. Inspect .taskflow-run/backend.log and frontend.log.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    action = sys.argv[1]
    if action == "supervise":
        supervise(sys.argv[2])
    else:
        sys.exit(start() if action == "start" else stop())
