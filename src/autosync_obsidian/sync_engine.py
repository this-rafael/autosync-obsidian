from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import time

from filelock import Timeout as LockTimeout

from .git_ops import GitTimeoutError, run_git
from .lock import acquire_repo_lock
from .logger import log_event


@dataclass
class RepoContext:
    path: str
    exists: bool = False
    is_git_repo: bool = False
    in_merge_or_rebase: bool = False
    has_changes: bool = False
    current_branch: str | None = None
    upstream: str | None = None
    has_upstream: bool = False


@dataclass
class SyncRecord:
    repo_path: str
    started_at: datetime
    finished_at: datetime | None = None
    duration_seconds: float = 0.0
    current_branch: str | None = None
    upstream: str | None = None
    commit_hash: str | None = None
    commit_message: str | None = None
    push_result: str = "SKIPPED"
    fallback_branch: str | None = None
    error: str | None = None
    stdout: str | None = None
    stderr: str | None = None
    result: str = "SKIPPED"


def _is_network_error(stderr: str) -> bool:
    text = stderr.lower()
    patterns = [
        "could not read from remote repository",
        "connection refused",
        "couldn't connect",
        "failed to connect",
        "network is unreachable",
        "repository not found",
        "connection reset",
    ]
    return any(p in text for p in patterns)


def validate_repo(path: str, logger) -> RepoContext:
    ctx = RepoContext(path=path)
    repo_dir = Path(path)

    if not repo_dir.exists() or not repo_dir.is_dir():
        log_event(logger, "WARNING", path, "REPO_SKIP", reason="invalid_path")
        return ctx

    ctx.exists = True
    if not (repo_dir / ".git").exists():
        log_event(logger, "WARNING", path, "REPO_SKIP", reason="not_git_repo")
        return ctx

    ctx.is_git_repo = True
    git_dir = repo_dir / ".git"
    if (git_dir / "MERGE_HEAD").exists():
        log_event(logger, "WARNING", path, "REPO_SKIP", reason="merge_pending")
        ctx.in_merge_or_rebase = True
        return ctx

    if (git_dir / "rebase-merge").exists() or (git_dir / "rebase-apply").exists():
        log_event(logger, "WARNING", path, "REPO_SKIP", reason="rebase_pending")
        ctx.in_merge_or_rebase = True
        return ctx

    return ctx


def detect_changes(ctx: RepoContext, logger, timeout: int = 30) -> bool:
    code, stdout, stderr = run_git(["status", "--porcelain"], cwd=ctx.path, timeout=timeout)
    if code != 0:
        log_event(logger, "ERROR", ctx.path, "ERROR", cmd="git status --porcelain", stdout=stdout, stderr=stderr)
        return False

    ctx.has_changes = bool(stdout.strip())
    if not ctx.has_changes:
        log_event(logger, "INFO", ctx.path, "REPO_SKIP", reason="no_changes")
    return ctx.has_changes


def _get_branch_and_upstream(ctx: RepoContext, timeout: int = 30) -> None:
    code_b, out_b, _ = run_git(["rev-parse", "--abbrev-ref", "HEAD"], cwd=ctx.path, timeout=timeout)
    if code_b == 0:
        ctx.current_branch = out_b.strip()

    code_u, out_u, _ = run_git(
        ["rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"],
        cwd=ctx.path,
        timeout=timeout,
    )
    if code_u == 0 and out_u.strip():
        ctx.upstream = out_u.strip()
        ctx.has_upstream = True


def stage_and_commit(ctx: RepoContext, logger, timeout: int = 30) -> tuple[str | None, str | None]:
    code_add, out_add, err_add = run_git(["add", "-A"], cwd=ctx.path, timeout=timeout)
    if code_add != 0:
        raise RuntimeError(f"git add failed: {err_add or out_add}")
    log_event(logger, "INFO", ctx.path, "GIT_ADD")

    commit_message = f"autosync: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    code_commit, out_commit, err_commit = run_git(
        ["commit", "-m", commit_message], cwd=ctx.path, timeout=timeout
    )

    commit_text = f"{out_commit}\n{err_commit}".lower()
    if code_commit != 0 and "nothing to commit" in commit_text:
        log_event(logger, "INFO", ctx.path, "REPO_SKIP", reason="nothing_to_commit")
        return None, None
    if code_commit != 0:
        raise RuntimeError(f"git commit failed: {err_commit or out_commit}")

    code_hash, out_hash, err_hash = run_git(["rev-parse", "--short", "HEAD"], cwd=ctx.path, timeout=timeout)
    if code_hash != 0:
        raise RuntimeError(f"git rev-parse --short HEAD failed: {err_hash or out_hash}")

    commit_hash = out_hash.strip()
    log_event(logger, "INFO", ctx.path, "GIT_COMMIT", hash=commit_hash, msg=commit_message)
    return commit_hash, commit_message


