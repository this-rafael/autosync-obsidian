from autosync_obsidian.sync_engine import run_session


class DummyLogger:
    def log(self, *args, **kwargs):
        return None


def test_run_session_empty_paths(tmp_path):
    logger = DummyLogger()
    assert run_session([], mode="login", logger=logger, locks_dir=tmp_path, timeout=1) == 0
