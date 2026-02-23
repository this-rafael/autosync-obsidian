import logging
from datetime import datetime
from pathlib import Path


class SafeExtraFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        for attr in ("repo_path", "operation", "details"):
            if not hasattr(record, attr):
                setattr(record, attr, "-")
        return super().format(record)


def setup_logger(mode: str, log_dir: str | Path) -> logging.Logger:
    logger = logging.getLogger("autosync_obsidian")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    logger.propagate = False

    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)
    file_name = f"{datetime.now().strftime('%Y-%m-%d')}.log"
    file_target = log_path / file_name

    fmt = "%(asctime)s | %(levelname)s | %(repo_path)s | %(operation)s | %(details)s"
    formatter = SafeExtraFormatter(fmt=fmt, datefmt="%Y-%m-%d %H:%M:%S")

    try:
        file_handler = logging.FileHandler(file_target, mode="a", encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except OSError:
        pass

    stderr_handler = logging.StreamHandler()
    stderr_handler.setFormatter(formatter)
    logger.addHandler(stderr_handler)

    log_event(logger, "INFO", "-", "SESSION_START", mode=mode)
    return logger


def log_event(logger: logging.Logger, level: str, repo_path: str, operation: str, **kwargs: object) -> None:
    details = " ".join(f"{key}={value}" for key, value in kwargs.items()) if kwargs else "-"
    logger.log(
        getattr(logging, level.upper(), logging.INFO),
        operation,
        extra={"repo_path": repo_path, "operation": operation, "details": details},
    )