def push_changes(ctx: RepoContext, commit_hash: str | None, logger, timeout: int = 30) -> str:
    _get_branch_and_upstream(ctx, timeout=timeout)

    if not ctx.current_branch:
        raise RuntimeError("Não foi possível determinar branch atual")

    log_event(logger, "INFO", ctx.path, "REPO_START", branch=ctx.current_branch, upstream=ctx.upstream or "-")

    push_args = ["push"] if ctx.has_upstream else ["push", "-u", "origin", ctx.current_branch]
    code, stdout, stderr = run_git(push_args, cwd=ctx.path, timeout=timeout)

    if code == 0:
        log_event(logger, "INFO", ctx.path, "GIT_PUSH", result="OK", commit=commit_hash or "-")
        return "OK"

    combined = f"{stdout}\n{stderr}".lower()
    if "non-fast-forward" in combined or "rejected" in combined:
        log_event(logger, "WARNING", ctx.path, "GIT_PUSH", result="REJECTED", commit=commit_hash or "-")
        return "REJECTED"

    if _is_network_error(combined):
        log_event(logger, "ERROR", ctx.path, "GIT_PUSH", result="NETWORK_ERROR", commit=commit_hash or "-")
        return "NETWORK_ERROR"

    log_event(logger, "ERROR", ctx.path, "ERROR", cmd="git push", stdout=stdout, stderr=stderr)
    return "FAILED"


def create_fallback_branch(ctx: RepoContext, logger, timeout: int = 30) -> str:
    # RF-013: nunca executar rebase/merge automático; apenas branch fallback.
    branch_name = f"autosync/{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    code_checkout, out_checkout, err_checkout = run_git(
        ["checkout", "-b", branch_name], cwd=ctx.path, timeout=timeout
    )
    if code_checkout != 0:
        raise RuntimeError(f"git checkout -b failed: {err_checkout or out_checkout}")

    code_push, out_push, err_push = run_git(
        ["push", "-u", "origin", branch_name], cwd=ctx.path, timeout=timeout
    )
    if code_push != 0:
        raise RuntimeError(f"git push fallback failed: {err_push or out_push}")

    log_event(logger, "INFO", ctx.path, "FALLBACK_BRANCH", new_branch=branch_name)
    return branch_name


def process_repo(path: str, mode: str, logger, locks_dir: str | Path, timeout: int = 30) -> SyncRecord:
    started = datetime.now()
    record = SyncRecord(repo_path=path, started_at=started)

    try:
        with acquire_repo_lock(path, locks_dir, timeout=0):
            ctx = validate_repo(path, logger)
            if not (ctx.exists and ctx.is_git_repo) or ctx.in_merge_or_rebase:
                record.result = "SKIPPED"
                return record

            if not detect_changes(ctx, logger, timeout=timeout):
                record.result = "SKIPPED"
                return record

            commit_hash, commit_message = stage_and_commit(ctx, logger, timeout=timeout)
            record.commit_hash = commit_hash
            record.commit_message = commit_message

            push_result = push_changes(ctx, commit_hash, logger, timeout=timeout)
            record.current_branch = ctx.current_branch
            record.upstream = ctx.upstream
            record.push_result = push_result

            if push_result == "REJECTED":
                fallback = create_fallback_branch(ctx, logger, timeout=timeout)
                record.fallback_branch = fallback
                record.result = "OK"
            elif push_result in {"OK", "NETWORK_ERROR"}:
                record.result = "OK" if push_result == "OK" else "FAILED"
            else:
                record.result = "FAILED"

    except LockTimeout:
        log_event(logger, "WARNING", path, "REPO_SKIP", reason="lock_held")
        record.result = "SKIPPED"
    except GitTimeoutError as exc:
        log_event(logger, "ERROR", path, "GIT_PUSH", result="TIMEOUT")
        record.error = str(exc)
        record.push_result = "TIMEOUT"
        record.result = "FAILED"
    except Exception as exc:
        log_event(logger, "ERROR", path, "ERROR", error=str(exc))
        record.error = str(exc)
        if record.push_result == "SKIPPED":
            record.push_result = "FAILED"
        record.result = "FAILED"
    finally:
        record.finished_at = datetime.now()
        record.duration_seconds = (record.finished_at - started).total_seconds()
        log_event(
            logger,
            "INFO",
            path,
            "REPO_END",
            duration=f"{record.duration_seconds:.2f}s",
            result=record.result,
        )

    return record


def run_session(
    paths: list[str], mode: str, logger, locks_dir: str | Path, timeout: int = 30
) -> int:
    session_start = time.perf_counter()
    repos_ok = 0
    repos_failed = 0

    log_event(logger, "INFO", "-", "SESSION_START", mode=mode)

    for repo_path in paths:
        result = process_repo(repo_path, mode, logger, locks_dir=locks_dir, timeout=timeout)
        if result.result == "OK":
            repos_ok += 1
        elif result.result == "FAILED":
            repos_failed += 1

    duration = time.perf_counter() - session_start
    log_event(
        logger,
        "INFO",
        "-",
        "SESSION_END",
        duration=f"{duration:.2f}s",
        repos_total=len(paths),
        repos_ok=repos_ok,
        repos_failed=repos_failed,
    )
    return 0
