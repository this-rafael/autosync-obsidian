import json
from pathlib import Path


class ConfigError(Exception):
    pass


class ConfigNotFoundError(ConfigError):
    pass


class ConfigJsonError(ConfigError):
    pass


class ConfigMissingFieldError(ConfigError):
    pass


class ConfigFormatError(ConfigError):
    pass


class ConfigEmptyError(ConfigError):
    pass


def load_config(config_path: str | Path) -> list[str]:
    path = Path(config_path)
    if not path.exists():
        raise ConfigNotFoundError(f"Config file not found: {path}")

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfigJsonError(f"Invalid JSON: {exc}") from exc

    if "config" not in raw:
        raise ConfigMissingFieldError("Missing 'config' field")

    config = raw["config"]
    if not isinstance(config, list) or not all(isinstance(item, str) for item in config):
        raise ConfigFormatError("Invalid config format")

    if len(config) == 0:
        raise ConfigEmptyError("Empty config array")

    return config
