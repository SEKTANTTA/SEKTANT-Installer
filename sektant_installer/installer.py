"""Безопасный запуск установки через winget."""
import shutil
import subprocess

def winget_available():
    return shutil.which("winget") is not None

def install_package(package_id, on_output=None):
    if not winget_available():
        raise RuntimeError("Не найден winget. Установите App Installer из Microsoft Store и повторите попытку.")
    command = [
        "winget", "install", "--id", package_id, "--exact",
        "--source", "winget", "--accept-source-agreements",
        "--accept-package-agreements", "--disable-interactivity",
    ]
    process = subprocess.Popen(
        command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace", bufsize=1,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    for line in process.stdout:
        if on_output:
            on_output(line.rstrip())
    code = process.wait()
    if code != 0:
        raise RuntimeError(f"winget завершился с кодом {code}")
