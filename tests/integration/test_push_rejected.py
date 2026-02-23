from autosync_obsidian.sync_engine import _is_network_error


def test_non_fast_forward_is_not_network_error():
    assert _is_network_error("non-fast-forward") is False
