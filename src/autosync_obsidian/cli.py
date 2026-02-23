import argparse

VALID_MODES = {"login", "exit", "install", "uninstall"}


def parse_args(argv: list[str]) -> str:
    parser = argparse.ArgumentParser(prog="autosync-obsidian", add_help=True)
    parser.add_argument("mode", help="Modo de operação")
    args = parser.parse_args(argv)

    mode = (args.mode or "").strip().lower()
    if mode not in VALID_MODES:
        parser.error("modo inválido. Use: login, exit, install ou uninstall")
    return mode
