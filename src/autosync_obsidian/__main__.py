from __future__ import annotations

import os
from pathlib import Path
import sys

from autosync_obsidian.cli import parse_args
from autosync_obsidian.config import (
    ConfigEmptyError,
    ConfigError,
    ConfigFormatError,
    ConfigJsonError,
    ConfigMissingFieldError,
    ConfigNotFoundError,
    load_config,
)
from autosync_obsidian.installer import install, uninstall
from autosync_obsidian.logger import setup_logger
from autosync_obsidian.sync_engine import run_session


def _resolve_paths() -> tuple[Path, Path, Path]:
    userprofile = Path(os.environ.get("USERPROFILE", ""))
    localapp = Path(os.environ.get("LOCALAPPDATA", ""))
    config_path = userprofile / "autosync-obsidian.config.json"
    base_dir = localapp / "autosync-obsidian"
    log_dir = base_dir / "logs"
    locks_dir = base_dir / "locks"
    return config_path, log_dir, locks_dir


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    mode = parse_args(args)

    config_path, log_dir, locks_dir = _resolve_paths()

    try:
        if mode == "install":
            exe_path = Path(sys.executable if getattr(sys, "frozen", False) else sys.argv[0]).resolve()
            install(str(exe_path), logger=None)
            return 0

        if mode == "uninstall":
            uninstall(logger=None)
            return 0

        log_dir.mkdir(parents=True, exist_ok=True)
        locks_dir.mkdir(parents=True, exist_ok=True)
        logger = setup_logger(mode=mode, log_dir=log_dir)

        paths = load_config(config_path)
        return run_session(paths, mode=mode, logger=logger, locks_dir=locks_dir, timeout=30)
    except (ConfigNotFoundError, ConfigJsonError, ConfigMissingFieldError, ConfigFormatError, ConfigEmptyError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except ConfigError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Erro fatal: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
