from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


TASK_LOGIN = "AutosyncObsidian-Login"
TASK_SHUTDOWN = "AutosyncObsidian-Shutdown"
TASK_LOGOFF = "AutosyncObsidian-Logoff"


def get_install_dir() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", "")) / "autosync-obsidian"


def get_config_path() -> Path:
    return Path(os.environ.get("USERPROFILE", "")) / "autosync-obsidian.config.json"


def _md5(path: Path) -> str:
    hasher = hashlib.md5()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(8192), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def run_schtasks(*args: str) -> str:
    proc = subprocess.run(
        ["schtasks", *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or proc.stdout.strip() or "Erro no schtasks")
    return proc.stdout.strip()


def _shutdown_xml(exe_path: str) -> str:
    return f"""<?xml version=\"1.0\" encoding=\"UTF-16\"?>
<Task version=\"1.4\" xmlns=\"http://schemas.microsoft.com/windows/2004/02/mit/task\">
  <Triggers>
    <EventTrigger>
      <Enabled>true</Enabled>
      <Subscription>&lt;QueryList&gt;&lt;Query Id=\"0\" Path=\"System\"&gt;&lt;Select Path=\"System\"&gt;*[System[Provider[@Name='USER32'] and EventID=1074]]&lt;/Select&gt;&lt;/Query&gt;&lt;/QueryList&gt;</Subscription>
    </EventTrigger>
  </Triggers>
  <Principals>
    <Principal id=\"Author\"><RunLevel>LeastPrivilege</RunLevel></Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
  </Settings>
  <Actions Context=\"Author\">
    <Exec>
      <Command>{exe_path}</Command>
      <Arguments>exit</Arguments>
    </Exec>
  </Actions>
</Task>"""


def _logoff_xml(exe_path: str) -> str:
    return f"""<?xml version=\"1.0\" encoding=\"UTF-16\"?>
<Task version=\"1.4\" xmlns=\"http://schemas.microsoft.com/windows/2004/02/mit/task\">
  <Triggers>
    <EventTrigger>
      <Enabled>true</Enabled>
      <Subscription>&lt;QueryList&gt;&lt;Query Id=\"0\" Path=\"Security\"&gt;&lt;Select Path=\"Security\"&gt;*[System[EventID=4634]]&lt;/Select&gt;&lt;/Query&gt;&lt;/QueryList&gt;</Subscription>
    </EventTrigger>
  </Triggers>
  <Principals>
    <Principal id=\"Author\"><RunLevel>LeastPrivilege</RunLevel></Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
  </Settings>
  <Actions Context=\"Author\">
    <Exec>
      <Command>{exe_path}</Command>
      <Arguments>exit</Arguments>
    </Exec>
  </Actions>
</Task>"""


def install(exe_path: str, logger=None) -> None:
    install_dir = get_install_dir()
    install_dir.mkdir(parents=True, exist_ok=True)

    src = Path(exe_path).resolve()
    dst = install_dir / "autosync_obsidian.exe"

    if not dst.exists() or _md5(src) != _md5(dst):
        shutil.copy2(src, dst)

    (install_dir / "logs").mkdir(exist_ok=True)
    (install_dir / "locks").mkdir(exist_ok=True)

    config_path = get_config_path()
    if not config_path.exists():
        config_path.write_text('{\n  "config": []\n}\n', encoding="utf-8")

    run_schtasks(
        "/Create",
        "/TN",
        TASK_LOGIN,
        "/TR",
        f'"{dst}" login',
        "/SC",
        "ONLOGON",
        "/F",
    )

    temp_dir = Path(tempfile.gettempdir())
    shutdown_xml = temp_dir / "autosync_shutdown.xml"
    logoff_xml = temp_dir / "autosync_logoff.xml"

    shutdown_xml.write_text(_shutdown_xml(str(dst)), encoding="utf-16")
    logoff_xml.write_text(_logoff_xml(str(dst)), encoding="utf-16")

    try:
        run_schtasks("/Create", "/TN", TASK_SHUTDOWN, "/XML", str(shutdown_xml), "/F")
        run_schtasks("/Create", "/TN", TASK_LOGOFF, "/XML", str(logoff_xml), "/F")
    finally:
        if shutdown_xml.exists():
            shutdown_xml.unlink()
        if logoff_xml.exists():
            logoff_xml.unlink()

    print(f"[autosync] Instalando em {install_dir}\\")
    print("[autosync] EXE copiado.")
    print("[autosync] Diretórios criados: logs\\ locks\\")
    if config_path.exists():
        print(f"[autosync] Config skeleton criada: {config_path}")
    print(f"[autosync] Tarefa registrada: {TASK_LOGIN} (logon)")
    print(f"[autosync] Tarefa registrada: {TASK_SHUTDOWN} (evento 1074)")
    print(f"[autosync] Tarefa registrada: {TASK_LOGOFF} (evento 4634)")
    print("[autosync] Instalação concluída. Edite o arquivo de config antes do próximo logon.")


def uninstall(logger=None) -> None:
    for task_name in (TASK_LOGIN, TASK_SHUTDOWN, TASK_LOGOFF):
        proc = subprocess.run(
            ["schtasks", "/Delete", "/TN", task_name, "/F"],
            capture_output=True,
            text=True,
            check=False,
        )
        _ = proc

    install_dir = get_install_dir()
    if install_dir.exists():
        shutil.rmtree(install_dir, ignore_errors=True)

    print("[autosync] Uninstall concluído: tarefas removidas e diretório de instalação limpo.")
