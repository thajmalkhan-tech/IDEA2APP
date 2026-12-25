import os
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional, Tuple

_ACTIVE_PROC: Optional[subprocess.Popen] = None
_ACTIVE_LOG_HANDLE = None


def _is_port_free(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
            return True
        except OSError:
            return False


def _find_free_port(start_port: int = 5001, max_tries: int = 30) -> int:
    for p in range(start_port, start_port + max_tries):
        if _is_port_free(p):
            return p
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_for_port(host: str, port: int, timeout: float = 5.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.25)
            if sock.connect_ex((host, port)) == 0:
                return True
        time.sleep(0.2)
    return False


def _smoke_check_url(url: str, timeout: float = 2.5) -> Tuple[bool, str]:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            if resp.status >= 500:
                return False, f"HTTP {resp.status} on initial request."
            return True, ""
    except urllib.error.HTTPError as exc:
        if exc.code >= 500:
            return False, f"HTTP {exc.code} on initial request."
        return True, ""
    except Exception as exc:
        return False, str(exc)


def _ensure_port_in_app(app_file: Path, chosen_port: int) -> None:
    code = app_file.read_text(encoding="utf-8")
    updated = re.sub(r"\bport\s*=\s*\d{4,5}\b", f"port={chosen_port}", code)
    if updated != code:
        app_file.write_text(updated, encoding="utf-8")


def _find_static_root(project_dir: Path) -> Optional[Path]:
    if (project_dir / "index.html").exists():
        return project_dir
    for candidate in ("public", "dist", "build"):
        sub = project_dir / candidate
        if (sub / "index.html").exists():
            return sub
    return None


def _describe_non_preview_stack(project_dir: Path) -> str:
    if (project_dir / "package.json").exists():
        return (
            "Detected an npm/Node project without a built index.html (dist/, build/, or public/). "
            "Your files, inspection, and AI redesign/upgrade flow still work—download the ZIP and run `npm install && npm run build` locally."
        )
    if any(project_dir.rglob("*.java")) or (project_dir / "pom.xml").exists() or (project_dir / "build.gradle").exists():
        return (
            "Detected a Java project. Local browser preview only runs Flask apps or static HTML bundles; "
            "your files, inspection, and AI redesign/upgrade flow still work—download the ZIP and run with Maven/Gradle/javac."
        )
    return "No app.py or previewable HTML index.html found. You can still inspect files and run AI redesign/upgrade."


def stop_active_preview() -> None:
    global _ACTIVE_PROC, _ACTIVE_LOG_HANDLE
    if _ACTIVE_PROC is not None and _ACTIVE_PROC.poll() is None:
        _ACTIVE_PROC.terminate()
        try:
            _ACTIVE_PROC.wait(timeout=2)
        except subprocess.TimeoutExpired:
            _ACTIVE_PROC.kill()
    _ACTIVE_PROC = None
    if _ACTIVE_LOG_HANDLE is not None:
        try:
            _ACTIVE_LOG_HANDLE.flush()
            _ACTIVE_LOG_HANDLE.close()
        except OSError:
            pass
        _ACTIVE_LOG_HANDLE = None


def _read_tail_log(log_path: Path, lines: int = 30) -> str:
    if not log_path.exists():
        return ""
    content = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    return "\n".join(content[-lines:]).strip()


def start_isolated_preview(project_dir: Path, port: int = 5001) -> Tuple[bool, str]:
    global _ACTIVE_PROC, _ACTIVE_LOG_HANDLE
    if not project_dir.exists():
        return False, "Project directory not found."

    stop_active_preview()

    chosen_port = _find_free_port(port)
    app_file = project_dir / "app.py"
    log_path = project_dir / "preview.log"
    is_flask = app_file.exists()

    if is_flask:
        req_file = project_dir / "requirements.txt"
        if req_file.exists():
            install_proc = subprocess.run(
                [sys.executable, "-m", "pip", "install", "-q", "-r", "requirements.txt"],
                cwd=str(project_dir),
                capture_output=True,
                text=True,
            )
            if install_proc.returncode != 0:
                return False, f"Dependency install failed: {install_proc.stderr or install_proc.stdout}"

        _ensure_port_in_app(app_file, chosen_port)
        env = os.environ.copy()
        env["PORT"] = str(chosen_port)
        env["FLASK_RUN_PORT"] = str(chosen_port)
        env["PYTHONUNBUFFERED"] = "1"

        log_handle = open(log_path, "w", encoding="utf-8")
        proc = subprocess.Popen(
            [sys.executable, "-u", "app.py"],
            cwd=str(project_dir),
            env=env,
            stdout=log_handle,
            stderr=subprocess.STDOUT,
            text=True,
        )
    else:
        static_root = _find_static_root(project_dir)
        if static_root is None:
            return False, _describe_non_preview_stack(project_dir)

        log_handle = open(log_path, "w", encoding="utf-8")
        proc = subprocess.Popen(
            [sys.executable, "-u", "-m", "http.server", str(chosen_port), "--bind", "127.0.0.1"],
            cwd=str(static_root),
            stdout=log_handle,
            stderr=subprocess.STDOUT,
            text=True,
        )

    _ACTIVE_PROC = proc
    _ACTIVE_LOG_HANDLE = log_handle

    if not _wait_for_port("127.0.0.1", chosen_port, timeout=5.0):
        try:
            log_handle.flush()
        except OSError:
            pass
        tail = _read_tail_log(log_path)
        stop_active_preview()
        return False, f"Preview did not open port {chosen_port}.\n{tail}".strip()

    url = f"http://127.0.0.1:{chosen_port}"
    if is_flask:
        ok, reason = _smoke_check_url(url)
        if not ok:
            try:
                log_handle.flush()
            except OSError:
                pass
            tail = _read_tail_log(log_path)
            stop_active_preview()
            return False, f"Preview failed initial check ({reason}).\n{tail}".strip()

    return True, url