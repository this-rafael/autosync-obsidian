from __future__ import annotations

from pathlib import Path
import subprocess

import pytest


@pytest.fixture
def tmp_git_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True, text=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
    (repo / "README.md").write_text("hello\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=repo, check=True)
    return repo


@pytest.fixture
def tmp_config(tmp_path: Path):
    def _factory(paths: list[str]) -> Path:
        file_path = tmp_path / "autosync-obsidian.config.json"
        entries = ",\n".join(f'    "{p}"' for p in paths)
        file_path.write_text("{\n  \"config\": [\n" + entries + "\n  ]\n}\n", encoding="utf-8")
        return file_path

    return _factory


@pytest.fixture
def mock_git_ops():
    responses: list[tuple[int, str, str]] = []

    def enqueue(*triples: tuple[int, str, str]):
        responses.extend(triples)

    def _run_git(args, cwd, timeout=30):
        if responses:
            return responses.pop(0)
        return 0, "", ""

    _run_git.enqueue = enqueue  # type: ignore[attr-defined]
    return _run_git
