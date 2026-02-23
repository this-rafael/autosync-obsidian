import subprocess
from pathlib import Path


class GitTimeoutError(TimeoutError):
    pass


def run_git(args: list[str], cwd: str | Path | None, timeout: int = 30) -> tuple[int, str, str]:
    cmd = ["git", *args]
    workdir = str(cwd) if cwd else None

    try:
        process = subprocess.Popen(
            cmd,
            cwd=workdir,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
    except FileNotFoundError as exc:
        return 127, "", "Git not found in PATH"

    try:
        stdout, stderr = process.communicate(timeout=timeout)
        return process.returncode, stdout or "", stderr or ""
    except subprocess.TimeoutExpired as exc:
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(process.pid)],
            capture_output=True,
            text=True,
            check=False,
        )
        try:
            stdout, stderr = process.communicate(timeout=3)
        except Exception:
            stdout, stderr = "", ""
        timeout_msg = f"Command timed out after {timeout}s: {' '.join(cmd)}"
        raise GitTimeoutError(timeout_msg + (f" | stderr={stderr}" if stderr else "")) from exc
