from autosync_obsidian.sync_engine import RepoContext, _is_network_error


def test_is_network_error_detects_patterns():
    assert _is_network_error("Could not read from remote repository")
    assert not _is_network_error("non-fast-forward")


def test_repo_context_defaults():
    ctx = RepoContext(path="C:/Repo")
    assert ctx.exists is False
    assert ctx.has_changes is False
