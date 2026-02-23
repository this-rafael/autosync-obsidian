import json

import pytest

from autosync_obsidian.config import (
    ConfigEmptyError,
    ConfigFormatError,
    ConfigJsonError,
    ConfigMissingFieldError,
    ConfigNotFoundError,
    load_config,
)


def test_load_config_missing_file(tmp_path):
    with pytest.raises(ConfigNotFoundError):
        load_config(tmp_path / "missing.json")


def test_load_config_invalid_json(tmp_path):
    file_path = tmp_path / "cfg.json"
    file_path.write_text("{invalid", encoding="utf-8")
    with pytest.raises(ConfigJsonError):
        load_config(file_path)


def test_load_config_missing_field(tmp_path):
    file_path = tmp_path / "cfg.json"
    file_path.write_text(json.dumps({"wrong": []}), encoding="utf-8")
    with pytest.raises(ConfigMissingFieldError):
        load_config(file_path)


def test_load_config_invalid_format(tmp_path):
    file_path = tmp_path / "cfg.json"
    file_path.write_text(json.dumps({"config": [1, 2, 3]}), encoding="utf-8")
    with pytest.raises(ConfigFormatError):
        load_config(file_path)


def test_load_config_empty_array(tmp_path):
    file_path = tmp_path / "cfg.json"
    file_path.write_text(json.dumps({"config": []}), encoding="utf-8")
    with pytest.raises(ConfigEmptyError):
        load_config(file_path)


def test_load_config_ok(tmp_path):
    file_path = tmp_path / "cfg.json"
    payload = {"config": ["C:\\Repos\\Vault"]}
    file_path.write_text(json.dumps(payload), encoding="utf-8")
    assert load_config(file_path) == payload["config"]
